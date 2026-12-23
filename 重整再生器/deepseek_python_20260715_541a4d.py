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
SELECTED_PROBE_INDICES = [2, 7, 17, 22, 27, 37]   # 现场实际可用的6个探针索引
NOISE_LEVELS = [0.0, 0.01, 0.02, 0.05, 0.1, 0.15, 0.2, 0.25, 0.35, 0.5]            # 噪声水平（相对于变量范围的比例）
N_TRIALS = 50                                      # 每个噪声水平下的TPE试验次数
RESULTS_CSV = 'calibration_noise_study.csv'        # 详细结果文件
SUMMARY_CSV = 'calibration_noise_summary.csv'      # 每个噪声水平的最佳参数汇总

# 容差与损失权重（严格按照会议决策）
T_TOL = 0.5           # 温度容差 0.5 K
DECOKE_TOL = 0.005    # 脱碳率容差 0.5%
YO2_TOL = 0.001       # 氧浓度容差 0.1%
W_TEMP = 1.0
W_DECOKE = 100.0
W_YO2 = 100.0

# ===================================================================
# 1. 代理模型加载（只加载一次）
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
    """返回精简观测向量（4宏观温+6探针+2脱碳+3氧浓度）"""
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
# 2. 生成真值工况（无噪声基础数据）
# ===================================================================
TRUE_PHYS = {'alpha_reac': 9.0e-3, 'alpha_h_gs': 4000.0, 'E_a': -130000.0}

DESIGN_CASES = [   # 7组操作条件（设计值）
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

# 计算各操作变量的范围（用于确定噪声幅度）
X_ranges = {
    'Q_gas_in': 11300 - 6800,
    'T_gas_in': 491 - 451,
    'T_sol_in': 470.7 - 430.7,
    'T_bed2_in': 488.3 - 448.3,
    'y_O2_in': 0.0080 - 0.0042,
    'w_coke_in': 0.0685 - 0.0460,
    'M_cat': 820 - 570
}

# 预先用COMSOL生成无噪声的“真值”观测向量
def generate_clean_targets():
    """运行COMSOL获取无噪声观测，只需运行一次"""
    P_ABS, R_CONST, RHO_B, M_C = 300000.0, 8.314, 560.0, 0.012
    client = mph.start()
    model_comsol = client.load('Regenerator14.mph')
    model_comsol.parameter('alpha_reaction', f"{TRUE_PHYS['alpha_reac']}[m^3/(mol*s)]")
    model_comsol.parameter('alpha_h_gs', f"{TRUE_PHYS['alpha_h_gs']}[W/m^3/K]")
    model_comsol.parameter('E_a', f"{TRUE_PHYS['E_a']}[J/mol]")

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

    targets = []
    for case in DESIGN_CASES:
        model_comsol.parameter('Q_gas_std', f"{case['Q_gas_in']}[m^3/h]")
        model_comsol.parameter('T_gas_in1', f"{case['T_gas_in']}[degC]")
        model_comsol.parameter('T_solid_in', f"{case['T_sol_in']}[degC]")
        model_comsol.parameter('T_bed2_Top_exp', f"{case['T_bed2_in']}[degC]")
        model_comsol.parameter('y_O2_in1', f"{case['y_O2_in']}")
        model_comsol.parameter('w_coke_in', f"{case['w_coke_in']}")
        model_comsol.parameter('M_cat', f"{case['M_cat']}[kg/h]")
        model_comsol.java.sol('sol1').clearSolution()
        model_comsol.solve()

        Tgas_out = extract_val(model_comsol, 'av3')
        Tsol_out = extract_val(model_comsol, 'av4')
        Tgas_s1 = extract_val(model_comsol, 'av6')
        Tsol_s1 = extract_val(model_comsol, 'av7')
        pev = extract_pev(model_comsol, 'pev1')
        all_probes = pev[:40] if len(pev)>=40 else [np.nan]*40
        sel_probes = [all_probes[idx] for idx in SELECTED_PROBE_INDICES]

        c_coke_out = extract_val(model_comsol, 'av2')
        c_coke_s1 = extract_val(model_comsol, 'av9')
        c_in = RHO_B * case['w_coke_in'] / M_C
        Decoke_s1 = (c_in - c_coke_s1)/c_in if not np.isnan(c_coke_s1) else np.nan
        Decoke_tot = (c_in - c_coke_out)/c_in if not np.isnan(c_coke_out) else np.nan

        c_o2_out = extract_val(model_comsol, 'av1')
        c_o2_s1 = extract_val(model_comsol, 'av10')
        c_o2_s2_in = extract_val(model_comsol, 'av11')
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

print("生成COMSOL无噪声真值...")
CLEAN_TARGETS = generate_clean_targets()

# ===================================================================
# 3. 噪声添加函数
# ===================================================================
def add_noise_to_observation(clean_target, noise_level):
    """对单个观测向量添加高斯噪声，噪声标准差 = noise_level * |clean_target|"""
    noisy = clean_target.copy()
    mask = ~np.isnan(clean_target)
    # 避免零值导致零噪声，对零值使用小绝对值
    sigma = noise_level * np.abs(clean_target)
    sigma[~mask] = 0.0
    sigma[sigma < 1e-9] = noise_level * 1e-6  # 防止零噪声
    noisy[mask] += np.random.normal(0, sigma[mask])
    return noisy

def add_noise_to_design(case, noise_level):
    """对操作条件添加噪声，噪声标准差 = noise_level * 变量范围"""
    noisy_case = case.copy()
    for key in case:
        sigma = noise_level * X_ranges[key]
        noisy_case[key] += np.random.normal(0, sigma)
    return noisy_case

def generate_noisy_dataset(noise_level):
    """返回带噪声的设计工况列表和观测目标列表"""
    noisy_designs = [add_noise_to_design(case, noise_level) for case in DESIGN_CASES]
    noisy_targets = [add_noise_to_observation(clean, noise_level) for clean in CLEAN_TARGETS]
    return noisy_designs, noisy_targets

# ===================================================================
# 4. 损失函数（使用带噪声的数据）
# ===================================================================
def compute_loss_with_noisy_data(phys, noisy_designs, noisy_targets):
    total_loss = 0.0
    for case, target in zip(noisy_designs, noisy_targets):
        pred = predict_reduced(phys, case)
        # 温度（前10维）
        temp_err = np.abs(pred[:10] - target[:10]) / T_TOL
        loss_temp = np.nanmean(temp_err)
        # 脱碳率（10:12）
        decoke_err = np.abs(pred[10:12] - target[10:12]) / DECOKE_TOL
        loss_decoke = np.nanmean(decoke_err)
        # 氧浓度（12:15）
        o2_err = np.abs(pred[12:15] - target[12:15]) / YO2_TOL
        loss_o2 = np.nanmean(o2_err)
        total_loss += W_TEMP * loss_temp + W_DECOKE * loss_decoke + W_YO2 * loss_o2
    return total_loss

# ===================================================================
# 5. 对不同噪声水平进行标定，记录详细结果
# ===================================================================
BOUNDS = {
    'alpha_reac': (df['X_alpha_reac'].min(), df['X_alpha_reac'].max()),
    'alpha_h_gs': (df['X_alpha_h_gs'].min(), df['X_alpha_h_gs'].max()),
    'E_a': (df['X_E_a'].min(), df['X_E_a'].max()),
}

if os.path.exists(RESULTS_CSV):
    os.remove(RESULTS_CSV)

summary_list = []

for noise_level in NOISE_LEVELS:
    print(f"\n{'='*60}")
    print(f"噪声水平 = {noise_level:.2f} （相对范围）")
    print(f"{'='*60}")
    
    # 生成带噪声的数据（注意：每次调用都会重新随机，所以每组噪声下的数据不一样）
    noisy_designs, noisy_targets = generate_noisy_dataset(noise_level)
    
    # 定义该噪声水平下的目标函数
    def objective(trial):
        alpha_reac = trial.suggest_float('alpha_reac', *BOUNDS['alpha_reac'])
        alpha_h_gs  = trial.suggest_float('alpha_h_gs', *BOUNDS['alpha_h_gs'])
        E_a         = trial.suggest_float('E_a', *BOUNDS['E_a'])
        phys = {'alpha_reac': alpha_reac, 'alpha_h_gs': alpha_h_gs, 'E_a': E_a}
        loss = compute_loss_with_noisy_data(phys, noisy_designs, noisy_targets)
        
        # 记录到详细CSV
        log_entry = {
            'noise_level': noise_level,
            'trial': trial.number,
            'alpha_reac': alpha_reac,
            'alpha_h_gs': alpha_h_gs,
            'E_a': E_a,
            'loss': loss,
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
    
    # TPE 优化
    sampler = optuna.samplers.TPESampler(seed=int(42 + noise_level*100), multivariate=True)
    study = optuna.create_study(direction='minimize', sampler=sampler)
    study.optimize(objective, n_trials=N_TRIALS)
    
    best = study.best_params
    best_loss = study.best_value
    summary_list.append({
        'noise_level': noise_level,
        'best_alpha_reac': best['alpha_reac'],
        'best_alpha_h_gs': best['alpha_h_gs'],
        'best_E_a': best['E_a'],
        'best_loss': best_loss,
        'err_alpha_reac_pct': abs(best['alpha_reac']-TRUE_PHYS['alpha_reac'])/TRUE_PHYS['alpha_reac']*100,
        'err_alpha_h_gs_pct': abs(best['alpha_h_gs']-TRUE_PHYS['alpha_h_gs'])/TRUE_PHYS['alpha_h_gs']*100,
        'err_E_a_pct': abs(best['E_a']-TRUE_PHYS['E_a'])/abs(TRUE_PHYS['E_a'])*100
    })
    print(f"\n噪声 {noise_level:.2f} 最佳参数："
          f"α_reac={best['alpha_reac']:.5e}, α_h={best['alpha_h_gs']:.1f}, Ea={best['E_a']:.1f}, "
          f"Loss={best_loss:.2f}")

# ===================================================================
# 6. 保存汇总结果
# ===================================================================
summary_df = pd.DataFrame(summary_list)
summary_df.to_csv(SUMMARY_CSV, index=False)
print(f"\n所有结果已保存：\n  详细试验记录 -> {RESULTS_CSV}\n  各噪声水平汇总 -> {SUMMARY_CSV}")