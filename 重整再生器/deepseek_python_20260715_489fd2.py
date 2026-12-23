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

# ===================================================================
# 0. 全局配置
# ===================================================================
SELECTED_PROBE_INDICES = [2, 7, 17, 22, 27, 37]   # 现场可用的 6 个探针索引
NOISE_LEVELS = [0.0, 0.01, 0.02, 0.05, 0.1, 0.15, 0.2, 0.25, 0.35, 0.5]            # 相对噪声水平
N_TRIALS = 300                                      # 每个噪声水平下的 TPE 试验次数
RESULTS_CSV = 'calibration_noise_detailed.csv'     # 所有 trial 的详细日志
SUMMARY_CSV = 'calibration_noise_summary.csv'      # 各噪声水平的最佳结果及真值损失

# 容差与损失权重（会议决策）
T_TOL = 0.5
DECOKE_TOL = 0.005
YO2_TOL = 0.001
W_TEMP = 1.0
W_DECOKE = 10.0
W_YO2 = 100.0

# ===================================================================
# 1. 代理模型加载（仅一次）
# ===================================================================
df = pd.read_csv('padsim_full_predictions_with_errors.csv', low_memory=False)
df = df[df['Status'] == 'Success'].copy()

x_cols = [
    'X_alpha_reac', 'X_alpha_h_gs', 'X_E_a', 'X_Q_gas_in', 'X_T_gas_in',
    'X_T_sol_in', 'X_T_bed2_in', 'X_y_O2_in', 'X_w_coke_in', 'X_M_cat'
]

y_temp_cols = ['Y_Tgas_out', 'Y_Tsol_out', 'Y_Tgas_stage1', 'Y_Tsol_stage1']
probe_cols = [c for c in df.columns if c.startswith('Y_Probe_')]
y_temp_cols = y_temp_cols + probe_cols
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

def predict_reduced(phys_params, design_params):
    """返回精简观测向量：4宏观温+6探针+5分率"""
    x = np.array([[
        phys_params['alpha_reac'], phys_params['alpha_h_gs'], phys_params['E_a'],
        design_params['Q_gas_in'], design_params['T_gas_in'], design_params['T_sol_in'],
        design_params['T_bed2_in'], design_params['y_O2_in'], 
        design_params['w_coke_in'], design_params['M_cat']
    ]])
    x_scaled = scaler_X.transform(x)
    with torch.no_grad():
        pred_temp_scaled, pred_frac = model(torch.FloatTensor(x_scaled))
    pred_temp_full = scaler_Y_temp.inverse_transform(pred_temp_scaled.numpy())[0]
    macro_temps = pred_temp_full[:4]
    selected_probe_temps = pred_temp_full[4:][SELECTED_PROBE_INDICES]
    pred_frac = pred_frac.numpy()[0]
    return np.concatenate([macro_temps, selected_probe_temps, pred_frac[[0,1,2,3,4]]])

# ===================================================================
# 2. 真值参数与设计工况定义
# ===================================================================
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
    {'Q_gas_in': 7800, 'T_gas_in': 465, 'T_sol_in': 460, 'T_bed2_in': 470,
     'y_O2_in': 0.0062, 'w_coke_in': 0.056, 'M_cat': 710},
    {'Q_gas_in': 8600, 'T_gas_in': 480, 'T_sol_in': 470, 'T_bed2_in': 478,
     'y_O2_in': 0.0075, 'w_coke_in': 0.062, 'M_cat': 760},
]

# 操作变量范围（用于噪声幅度计算）
X_ranges = {
    'Q_gas_in': 11300 - 6800,
    'T_gas_in': 491 - 451,
    'T_sol_in': 470.7 - 430.7,
    'T_bed2_in': 488.3 - 448.3,
    'y_O2_in': 0.0080 - 0.0042,
    'w_coke_in': 0.0685 - 0.0460,
    'M_cat': 820 - 570
}

# ===================================================================
# 3. 生成无噪声的 COMSOL 真值观测（仅运行一次）
# ===================================================================
def extract_val(m, tag):
    try:
        v = m.java.result().numerical(tag).computeResult()[0][0]
        return float(v[0]) if hasattr(v, '__len__') else float(v)
    except: return np.nan

def extract_pev(m, tag):
    try:
        raw = m.java.result().numerical(tag).computeResult()[0][-1]
        return [float(v) for v in raw]
    except: return []

def generate_clean_targets():
    P_ABS, R_CONST, RHO_B, M_C = 300000.0, 8.314, 560.0, 0.012
    client = mph.start()
    comsol = client.load('Regenerator14.mph')
    comsol.parameter('alpha_reaction', f"{TRUE_PHYS['alpha_reac']}[m^3/(mol*s)]")
    comsol.parameter('alpha_h_gs', f"{TRUE_PHYS['alpha_h_gs']}[W/m^3/K]")
    comsol.parameter('E_a', f"{TRUE_PHYS['E_a']}[J/mol]")

    targets = []
    for case in DESIGN_CASES:
        comsol.parameter('Q_gas_std', f"{case['Q_gas_in']}[m^3/h]")
        comsol.parameter('T_gas_in1', f"{case['T_gas_in']}[degC]")
        comsol.parameter('T_solid_in', f"{case['T_sol_in']}[degC]")
        comsol.parameter('T_bed2_Top_exp', f"{case['T_bed2_in']}[degC]")
        comsol.parameter('y_O2_in1', f"{case['y_O2_in']}")
        comsol.parameter('w_coke_in', f"{case['w_coke_in']}")
        comsol.parameter('M_cat', f"{case['M_cat']}[kg/h]")
        comsol.java.sol('sol1').clearSolution()
        comsol.solve()

        Tgas_out = extract_val(comsol, 'av3')
        Tsol_out = extract_val(comsol, 'av4')
        Tgas_s1 = extract_val(comsol, 'av6')
        Tsol_s1 = extract_val(comsol, 'av7')
        pev = extract_pev(comsol, 'pev1')
        all_probes = pev[:40] if len(pev)>=40 else [np.nan]*40
        sel_probes = [all_probes[idx] for idx in SELECTED_PROBE_INDICES]

        c_coke_out = extract_val(comsol, 'av2')
        c_coke_s1 = extract_val(comsol, 'av9')
        c_in = RHO_B * case['w_coke_in'] / M_C
        Decoke_s1 = (c_in - c_coke_s1)/c_in if not np.isnan(c_coke_s1) else np.nan
        Decoke_tot = (c_in - c_coke_out)/c_in if not np.isnan(c_coke_out) else np.nan

        c_o2_out = extract_val(comsol, 'av1')
        c_o2_s1 = extract_val(comsol, 'av10')
        c_o2_s2_in = extract_val(comsol, 'av11')
        yO2_out = c_o2_out * R_CONST * (Tgas_out+273.15) / P_ABS if not np.isnan(Tgas_out) else np.nan
        yO2_s1 = c_o2_s1 * R_CONST * (Tgas_s1+273.15) / P_ABS if not np.isnan(Tgas_s1) else np.nan
        yO2_s2_in = c_o2_s2_in * R_CONST * (case['T_bed2_in']+273.15) / P_ABS if not np.isnan(case['T_bed2_in']) else np.nan

        targets.append(np.array([
            Tgas_out, Tsol_out, Tgas_s1, Tsol_s1,
            *sel_probes,
            Decoke_s1, Decoke_tot, yO2_out, yO2_s1, yO2_s2_in
        ]))
    client.disconnect()
    return targets

print("正在生成 COMSOL 无噪声真值...")
CLEAN_TARGETS = generate_clean_targets()

# ===================================================================
# 4. 噪声添加函数
# ===================================================================
def add_noise_to_observation(clean_target, noise_level):
    noisy = clean_target.copy()
    mask = ~np.isnan(clean_target)
    sigma = noise_level * np.abs(clean_target)
    sigma[~mask] = 0.0
    sigma[sigma < 1e-9] = noise_level * 1e-6
    noisy[mask] += np.random.normal(0, sigma[mask])
    return noisy

def add_noise_to_design(case, noise_level):
    noisy = case.copy()
    for key in case:
        sigma = noise_level * X_ranges[key]
        noisy[key] += np.random.normal(0, sigma)
    return noisy

def generate_noisy_dataset(noise_level):
    noisy_designs = [add_noise_to_design(case, noise_level) for case in DESIGN_CASES]
    noisy_targets = [add_noise_to_observation(clean, noise_level) for clean in CLEAN_TARGETS]
    return noisy_designs, noisy_targets

# ===================================================================
# 5. 损失函数（使用给定的噪声数据）
# ===================================================================
def compute_loss(phys, designs, targets):
    total_loss = 0.0
    for case, target in zip(designs, targets):
        pred = predict_reduced(phys, case)
        temp_err = np.abs(pred[:10] - target[:10]) / T_TOL
        loss_temp = np.nanmean(temp_err)
        decoke_err = np.abs(pred[10:12] - target[10:12]) / DECOKE_TOL
        loss_decoke = np.nanmean(decoke_err)
        o2_err = np.abs(pred[12:15] - target[12:15]) / YO2_TOL
        loss_o2 = np.nanmean(o2_err)
        total_loss += W_TEMP * loss_temp + W_DECOKE * loss_decoke + W_YO2 * loss_o2
    return total_loss

# ===================================================================
# 6. 参数搜索边界
# ===================================================================
BOUNDS = {
    'alpha_reac': (df['X_alpha_reac'].min(), df['X_alpha_reac'].max()),
    'alpha_h_gs': (df['X_alpha_h_gs'].min(), df['X_alpha_h_gs'].max()),
    'E_a': (df['X_E_a'].min(), df['X_E_a'].max()),
}

# ===================================================================
# 7. 不同噪声水平下的标定循环
# ===================================================================
if os.path.exists(RESULTS_CSV):
    os.remove(RESULTS_CSV)

summary_rows = []

for noise_level in NOISE_LEVELS:
    print(f"\n{'='*60}")
    print(f"开始处理噪声水平 = {noise_level:.2f}")
    print(f"{'='*60}")

    # 生成带噪声的数据集
    noisy_designs, noisy_targets = generate_noisy_dataset(noise_level)

    # -------------------- 计算真值参数损失 --------------------
    true_loss = compute_loss(TRUE_PHYS, noisy_designs, noisy_targets)
    print(f"真值参数损失 (噪声={noise_level}): {true_loss:.2f}")

    # -------------------- TPE 优化 --------------------
    def objective(trial):
        alpha_reac = trial.suggest_float('alpha_reac', *BOUNDS['alpha_reac'])
        alpha_h_gs  = trial.suggest_float('alpha_h_gs', *BOUNDS['alpha_h_gs'])
        E_a         = trial.suggest_float('E_a', *BOUNDS['E_a'])
        phys = {'alpha_reac': alpha_reac, 'alpha_h_gs': alpha_h_gs, 'E_a': E_a}
        loss = compute_loss(phys, noisy_designs, noisy_targets)

        # 记录详细日志
        log_entry = {
            'noise_level': noise_level,
            'trial': trial.number,
            'alpha_reac': alpha_reac,
            'alpha_h_gs': alpha_h_gs,
            'E_a': E_a,
            'loss': loss,
            'true_param_loss': true_loss,   # 记录当前噪声下的真值损失，便于对比
            'timestamp': datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        }
        pd.DataFrame([log_entry]).to_csv(RESULTS_CSV, mode='a',
                                         header=not os.path.exists(RESULTS_CSV),
                                         index=False)

        if trial.number % 10 == 0 or trial.number < 5:
            reac_err = abs(alpha_reac - TRUE_PHYS['alpha_reac']) / TRUE_PHYS['alpha_reac'] * 100
            h_err = abs(alpha_h_gs - TRUE_PHYS['alpha_h_gs']) / TRUE_PHYS['alpha_h_gs'] * 100
            Ea_err = abs(E_a - TRUE_PHYS['E_a']) / abs(TRUE_PHYS['E_a']) * 100
            print(f"  Trial {trial.number:2d} | Loss={loss:7.2f} | "
                  f"α_reac={alpha_reac:.5e}({reac_err:4.1f}%) "
                  f"α_h={alpha_h_gs:.0f}({h_err:4.1f}%) "
                  f"Ea={E_a:.0f}({Ea_err:4.1f}%)")
        return loss

    sampler = optuna.samplers.TPESampler(seed=int(42 + noise_level*100), multivariate=True)
    study = optuna.create_study(direction='minimize', sampler=sampler)
    study.optimize(objective, n_trials=N_TRIALS)

    best = study.best_params
    best_loss = study.best_value

    # 汇总该噪声水平的结果
    summary_rows.append({
        'noise_level': noise_level,
        'true_param_loss': true_loss,
        'best_loss': best_loss,
        'best_alpha_reac': best['alpha_reac'],
        'best_alpha_h_gs': best['alpha_h_gs'],
        'best_E_a': best['E_a'],
        'err_alpha_reac_pct': abs(best['alpha_reac']-TRUE_PHYS['alpha_reac'])/TRUE_PHYS['alpha_reac']*100,
        'err_alpha_h_gs_pct': abs(best['alpha_h_gs']-TRUE_PHYS['alpha_h_gs'])/TRUE_PHYS['alpha_h_gs']*100,
        'err_E_a_pct': abs(best['E_a']-TRUE_PHYS['E_a'])/abs(TRUE_PHYS['E_a'])*100
    })

    print(f"\n噪声 {noise_level:.2f} 最佳结果：Loss={best_loss:.2f}, "
          f"α_reac={best['alpha_reac']:.5e}, α_h={best['alpha_h_gs']:.1f}, Ea={best['E_a']:.1f}")

# ===================================================================
# 8. 保存汇总
# ===================================================================
summary_df = pd.DataFrame(summary_rows)
summary_df.to_csv(SUMMARY_CSV, index=False)
print(f"\n所有数据已保存：\n  详细日志 -> {RESULTS_CSV}\n  汇总表   -> {SUMMARY_CSV}")