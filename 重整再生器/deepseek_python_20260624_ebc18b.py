import optuna
import numpy as np
import pandas as pd
import torch
import torch.nn as nn
from sklearn.preprocessing import StandardScaler
import os
from datetime import datetime
import warnings
warnings.filterwarnings('ignore')

os.chdir(os.path.dirname(os.path.abspath(__file__)))

# ==========================================
# 0. 加载数据与 Scaler
# ==========================================
df = pd.read_csv('padsim_full_predictions_with_errors.csv', low_memory=False)
df = df[df['Status'] == 'Success'].copy()

x_cols = [
    'X_alpha_reac', 'X_alpha_h_gs', 'X_E_a', 'X_Q_gas_in', 'X_T_gas_in',
    'X_T_sol_in', 'X_T_bed2_in', 'X_y_O2_in', 'X_w_coke_in', 'X_M_cat'
]

y_temp_cols = ['Y_Tgas_out', 'Y_Tsol_out', 'Y_Tgas_stage1', 'Y_Tsol_stage1']
probe_cols = [c for c in df.columns if c.startswith('Y_Probe_')]
y_temp_cols = y_temp_cols + probe_cols

y_frac_cols = ['Decoke_Rate_Stage1', 'Decoke_Rate_Total', 'Y_yO2_out', 'Y_yO2_stage1', 'Y_yO2_stage2_in']

scaler_X = StandardScaler().fit(df[x_cols].values)
scaler_Y_temp = StandardScaler().fit(df[y_temp_cols].values)

# ==========================================
# 1. 加载模型
# ==========================================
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

def predict_from_phys(phys_params, design_params):
    x = np.array([[
        phys_params['alpha_reac'], phys_params['alpha_h_gs'], phys_params['E_a'],
        design_params['Q_gas_in'], design_params['T_gas_in'], design_params['T_sol_in'],
        design_params['T_bed2_in'], design_params['y_O2_in'], 
        design_params['w_coke_in'], design_params['M_cat']
    ]])
    x_scaled = scaler_X.transform(x)
    with torch.no_grad():
        pred_temp_scaled, pred_frac = model(torch.FloatTensor(x_scaled))
    pred_temp = scaler_Y_temp.inverse_transform(pred_temp_scaled.numpy())[0]
    pred_frac = pred_frac.numpy()[0]
    return {
        'Tgas_out': pred_temp[0],
        'Tsol_out': pred_temp[1],
        'Decoke_total': pred_frac[1],
        'yO2_out': pred_frac[2],
    }

# ==========================================
# 2. 标定配置
# ==========================================
TRUE_PHYS = {'alpha_reac': 9.0e-3, 'alpha_h_gs': 4000.0, 'E_a': -130000.0}

DESIGN_CASES = [
    {'Q_gas_in': 7500, 'T_gas_in': 470, 'T_sol_in': 450, 'T_bed2_in': 460,
     'y_O2_in': 0.006, 'w_coke_in': 0.055, 'M_cat': 700},
    {'Q_gas_in': 9000, 'T_gas_in': 485, 'T_sol_in': 465, 'T_bed2_in': 475,
     'y_O2_in': 0.007, 'w_coke_in': 0.060, 'M_cat': 750},
    {'Q_gas_in': 6800, 'T_gas_in': 455, 'T_sol_in': 440, 'T_bed2_in': 448,
     'y_O2_in': 0.005, 'w_coke_in': 0.050, 'M_cat': 650}
]

OBS_TARGETS = [
    {'Tgas_out': 471.1, 'Tsol_out': 470.7, 'Decoke_total': 0.5620, 'yO2_out': 0.00205},
    {'Tgas_out': 492.0, 'Tsol_out': 493.3, 'Decoke_total': 0.6668, 'yO2_out': 0.00195},
    {'Tgas_out': 458.1, 'Tsol_out': 458.1, 'Decoke_total': 0.4364, 'yO2_out': 0.00348},
]

# ==========================================
# 3. 损失函数设计（平衡各项贡献）
# ==========================================
# 基于诊断数据：
# - 温度偏差 <0.5℃，乘以权重 1.0
# - 脱碳率偏差 <0.02，乘以权重 30 使其贡献与温度相当
# - 氧浓度偏差 ~0.0005，乘以权重 2000 使其贡献与温度相当
LOSS_WEIGHTS = {
    'Tgas_out': 1.0,
    'Tsol_out': 1.0,
    'Decoke_total': 30.0,
    'yO2_out': 2000.0,
}

def compute_loss(phys_params):
    total_loss = 0.0
    for i, case in enumerate(DESIGN_CASES):
        pred = predict_from_phys(phys_params, case)
        target = OBS_TARGETS[i]
        for key in target.keys():
            total_loss += abs(pred[key] - target[key]) * LOSS_WEIGHTS[key]
    return total_loss / (len(DESIGN_CASES) * len(OBS_TARGETS[0]))

# 验证损失函数
print(">>> 损失函数验证...")
base_loss = compute_loss(TRUE_PHYS)
print(f"   真值参数损失: {base_loss:.6f} (应接近 0，实际 >0 表示代理模型偏差)")

# ==========================================
# 4. TPE 标定
# ==========================================
# 基于诊断数据中的扰动敏感性，确定搜索边界
# α_reac: 0.0072-0.0108 (±20%)，但考虑代理模型偏差，扩大到 [0.006, 0.013]
# α_h_gs: 3200-4800 (±20%)，扩大到 [2500, 5000]  
# E_a: -156000~-104000 (±20%)，扩大到 [-160000, -100000]
BOUNDS = {
    'alpha_reac': (0.006, 0.013),
    'alpha_h_gs': (2500.0, 5000.0),
    'E_a': (-160000.0, -100000.0),
}

print(f"\n>>> 开始代理模型标定...")
print(f"   目标：最小化加权绝对误差")
print(f"   权重：T={LOSS_WEIGHTS['Tgas_out']}, Decoke={LOSS_WEIGHTS['Decoke_total']}, yO2={LOSS_WEIGHTS['yO2_out']}")

LOG_FILE = 'calibration_proxy_final_log.csv'
if os.path.exists(LOG_FILE):
    os.remove(LOG_FILE)

def objective(trial):
    alpha_reac = trial.suggest_float('alpha_reac', *BOUNDS['alpha_reac'])
    alpha_h_gs  = trial.suggest_float('alpha_h_gs', *BOUNDS['alpha_h_gs'])
    E_a         = trial.suggest_float('E_a', *BOUNDS['E_a'])
    
    phys = {'alpha_reac': alpha_reac, 'alpha_h_gs': alpha_h_gs, 'E_a': E_a}
    loss = compute_loss(phys)
    
    # 实时日志
    log_entry = {
        'trial': trial.number, 'alpha_reac': alpha_reac,
        'alpha_h_gs': alpha_h_gs, 'E_a': E_a, 'total_loss': loss,
        'timestamp': datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    }
    pd.DataFrame([log_entry]).to_csv(LOG_FILE, mode='a',
                                     header=not os.path.exists(LOG_FILE), index=False)
    
    # 进度打印
    reac_err = abs(alpha_reac - TRUE_PHYS['alpha_reac']) / TRUE_PHYS['alpha_reac'] * 100
    h_err = abs(alpha_h_gs - TRUE_PHYS['alpha_h_gs']) / TRUE_PHYS['alpha_h_gs'] * 100
    Ea_err = abs(E_a - TRUE_PHYS['E_a']) / abs(TRUE_PHYS['E_a']) * 100
    
    print(f"Trial {trial.number:3d} | Loss={loss:.6f} | "
          f"α_reac={alpha_reac:.5e}({reac_err:.1f}%) "
          f"α_h={alpha_h_gs:.0f}({h_err:.1f}%) "
          f"Ea={E_a:.0f}({Ea_err:.1f}%)")
    
    return loss

sampler = optuna.samplers.TPESampler(seed=42, multivariate=True)
study = optuna.create_study(direction='minimize', sampler=sampler)
study.optimize(objective, n_trials=100)

# ==========================================
# 5. 结果汇总
# ==========================================
best = study.best_params
print("\n" + "="*60)
print("🏁 代理模型标定完成")
print("="*60)
print(f"最佳损失值: {study.best_value:.6f}")
print(f"\n{'参数':<15} {'标定值':<15} {'真值':<15} {'相对误差':<10}")
print("-"*55)

for key in ['alpha_reac', 'alpha_h_gs', 'E_a']:
    cal_val = best[key]
    true_val = TRUE_PHYS[key]
    rel_err = abs(cal_val - true_val) / abs(true_val) * 100
    print(f"{key:<15} {cal_val:<15.5e} {true_val:<15.5e} {rel_err:<10.2f}%")

# 验证预测
print(f"\n>>> 标定参数验证:")
print(f"{'工况':<8} {'观测量':<15} {'COMSOL真值':<12} {'标定预测':<12} {'偏差':<12}")
print("-"*60)

cal_phys = {k: best[k] for k in ['alpha_reac', 'alpha_h_gs', 'E_a']}
for i, case in enumerate(DESIGN_CASES):
    pred = predict_from_phys(cal_phys, case)
    target = OBS_TARGETS[i]
    for key in target.keys():
        err = pred[key] - target[key]
        print(f"Case{i+1}   {key:<15} {target[key]:<12.4f} {pred[key]:<12.4f} {err:<12.4f}")

print("="*60)