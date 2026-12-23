import pandas as pd
import numpy as np
import torch
import torch.nn as nn
from sklearn.preprocessing import StandardScaler
import mph
import time
import os

# ==========================================
# 0. 环境与配置
# ==========================================
os.chdir(os.path.dirname(os.path.abspath(__file__)))

MODEL_NAME = 'Regenerator14.mph'
DATA_FILE = 'padsim_full_predictions_with_errors.csv'  # 如果你换成了20000的表，请自行修改
WEIGHTS_FILE = 'padsim_dual_head_model.pth'
OUTPUT_CSV = 'benchmark_extrapolation_dist2.csv'
NUM_SAMPLES = 100
TARGET_DISTANCE = 2.0

P_ABS = 300000.0   
R_CONST = 8.314
RHO_B = 560.0        
M_C = 0.012          

# 随机抽样的物理边界
BOUNDS = {
    'alpha_reac':  [8.94e-3, 13.4e-3], 'alpha_h_gs':  [3080.0, 4620.0], 'E_a': [-143000.0, -117000.0],
    'Q_gas_meas':  [6800.0, 11300.0],  'T_gas_in':    [451.0, 491.0],   'T_sol_in': [430.7, 470.7],
    'T_bed2_in':   [448.3, 488.3],     'y_O2_meas':   [0.0042, 0.0080], 'w_coke_meas': [0.0460, 0.0685],
    'M_cat':       [570.0, 820.0]
}

# ==========================================
# 1. 恢复 Scaler (黑科技)
# ==========================================
print(f">>> [1/4] 正在从历史数据 {DATA_FILE} 重构 Scaler...")
df = pd.read_csv(DATA_FILE, low_memory=False)
df = df[df['Status'] == 'Success']

x_cols = ['X_alpha_reac', 'X_alpha_h_gs', 'X_E_a', 'X_Q_gas_in', 'X_T_gas_in', 'X_T_sol_in', 'X_T_bed2_in', 'X_y_O2_in', 'X_w_coke_in', 'X_M_cat']
y_temp_cols = ['Y_Tgas_out', 'Y_Tsol_out', 'Y_Tgas_stage1', 'Y_Tsol_stage1'] + [c for c in df.columns if c.startswith('Y_Probe_')]
y_frac_cols = ['Decoke_Rate_Stage1', 'Decoke_Rate_Total', 'Y_yO2_out', 'Y_yO2_stage1', 'Y_yO2_stage2_in']

scaler_X = StandardScaler().fit(df[x_cols].values)
scaler_Y_temp = StandardScaler().fit(df[y_temp_cols].values)

# ==========================================
# 2. 重新定义神经网络架构 (加载灵魂)
# ==========================================
print(">>> [2/4] 正在唤醒 MLP 模型...")

class DualHeadMLP(nn.Module):
    def __init__(self, input_dim, temp_dim, frac_dim):
        super(DualHeadMLP, self).__init__()
        self.shared_layers = nn.Sequential(
            nn.Linear(input_dim, 256), nn.Mish(),
            nn.Linear(256, 256), nn.Mish(),
            nn.Linear(256, 128), nn.Mish()
        )
        self.head_temp = nn.Linear(128, temp_dim)
        self.head_frac = nn.Sequential(nn.Linear(128, frac_dim), nn.Sigmoid())
        
    def forward(self, x):
        shared_features = self.shared_layers(x)
        return self.head_temp(shared_features), self.head_frac(shared_features)

model = DualHeadMLP(input_dim=len(x_cols), temp_dim=len(y_temp_cols), frac_dim=len(y_frac_cols))
model.load_state_dict(torch.load(WEIGHTS_FILE, map_location='cpu'))
model.eval()

# ==========================================
# 3. 启动 COMSOL 物理引擎 与 辅助函数
# ==========================================
print(">>> [3/4] 正在启动 COMSOL 物理引擎...")
client = mph.start()
comsol_model = client.load(MODEL_NAME)

def extract_val(m, tag):
    try:
        v = m.java.result().numerical(tag).computeResult()[0][0]
        return float(v[0]) if hasattr(v, '__len__') else float(v)
    except: return np.nan

def extract_pev_vector(m, tag):
    try:
        raw = m.java.result().numerical(tag).computeResult()[0][-1]
        return [float(v) for v in raw]
    except: return []

def calc_o2_fraction(c_o2, t_celsius):
    if pd.isna(c_o2) or pd.isna(t_celsius): return np.nan
    return float(c_o2 * (R_CONST * (t_celsius + 273.15)) / P_ABS)

def generate_extrapolated_sample(bounds, target_dist):
    """
    生成归一化欧氏距离严格为 target_dist 的样本，并拦截绝对非物理的负数。
    """
    keys = list(bounds.keys())
    while True:
        v = np.random.randn(len(keys))
        v /= np.linalg.norm(v)
        norm_pt = 0.5 + v * target_dist
        
        phys_val = {}
        valid = True
        for i, k in enumerate(keys):
            min_v, max_v = bounds[k]
            val = norm_pt[i] * (max_v - min_v) + min_v
            
            # 物理下限拦截：流量、浓度、反应常数不能为负（除了E_a是负数，温度由于是摄氏度允许一定范围内的负但一般不会达到）
            if val <= 1e-6 and 'T_' not in k and 'E_a' not in k:
                valid = False
                break
            # 分率不能大于1
            if k in ['y_O2_meas', 'w_coke_meas'] and val >= 1.0:
                valid = False
                break
                
            phys_val[k] = val
        if valid:
            return phys_val

# ==========================================
# 4. 随机挑战：巅峰对决 (100组循环)
# ==========================================
print(f">>> [4/4] 开启外推距离为 {TARGET_DISTANCE} 的大批量对抗测试...")

for i in range(1, NUM_SAMPLES + 1):
    print(f"\n[{i}/{NUM_SAMPLES}] 正在评估第 {i} 组外推参数...")
    
    # 1. 生成外推样本
    random_x = generate_extrapolated_sample(BOUNDS, TARGET_DISTANCE)

    # -----------------
    # 战区 1：AI 推理
    # -----------------
    ai_start = time.perf_counter()
    with torch.no_grad():
        x_mapped = {
            'X_alpha_reac': random_x['alpha_reac'],  'X_alpha_h_gs': random_x['alpha_h_gs'],
            'X_E_a':        random_x['E_a'],         'X_Q_gas_in':   random_x['Q_gas_meas'],
            'X_T_gas_in':   random_x['T_gas_in'],    'X_T_sol_in':   random_x['T_sol_in'],
            'X_T_bed2_in':  random_x['T_bed2_in'],   'X_y_O2_in':    random_x['y_O2_meas'],
            'X_w_coke_in':  random_x['w_coke_meas'], 'X_M_cat':      random_x['M_cat']
        }
        
        x_input = np.array([[x_mapped[k] for k in x_cols]])
        x_scaled = scaler_X.transform(x_input)
        x_tensor = torch.FloatTensor(x_scaled)
        
        pred_temp_scaled, pred_frac = model(x_tensor)
        pred_temp = scaler_Y_temp.inverse_transform(pred_temp_scaled.numpy())[0]
        pred_frac = pred_frac.numpy()[0]

    ai_time = time.perf_counter() - ai_start
    
    ai_t_gas_out = pred_temp[0]; ai_t_sol_out = pred_temp[1]
    ai_t_gas_s1 = pred_temp[2];  ai_t_sol_s1 = pred_temp[3]
    ai_max_t_s2 = np.max(pred_temp[4:24]); ai_max_t_s1 = np.max(pred_temp[24:44])
    ai_decoke_s1 = pred_frac[0]; ai_decoke_tot = pred_frac[1]
    ai_yO2_out = pred_frac[2];   ai_yO2_s1 = pred_frac[3]; ai_yO2_s2_in = pred_frac[4]

    # -----------------
    # 战区 2：COMSOL 求解
    # -----------------
    phy_start = time.perf_counter()
    comsol_status = "Success"
    
    # 传参
    comsol_model.parameter('alpha_reaction', f"{random_x['alpha_reac']}[m^3/(mol*s)]")
    comsol_model.parameter('alpha_h_gs', f"{random_x['alpha_h_gs']}[W/m^3/K]")
    comsol_model.parameter('E_a', f"{random_x['E_a']}[J/mol]")
    comsol_model.parameter('Q_gas_std', f"{random_x['Q_gas_meas']}[m^3/h]")
    comsol_model.parameter('T_gas_in1', f"{random_x['T_gas_in']}[degC]")
    comsol_model.parameter('T_solid_in', f"{random_x['T_sol_in']}[degC]")
    comsol_model.parameter('T_bed2_Top_exp', f"{random_x['T_bed2_in']}[degC]")
    comsol_model.parameter('y_O2_in1', f"{random_x['y_O2_meas']}")
    comsol_model.parameter('w_coke_in', f"{random_x['w_coke_meas']}")
    comsol_model.parameter('M_cat', f"{random_x['M_cat']}[kg/h]")

    try:
        comsol_model.java.sol('sol1').clearSolution()
        comsol_model.solve()
        
        co_t_gas_out = extract_val(comsol_model, 'av3')
        co_t_sol_out = extract_val(comsol_model, 'av4')
        co_t_gas_s1  = extract_val(comsol_model, 'av6')
        co_t_sol_s1  = extract_val(comsol_model, 'av7')
        
        co_pev = extract_pev_vector(comsol_model, 'pev1')
        co_valid_pev = [v for v in co_pev if not pd.isna(v)]
        co_max_t_s2 = np.max(co_valid_pev[0:20]) if len(co_valid_pev) >= 20 else np.nan
        co_max_t_s1 = np.max(co_valid_pev[20:40]) if len(co_valid_pev) >= 40 else np.nan
        
        co_c_coke_out = extract_val(comsol_model, 'av2')
        co_c_coke_s1  = extract_val(comsol_model, 'av9')
        c_coke_in = float(RHO_B * random_x['w_coke_meas'] / M_C)
        co_decoke_s1 = (c_coke_in - co_c_coke_s1) / c_coke_in
        co_decoke_tot = (c_coke_in - co_c_coke_out) / c_coke_in
        
        co_c_o2_out = extract_val(comsol_model, 'av1')
        co_c_o2_s1  = extract_val(comsol_model, 'av10')
        co_c_o2_s2_in = extract_val(comsol_model, 'av11')
        co_yO2_out = calc_o2_fraction(co_c_o2_out, co_t_gas_out)
        co_yO2_s1 = calc_o2_fraction(co_c_o2_s1, co_t_gas_s1)
        co_yO2_s2_in = calc_o2_fraction(co_c_o2_s2_in, random_x['T_bed2_in'])
        
    except Exception as e:
        comsol_status = f"Failed: {str(e)[:50]}"
        print(f"  [!] COMSOL 在外推边界崩溃发散。自动跳过并记录。")
        # 赋予全部 NaN，以保证 CSV 形状对齐
        co_t_gas_out = co_t_sol_out = co_t_gas_s1 = co_t_sol_s1 = np.nan
        co_max_t_s2 = co_max_t_s1 = np.nan
        co_decoke_s1 = co_decoke_tot = np.nan
        co_yO2_out = co_yO2_s1 = co_yO2_s2_in = np.nan

    phy_time = time.perf_counter() - phy_start

    # -----------------
    # 战区 3：数据落盘
    # -----------------
    log_data = {
        'Sample_ID': i,
        'Distance': TARGET_DISTANCE,
        **random_x,
        'Status': comsol_status,
        'AI_Time_s': ai_time, 'COMSOL_Time_s': phy_time,
        
        'AI_Tgas_s1': ai_t_gas_s1, 'CO_Tgas_s1': co_t_gas_s1,
        'AI_Tsol_s1': ai_t_sol_s1, 'CO_Tsol_s1': co_t_sol_s1,
        'AI_Tgas_out': ai_t_gas_out, 'CO_Tgas_out': co_t_gas_out,
        'AI_Tsol_out': ai_t_sol_out, 'CO_Tsol_out': co_t_sol_out,
        
        'AI_MaxT_s1': ai_max_t_s1, 'CO_MaxT_s1': co_max_t_s1,
        'AI_MaxT_s2': ai_max_t_s2, 'CO_MaxT_s2': co_max_t_s2,
        
        'AI_Decoke_s1': ai_decoke_s1, 'CO_Decoke_s1': co_decoke_s1,
        'AI_Decoke_tot': ai_decoke_tot, 'CO_Decoke_tot': co_decoke_tot,
        'AI_yO2_s1': ai_yO2_s1, 'CO_yO2_s1': co_yO2_s1,
        'AI_yO2_s2_in': ai_yO2_s2_in, 'CO_yO2_s2_in': co_yO2_s2_in,
        'AI_yO2_out': ai_yO2_out, 'CO_yO2_out': co_yO2_out
    }
    
    pd.DataFrame([log_data]).to_csv(OUTPUT_CSV, mode='a', header=not os.path.exists(OUTPUT_CSV), index=False)
    
    if comsol_status == "Success":
        err_decoke = abs(ai_decoke_tot - co_decoke_tot) * 100
        print(f"  > 求解成功 | COMSOL 耗时: {phy_time:.1f}s | 脱碳率绝对误差: {err_decoke:.2f}%")

print("\n" + "=" * 60)
print(f"🏁 批量外推测试完毕，所有数据已追加至 {OUTPUT_CSV}")
client.disconnect()

input("\n按下回车键退出程序...")