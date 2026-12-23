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
# 0. 加载数据与模型
# ==========================================
df = pd.read_csv('padsim_full_predictions_with_errors.csv', low_memory=False)
df = df[df['Status'] == 'Success'].copy()

x_cols = [
    'X_alpha_reac', 'X_alpha_h_gs', 'X_E_a', 'X_Q_gas_in', 'X_T_gas_in',
    'X_T_sol_in', 'X_T_bed2_in', 'X_y_O2_in', 'X_w_coke_in', 'X_M_cat'
]

# ★★★ 完整输出列 ★★★
y_temp_cols = ['Y_Tgas_out', 'Y_Tsol_out', 'Y_Tgas_stage1', 'Y_Tsol_stage1']
probe_cols = [c for c in df.columns if c.startswith('Y_Probe_')]
y_temp_cols = y_temp_cols + probe_cols  # 44 维
y_frac_cols = ['Decoke_Rate_Stage1', 'Decoke_Rate_Total', 
               'Y_yO2_out', 'Y_yO2_stage1', 'Y_yO2_stage2_in']  # 5 维

print(f"温度输出: {len(y_temp_cols)} 维 (4 宏观 + {len(probe_cols)} 探针)")
print(f"分率输出: {len(y_frac_cols)} 维")
print(f"总观测量: {len(y_temp_cols) + len(y_frac_cols)} 维")

scaler_X = StandardScaler().fit(df[x_cols].values)
scaler_Y_temp = StandardScaler().fit(df[y_temp_cols].values)

# 分率输出是 Sigmoid，不需要反归一化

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

def predict_full(phys_params, design_params):
    """
    返回完整的 49 维预测向量
    """
    x = np.array([[
        phys_params['alpha_reac'], phys_params['alpha_h_gs'], phys_params['E_a'],
        design_params['Q_gas_in'], design_params['T_gas_in'], design_params['T_sol_in'],
        design_params['T_bed2_in'], design_params['y_O2_in'], 
        design_params['w_coke_in'], design_params['M_cat']
    ]])
    x_scaled = scaler_X.transform(x)
    with torch.no_grad():
        pred_temp_scaled, pred_frac = model(torch.FloatTensor(x_scaled))
    
    # 温度反归一化
    pred_temp = scaler_Y_temp.inverse_transform(pred_temp_scaled.numpy())[0]
    # 分率直接使用（Sigmoid 输出）
    pred_frac = pred_frac.numpy()[0]
    
    return np.concatenate([pred_temp, pred_frac])

# ==========================================
# 1. 生成 5 个工况的 COMSOL 真值
# ==========================================
print("\n" + "="*70)
print("阶段一：生成 5 个工况的 COMSOL 真值（所有可用观测量）")
print("="*70)

TRUE_PHYS = {'alpha_reac': 9.0e-3, 'alpha_h_gs': 4000.0, 'E_a': -130000.0}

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
]

# 启动 COMSOL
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
    """提取探针向量"""
    try:
        raw = m.java.result().numerical(tag).computeResult()[0][-1]
        return [float(v) for v in raw]
    except:
        return []

OBS_TARGETS = []  # 每个元素是 49 维向量

for i, case in enumerate(DESIGN_CASES):
    print(f"\n求解工况 {i+1}...")
    comsol_model.parameter('Q_gas_std', f"{case['Q_gas_in']}[m^3/h]")
    comsol_model.parameter('T_gas_in1', f"{case['T_gas_in']}[degC]")
    comsol_model.parameter('T_solid_in', f"{case['T_sol_in']}[degC]")
    comsol_model.parameter('T_bed2_Top_exp', f"{case['T_bed2_in']}[degC]")
    comsol_model.parameter('y_O2_in1', f"{case['y_O2_in']}")
    comsol_model.parameter('w_coke_in', f"{case['w_coke_in']}")
    comsol_model.parameter('M_cat', f"{case['M_cat']}[kg/h]")
    
    comsol_model.java.sol('sol1').clearSolution()
    comsol_model.solve()
    
    # 提取所有温度观测量
    Tgas_out = extract_val(comsol_model, 'av3')
    Tsol_out = extract_val(comsol_model, 'av4')
    Tgas_s1 = extract_val(comsol_model, 'av6')
    Tsol_s1 = extract_val(comsol_model, 'av7')
    
    # 提取探针温度
    pev = extract_pev(comsol_model, 'pev1')
    probe_temps = pev[:40] if len(pev) >= 40 else [np.nan]*40
    
    # 提取分率观测量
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
    
    # 组装完整观测向量（与 MLP 输出顺序一致）
    target_vector = np.array([
        Tgas_out, Tsol_out, Tgas_s1, Tsol_s1,  # 4 宏观温度
        *probe_temps,                            # 40 探针温度
        Decoke_s1, Decoke_tot,                  # 脱碳率
        yO2_out, yO2_s1, yO2_s2_in             # 氧浓度
    ])
    
    OBS_TARGETS.append(target_vector)
    print(f"  观测向量维度: {len(target_vector)}")
    print(f"  宏观: Tgas={Tgas_out:.1f}, Tsol={Tsol_out:.1f}, Decoke={Decoke_tot*100:.1f}%, yO2={yO2_out:.5f}")

client.disconnect()

# ==========================================
# 2. 损失函数（使用容差归一化，与您之前一致）
# ==========================================
print(f"\n{'='*70}")
print(f"阶段二：TPE 标定（5 工况 × {len(y_temp_cols)+len(y_frac_cols)} 观测量）")
print(f"总方程数: {5 * (len(y_temp_cols)+len(y_frac_cols))}")
print(f"{'='*70}")

# 容差与权重（严格遵循您的设定）
T_TOL = 0.5
DECOKE_TOL = 0.005
YO2_TOL = 0.001

W_TEMP = 1.0
W_DECOKE = 100.0
W_YO2 = 100.0

def compute_loss(phys_params):
    total_loss = 0.0
    for i, case in enumerate(DESIGN_CASES):
        pred = predict_full(phys_params, case)
        target = OBS_TARGETS[i]
        
        # 温度组
        temp_err = np.abs(pred[:44] - target[:44]) / T_TOL
        loss_temp = np.nanmean(temp_err)
        # 脱碳率组
        decoke_err = np.abs(pred[44:46] - target[44:46]) / DECOKE_TOL
        loss_decoke = np.nanmean(decoke_err)
        # 氧浓度组
        yo2_err = np.abs(pred[46:49] - target[46:49]) / YO2_TOL
        loss_o2 = np.nanmean(yo2_err)
        
        total_loss += (W_TEMP * loss_temp + 
                       W_DECOKE * loss_decoke + 
                       W_YO2 * loss_o2)
    return total_loss

# 验证损失函数
true_loss = compute_loss(TRUE_PHYS)
print(f"真值参数损失: {true_loss:.2f} (应接近 0)")

# 参数灵敏度测试
print("\n参数灵敏度验证（±10%）：")
for key in TRUE_PHYS:
    test_phys = TRUE_PHYS.copy()
    test_phys[key] *= 1.1
    loss_plus = compute_loss(test_phys)
    test_phys[key] *= 0.8
    loss_minus = compute_loss(test_phys)
    print(f"  {key:15s}: {loss_minus:.1f} (90%) ← {true_loss:.1f} → {loss_plus:.1f} (110%)  "
          f"Δ={(loss_plus+loss_minus)/2-true_loss:.1f}")

# ==========================================
# 3. TPE 优化（30-50 轮，匹配您之前经验）
# ==========================================
BOUNDS = {
    'alpha_reac': (df['X_alpha_reac'].min(), df['X_alpha_reac'].max()),
    'alpha_h_gs': (df['X_alpha_h_gs'].min(), df['X_alpha_h_gs'].max()),
    'E_a': (df['X_E_a'].min(), df['X_E_a'].max()),
}

LOG_FILE = 'calibration_full49obs_log.csv'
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
    print(f"Trial {trial.number:3d} | Loss={loss:.1f} | "
          f"α_reac={alpha_reac:.5e}(±{reac_err:.1f}%) "
          f"α_h={alpha_h_gs:.0f}(±{h_err:.1f}%) "
          f"Ea={E_a:.0f}(±{Ea_err:.1f}%)")
    
    return loss

sampler = optuna.samplers.TPESampler(seed=42, multivariate=True)
study = optuna.create_study(direction='minimize', sampler=sampler)
study.optimize(objective, n_trials=50)

# ==========================================
# 4. 结果
# ==========================================
best = study.best_params
print(f"\n{'='*70}")
print("标定结果")
print(f"{'='*70}")
print(f"最佳损失: {study.best_value:.2f}")
print(f"总约束数: {5 * (len(y_temp_cols)+len(y_frac_cols))}")
print(f"\n{'参数':<15} {'标定值':<15} {'真值':<15} {'相对误差':<10}")
print("-"*55)

for key in ['alpha_reac', 'alpha_h_gs', 'E_a']:
    cal_val = best[key]
    true_val = TRUE_PHYS[key]
    rel_err = abs(cal_val - true_val) / abs(true_val) * 100
    print(f"{key:<15} {cal_val:<15.5e} {true_val:<15.5e} {rel_err:<10.2f}%")

print("="*70)