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
DATA_FILE = 'padsim_dataset_10params_2D_10000.csv'
WEIGHTS_FILE = 'padsim_dual_head_model.pth'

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
# 1. 恢复 Scaler (无需 .pkl 的黑科技)
# ==========================================
print(">>> [1/4] 正在从历史数据重构 Scaler...")
df = pd.read_csv(DATA_FILE)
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
        # 这里必须和训练脚本里的名字严格保持一致：shared_layers
        self.shared_layers = nn.Sequential(
            nn.Linear(input_dim, 256), nn.Mish(),
            nn.Linear(256, 256), nn.Mish(),
            nn.Linear(256, 128), nn.Mish()
        )
        self.head_temp = nn.Linear(128, temp_dim)
        self.head_frac = nn.Sequential(nn.Linear(128, frac_dim), nn.Sigmoid())
        
    def forward(self, x):
        # 这里也要对应改成 shared_layers
        shared_features = self.shared_layers(x)
        return self.head_temp(shared_features), self.head_frac(shared_features)

model = DualHeadMLP(input_dim=len(x_cols), temp_dim=len(y_temp_cols), frac_dim=len(y_frac_cols))
model.load_state_dict(torch.load(WEIGHTS_FILE, map_location='cpu'))
model.eval() # 切换到推理模式

# ==========================================
# 3. 启动 COMSOL 物理引擎
# ==========================================
print(">>> [3/4] 正在启动 COMSOL 物理引擎...")
client = mph.start()
comsol_model = client.load(MODEL_NAME)

# 提取函数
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
# ==========================================
# 4. 随机挑战：巅峰对决
# ==========================================

# 生成一组完全随机的全新参数
random_x = {}
for k, v in BOUNDS.items():
    random_x[k] = np.random.uniform(v[0], v[1])

print(f"\n【随机生成工况】")
print(f" > 本征动力学: alpha_reac={random_x['alpha_reac']:.5e} | alpha_h={random_x['alpha_h_gs']:.1f} | E_a={random_x['E_a']:.1f}")
print(f" > 气相条件: Q_gas={random_x['Q_gas_meas']:.1f} | T_gas_in={random_x['T_gas_in']:.1f} | T_bed2_in={random_x['T_bed2_in']:.1f} | yO2_in={random_x['y_O2_meas']*100:.3f}%")
print(f" > 固相条件: T_sol_in={random_x['T_sol_in']:.1f} | w_coke_in={random_x['w_coke_meas']*100:.3f}% | M_cat={random_x['M_cat']:.1f}")
print("-" * 60)

# -----------------
# 战区 1：AI 推理
# -----------------
print("[AI] 代理模型正在预测...")
ai_start = time.perf_counter()

with torch.no_grad():
    # 修复：手动进行特征名映射
    x_mapped = {
        'X_alpha_reac': random_x['alpha_reac'],
        'X_alpha_h_gs': random_x['alpha_h_gs'],
        'X_E_a':        random_x['E_a'],
        'X_Q_gas_in':   random_x['Q_gas_meas'],
        'X_T_gas_in':   random_x['T_gas_in'],
        'X_T_sol_in':   random_x['T_sol_in'],
        'X_T_bed2_in':  random_x['T_bed2_in'],
        'X_y_O2_in':    random_x['y_O2_meas'],
        'X_w_coke_in':  random_x['w_coke_meas'],
        'X_M_cat':      random_x['M_cat']
    }
    
    # 按照 x_cols 的严格顺序提取数值
    x_input = np.array([[x_mapped[k] for k in x_cols]])
    
    # 数据预处理与张量转换
    x_scaled = scaler_X.transform(x_input)
    x_tensor = torch.FloatTensor(x_scaled)
    
    # 神经网络前向传播
    pred_temp_scaled, pred_frac = model(x_tensor)
    
    # 数据反归一化
    pred_temp = scaler_Y_temp.inverse_transform(pred_temp_scaled.numpy())[0]
    pred_frac = pred_frac.numpy()[0]

ai_time = time.perf_counter() - ai_start
print(f"[AI] 预测完成！耗时: {ai_time*1000:.2f} 毫秒")

# 解析 AI 结果 (4个宏观温度)
ai_t_gas_out = pred_temp[0]; ai_t_sol_out = pred_temp[1]
ai_t_gas_s1 = pred_temp[2];  ai_t_sol_s1 = pred_temp[3]
# 阵列探针最高温 (前20个是二段，后20个是一段)
ai_max_t_s2 = np.max(pred_temp[4:24])
ai_max_t_s1 = np.max(pred_temp[24:44])
# 解析 AI 分率结果
ai_decoke_s1 = pred_frac[0]; ai_decoke_tot = pred_frac[1]
ai_yO2_out = pred_frac[2];   ai_yO2_s1 = pred_frac[3]; ai_yO2_s2_in = pred_frac[4]

# -----------------
# 战区 2：COMSOL 求解
# -----------------
print("\n[Physics] COMSOL 正在求解偏微分方程组...")
phy_start = time.perf_counter()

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
    phy_time = time.perf_counter() - phy_start
    print(f"[Physics] 求解完成！耗时: {phy_time:.2f} 秒")
    
# 提取结果 (宏观温度)
    co_t_gas_out = extract_val(comsol_model, 'av3')
    co_t_sol_out = extract_val(comsol_model, 'av4')
    co_t_gas_s1  = extract_val(comsol_model, 'av6')
    co_t_sol_s1  = extract_val(comsol_model, 'av7')
    
    # 提取探针阵列并求极值
    co_pev = extract_pev_vector(comsol_model, 'pev1')
    co_valid_pev = [v for v in co_pev if not pd.isna(v)]
    co_max_t_s2 = np.max(co_valid_pev[0:20]) if len(co_valid_pev) >= 20 else np.nan
    co_max_t_s1 = np.max(co_valid_pev[20:40]) if len(co_valid_pev) >= 40 else np.nan
    
    # 计算转化率与摩尔分数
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
    print(f"[Physics] 模型发散！COMSOL 无法求解该极端工况！错误: {e}")
    os.system("pause")
    exit()

# ==========================================
# 5. 战报分析
# ==========================================

def print_compare(name, unit, val_ai, val_co):
    err_abs = abs(val_ai - val_co)
    err_rel = (err_abs / abs(val_co)) * 100
    print(f"{name:15s} | MLP 预测: {val_ai:7.2f} {unit:3s} | COMSOL: {val_co:7.2f} {unit:3s} | 相对误差: {err_rel:5.2f}%")

print_compare("一段出口气温", "℃", ai_t_gas_s1, co_t_gas_s1)
print_compare("一段出口固温", "℃", ai_t_sol_s1, co_t_sol_s1)
print_compare("总出口气温", "℃", ai_t_gas_out, co_t_gas_out)
print_compare("总出口固温", "℃", ai_t_sol_out, co_t_sol_out)
print_compare("一段探针最高温", "℃", ai_max_t_s1, co_max_t_s1)
print_compare("二段探针最高温", "℃", ai_max_t_s2, co_max_t_s2)
print("-" * 30)
print_compare("一段脱碳率", "%", ai_decoke_s1*100, co_decoke_s1*100)
print_compare("总计脱碳率", "%", ai_decoke_tot*100, co_decoke_tot*100)
print_compare("一段出口氧分率", "%", ai_yO2_s1*100, co_yO2_s1*100)
print_compare("二段入口氧分率", "%", ai_yO2_s2_in*100, co_yO2_s2_in*100)
print_compare("总出口氧分率", "%", ai_yO2_out*100, co_yO2_out*100)

print("-" * 60)
print(f"MLP 速度是 COMSOL 的 {int((phy_time)/ai_time)} 倍")
print("=" * 60)

# ==========================================
# 6. 将详细对比记录追加到 CSV (仅记录原始值，不进行后处理)
# ==========================================
log_file = 'benchmark_log.csv'
log_data = {
    **random_x,  # 展开输入参数
    'AI_Time_ms': ai_time * 1000, 'COMSOL_Time_s': phy_time,
    
    # 宏观温度对比
    'AI_Tgas_s1': ai_t_gas_s1, 'CO_Tgas_s1': co_t_gas_s1,
    'AI_Tsol_s1': ai_t_sol_s1, 'CO_Tsol_s1': co_t_sol_s1,
    'AI_Tgas_out': ai_t_gas_out, 'CO_Tgas_out': co_t_gas_out,
    'AI_Tsol_out': ai_t_sol_out, 'CO_Tsol_out': co_t_sol_out,
    
    # 探针阵列最高温对比
    'AI_MaxT_s1': ai_max_t_s1, 'CO_MaxT_s1': co_max_t_s1,
    'AI_MaxT_s2': ai_max_t_s2, 'CO_MaxT_s2': co_max_t_s2,
    
    # 质量与转化率指标对比
    'AI_Decoke_s1': ai_decoke_s1, 'CO_Decoke_s1': co_decoke_s1,
    'AI_Decoke_tot': ai_decoke_tot, 'CO_Decoke_tot': co_decoke_tot,
    'AI_yO2_s1': ai_yO2_s1, 'CO_yO2_s1': co_yO2_s1,
    'AI_yO2_s2_in': ai_yO2_s2_in, 'CO_yO2_s2_in': co_yO2_s2_in,
    'AI_yO2_out': ai_yO2_out, 'CO_yO2_out': co_yO2_out
}
pd.DataFrame([log_data]).to_csv(log_file, mode='a', header=not os.path.exists(log_file), index=False)

client.disconnect()
os.system("pause")