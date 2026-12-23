import optuna
import numpy as np
import pandas as pd
import torch
import torch.nn as nn
from sklearn.preprocessing import StandardScaler
import mph
import os
from datetime import datetime
import warnings
warnings.filterwarnings('ignore')

os.chdir(os.path.dirname(os.path.abspath(__file__)))

# ==========================================
# 0. 配置：选择实际可用的 6 个探针索引
# ==========================================
# 40 个探针的坐标顺序（上半段 y<0 共20个，下半段 y>0 共20个）
# 上半段：y = -2.029, -1.667, -1.305, -0.943 (每个高度5个径向 r=0.28,0.34,0.4,0.46,0.52)
# 下半段：y = 0.143, 0.505, 0.867, 1.229 (每个高度5个径向)
# 根据现场仪表位置，建议选择以下 6 个点（可自定义）：
#   点1：上半段出口附近中心 (r=0.4, y=-2.029)        -> 索引 2
#   点2：上半段中部中心 (r=0.4, y=-1.667)            -> 索引 7
#   点3：上半段下部中心 (r=0.4, y=-0.943)            -> 索引 17
#   点4：下半段入口附近中心 (r=0.4, y=0.143)         -> 索引 22
#   点5：下半段中部中心 (r=0.4, y=0.505)             -> 索引 27
#   点6：下半段出口中心 (r=0.4, y=1.229)             -> 索引 37
SELECTED_PROBE_INDICES = [2, 7, 17, 22, 27, 37]  # 用户可根据需要修改

# ==========================================
# 1. 加载数据与模型
# ==========================================
df = pd.read_csv('padsim_full_predictions_with_errors.csv', low_memory=False)
df = df[df['Status'] == 'Success'].copy()

x_cols = [
    'X_alpha_reac', 'X_alpha_h_gs', 'X_E_a', 'X_Q_gas_in', 'X_T_gas_in',
    'X_T_sol_in', 'X_T_bed2_in', 'X_y_O2_in', 'X_w_coke_in', 'X_M_cat'
]

# 模型输出（训练时使用所有 44 个温度 + 5 个分率）
y_temp_cols = ['Y_Tgas_out', 'Y_Tsol_out', 'Y_Tgas_stage1', 'Y_Tsol_stage1']
probe_cols = [c for c in df.columns if c.startswith('Y_Probe_')]
y_temp_cols = y_temp_cols + probe_cols  # 44 维
y_frac_cols = ['Decoke_Rate_Stage1', 'Decoke_Rate_Total', 
               'Y_yO2_out', 'Y_yO2_stage1', 'Y_yO2_stage2_in']

scaler_X = StandardScaler().fit(df[x_cols].values)
scaler_Y_temp = StandardScaler().fit(df[y_temp_cols].values)

class DualHeadMLP(nn.Module):
    def __init__(self, input_dim, temp_dim, frac_dim):
        super().__init__()
        self.shared_layers = nn.Sequential(
            nn.Linear(input_dim, 256), nn.Mish(),
            nn.Linear(256, 256), nn.Mish(),
            nn.Linear(256, 128), nn.Mish()
        )
        self.head_temp = nn.Linear(128, temp_dim)
        self.head_frac = nn.Sequential(nn.Linear(128, frac_dim), nn.Sigmoid())
    def forward(self, x):
        features = self.shared_layers(x)
        return self.head_temp(features), self.head_frac(features)

model = DualHeadMLP(10, len(y_temp_cols), len(y_frac_cols))
model.load_state_dict(torch.load('padsim_dual_head_model.pth', map_location='cpu'))
model.eval()

# 精简后的预测函数：仅返回 4 个宏观温度 + 6 个探针 + 2 脱碳率 + 3 氧浓度（共15维）
def predict_reduced(phys_params, design_params):
    x = np.array([[
        phys_params['alpha_reac'], phys_params['alpha_h_gs'], phys_params['E_a'],
        design_params['Q_gas_in'], design_params['T_gas_in'], design_params['T_sol_in'],
        design_params['T_bed2_in'], design_params['y_O2_in'], 
        design_params['w_coke_in'], design_params['M_cat']
    ]])
    x_scaled = scaler_X.transform(x)
    with torch.no_grad():
        pred_temp_scaled, pred_frac = model(torch.FloatTensor(x_scaled))
    # 全 44 维温度反归一化
    pred_temp_full = scaler_Y_temp.inverse_transform(pred_temp_scaled.numpy())[0]
    # 分率输出
    pred_frac = pred_frac.numpy()[0]
    
    # 提取：宏观温度（前4个）+ 选中的探针温度（索引偏移4，因为宏观在前）
    macro_temps = pred_temp_full[:4]
    selected_probe_temps = pred_temp_full[4:][SELECTED_PROBE_INDICES]
    
    reduced_vector = np.concatenate([
        macro_temps,                # 4 维
        selected_probe_temps,       # 6 维
        pred_frac[[0, 1, 2, 3, 4]] # 5 维（脱碳率+氧浓度）
    ])
    return reduced_vector  # 总长度 = 4+6+5 = 15

# ==========================================
# 2. 生成 COMSOL 真值（使用 5~7 组工况）
# ==========================================
TRUE_PHYS = {'alpha_reac': 9.0e-3, 'alpha_h_gs': 4000.0, 'E_a': -130000.0}

# 选取 7 组不同操作条件（可增加以提高鲁棒性，会议中提到7组）
DESIGN_CASES = [
    {'Q_gas_in': 7500, 'T_gas_in': 470, 'T_sol_in': 450, 'T_bed2_in': 460,
     'y_O2_in': 0.006, 'w_coke_in': 0.055, 'M_cat': 700},
    {'Q_gas_in': 9000, 'T_gas_in': 485, 'T_sol_in': 465, 'T_bed2_in': 475,
     'y_O2_in': 0.007, 'w_coke_in': 0.060, 'M_cat': 750},
    {'Q_gas_in': 6800, 'T_gas_in': 455, 'T_sol_in': 440, 'T_bed2_in': 448,
     'y_O2_in': 0.005, 'w_coke_in': 0.050, 'M_cat': 650},
    {'Q_gas_in': 8200, 'T_gas_in': 460, 'T_sol_in': 455, 'T_bed2_in': 465,
     'y_O2_in': 0.0065, 'w_coke_in': 0.057, 'M_cat': 720},
    {'Q_gas_in': 7000, 'T_gas_in': 475, 'T_sol_in': 445, 'T_bed2_in': 455,
     'y_O2_in': 0.0055, 'w_coke_in': 0.053, 'M_cat': 680},
    {'Q_gas_in': 7800, 'T_gas_in': 465, 'T_sol_in': 460, 'T_bed2_in': 470,
     'y_O2_in': 0.0062, 'w_coke_in': 0.056, 'M_cat': 710},
    {'Q_gas_in': 8600, 'T_gas_in': 480, 'T_sol_in': 470, 'T_bed2_in': 478,
     'y_O2_in': 0.0075, 'w_coke_in': 0.062, 'M_cat': 760},
]

# COMSOL 求解，提取精简观测量
P_ABS = 300000.0
R_CONST = 8.314
RHO_B = 560.0
M_C = 0.012

client = mph.start()
comsol_model = client.load('Regenerator14.mph')

comsol_model.parameter('alpha_reaction', f"{TRUE_PHYS['alpha_reac']}[m^3/(mol*s)]")
comsol_model.parameter('alpha_h_gs', f"{TRUE_PHYS['alpha_h_gs']}[W/m^3/K]")
comsol_model.parameter('E_a', f"{TRUE_PHYS['E_a']}[J/mol]")

def extract_val(m, tag):
    try:
        v = m.java.result().numerical(tag).computeResult()[0][0]
        return float(v[0]) if hasattr(v, '__len__') else float(v)
    except:
        return np.nan

def extract_pev(m, tag):
    try:
        raw = m.java.result().numerical(tag).computeResult()[0][-1]
        return [float(v) for v in raw]
    except:
        return []

OBS_TARGETS = []
print("生成 COMSOL 真值...")
for i, case in enumerate(DESIGN_CASES):
    comsol_model.parameter('Q_gas_std', f"{case['Q_gas_in']}[m^3/h]")
    comsol_model.parameter('T_gas_in1', f"{case['T_gas_in']}[degC]")
    comsol_model.parameter('T_solid_in', f"{case['T_sol_in']}[degC]")
    comsol_model.parameter('T_bed2_Top_exp', f"{case['T_bed2_in']}[degC]")
    comsol_model.parameter('y_O2_in1', f"{case['y_O2_in']}")
    comsol_model.parameter('w_coke_in', f"{case['w_coke_in']}")
    comsol_model.parameter('M_cat', f"{case['M_cat']}[kg/h]")
    
    comsol_model.java.sol('sol1').clearSolution()
    comsol_model.solve()
    
    Tgas_out = extract_val(comsol_model, 'av3')
    Tsol_out = extract_val(comsol_model, 'av4')
    Tgas_s1 = extract_val(comsol_model, 'av6')
    Tsol_s1 = extract_val(comsol_model, 'av7')
    
    # 所有探针
    pev = extract_pev(comsol_model, 'pev1')
    all_probes = pev[:40] if len(pev) >= 40 else [np.nan]*40
    selected_probes = [all_probes[idx] for idx in SELECTED_PROBE_INDICES]
    
    c_coke_out = extract_val(comsol_model, 'av2')
    c_coke_s1 = extract_val(comsol_model, 'av9')
    c_coke_in = RHO_B * case['w_coke_in'] / M_C
    Decoke_s1 = (c_coke_in - c_coke_s1) / c_coke_in if not np.isnan(c_coke_s1) else np.nan
    Decoke_tot = (c_coke_in - c_coke_out) / c_coke_in if not np.isnan(c_coke_out) else np.nan
    
    c_o2_out = extract_val(comsol_model, 'av1')
    c_o2_s1 = extract_val(comsol_model, 'av10')
    c_o2_s2_in = extract_val(comsol_model, 'av11')
    yO2_out = c_o2_out * (R_CONST * (Tgas_out + 273.15)) / P_ABS if not np.isnan(Tgas_out) else np.nan
    yO2_s1 = c_o2_s1 * (R_CONST * (Tgas_s1 + 273.15)) / P_ABS if not np.isnan(Tgas_s1) else np.nan
    yO2_s2_in = c_o2_s2_in * (R_CONST * (case['T_bed2_in'] + 273.15)) / P_ABS if not np.isnan(case['T_bed2_in']) else np.nan
    
    target_vec = np.array([
        Tgas_out, Tsol_out, Tgas_s1, Tsol_s1,
        *selected_probes,
        Decoke_s1, Decoke_tot,
        yO2_out, yO2_s1, yO2_s2_in
    ])
    OBS_TARGETS.append(target_vec)
    print(f"工况 {i+1}/{len(DESIGN_CASES)} 完成, Tgas_out={Tgas_out:.1f}, Decoke_tot={Decoke_tot*100:.1f}%")

client.disconnect()

# ==========================================
# 3. 损失函数（严格遵循您的设定）
# ==========================================
T_TOL = 0.5           # K
DECOKE_TOL = 0.005    # 0.5%
YO2_TOL = 0.001       # 0.1%

W_TEMP = 1.0
W_DECOKE = 100.0
W_YO2 = 100.0

def compute_loss(phys_params):
    total_loss = 0.0
    for case, target in zip(DESIGN_CASES, OBS_TARGETS):
        pred = predict_reduced(phys_params, case)
        # 前10维是温度（4宏观+6探针）
        temp_err = np.abs(pred[:10] - target[:10]) / T_TOL
        loss_temp = np.nanmean(temp_err)
        # 脱碳率 (索引10,11)
        decoke_err = np.abs(pred[10:12] - target[10:12]) / DECOKE_TOL
        loss_decoke = np.nanmean(decoke_err)
        # 氧浓度 (索引12,13,14)
        o2_err = np.abs(pred[12:15] - target[12:15]) / YO2_TOL
        loss_o2 = np.nanmean(o2_err)
        total_loss += W_TEMP * loss_temp + W_DECOKE * loss_decoke + W_YO2 * loss_o2
    return total_loss

# 验证损失函数（真值参数应接近零）
true_loss = compute_loss(TRUE_PHYS)
print(f"真值参数损失: {true_loss:.4f}")

# ==========================================
# 4. TPE 标定
# ==========================================
BOUNDS = {
    'alpha_reac': (df['X_alpha_reac'].min(), df['X_alpha_reac'].max()),
    'alpha_h_gs': (df['X_alpha_h_gs'].min(), df['X_alpha_h_gs'].max()),
    'E_a': (df['X_E_a'].min(), df['X_E_a'].max()),
}

LOG_FILE = 'calibration_reduced_6probes.csv'
if os.path.exists(LOG_FILE):
    os.remove(LOG_FILE)

def objective(trial):
    alpha_reac = trial.suggest_float('alpha_reac', *BOUNDS['alpha_reac'])
    alpha_h_gs  = trial.suggest_float('alpha_h_gs', *BOUNDS['alpha_h_gs'])
    E_a         = trial.suggest_float('E_a', *BOUNDS['E_a'])
    phys = {'alpha_reac': alpha_reac, 'alpha_h_gs': alpha_h_gs, 'E_a': E_a}
    loss = compute_loss(phys)
    
    log_entry = {
        'trial': trial.number, 'alpha_reac': alpha_reac,
        'alpha_h_gs': alpha_h_gs, 'E_a': E_a, 'total_loss': loss,
    }
    pd.DataFrame([log_entry]).to_csv(LOG_FILE, mode='a',
                                     header=not os.path.exists(LOG_FILE), index=False)
    reac_err = abs(alpha_reac - TRUE_PHYS['alpha_reac']) / TRUE_PHYS['alpha_reac'] * 100
    h_err = abs(alpha_h_gs - TRUE_PHYS['alpha_h_gs']) / TRUE_PHYS['alpha_h_gs'] * 100
    Ea_err = abs(E_a - TRUE_PHYS['E_a']) / abs(TRUE_PHYS['E_a']) * 100
    print(f"Trial {trial.number:3d} | Loss={loss:.4f} | "
          f"α_reac={alpha_reac:.5e}(±{reac_err:.1f}%) "
          f"α_h={alpha_h_gs:.0f}(±{h_err:.1f}%) "
          f"Ea={E_a:.0f}(±{Ea_err:.1f}%)")
    return loss

sampler = optuna.samplers.TPESampler(seed=42, multivariate=True)
study = optuna.create_study(direction='minimize', sampler=sampler)
study.optimize(objective, n_trials=50)

# ==========================================
# 5. 结果汇总
# ==========================================
best = study.best_params
print(f"\n标定完成，最佳损失: {study.best_value:.4f}")
print(f"{'参数':<15} {'标定值':<15} {'真值':<15} {'相对误差':<10}")
for key in ['alpha_reac', 'alpha_h_gs', 'E_a']:
    cal = best[key]
    true = TRUE_PHYS[key]
    err = abs(cal - true) / abs(true) * 100
    print(f"{key:<15} {cal:<15.5e} {true:<15.5e} {err:<10.2f}%")