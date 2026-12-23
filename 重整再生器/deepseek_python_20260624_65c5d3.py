import numpy as np
import pandas as pd
import torch
import torch.nn as nn
from sklearn.preprocessing import StandardScaler
import os

os.chdir(os.path.dirname(os.path.abspath(__file__)))

# ==========================================
# 0. 加载数据
# ==========================================
df = pd.read_csv('padsim_full_predictions_with_errors.csv', low_memory=False)
df = df[df['Status'] == 'Success'].copy()

x_cols = [
    'X_alpha_reac', 'X_alpha_h_gs', 'X_E_a', 'X_Q_gas_in', 'X_T_gas_in',
    'X_T_sol_in', 'X_T_bed2_in', 'X_y_O2_in', 'X_w_coke_in', 'X_M_cat'
]

# 温度输出列（必须与训练时一致）
y_temp_cols = ['Y_Tgas_out', 'Y_Tsol_out', 'Y_Tgas_stage1', 'Y_Tsol_stage1']
probe_cols = [c for c in df.columns if c.startswith('Y_Probe_')]
y_temp_cols = y_temp_cols + probe_cols

# 分率输出列
y_frac_cols = ['Decoke_Rate_Stage1', 'Decoke_Rate_Total', 'Y_yO2_out', 'Y_yO2_stage1', 'Y_yO2_stage2_in']

temp_dim = len(y_temp_cols)
frac_dim = len(y_frac_cols)

print(f"温度输出维度: {temp_dim}, 分率输出维度: {frac_dim}")

# ==========================================
# 1. 拟合 Scaler（X 和 Y_temp 都需要！）
# ==========================================
scaler_X = StandardScaler().fit(df[x_cols].values)
scaler_Y_temp = StandardScaler().fit(df[y_temp_cols].values)

# ==========================================
# 2. 加载模型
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

model = DualHeadMLP(10, temp_dim, frac_dim)
model.load_state_dict(torch.load('padsim_dual_head_model.pth', map_location='cpu'))
model.eval()

# ==========================================
# 3. 修正的预测函数
# ==========================================
def predict_from_phys(phys_params, design_params):
    """
    输入：phys_params (dict) + design_params (dict)
    输出：dict with keys 'Tgas_out', 'Tsol_out', 'Decoke_total', 'yO2_out'
    """
    x = np.array([[
        phys_params['alpha_reac'],
        phys_params['alpha_h_gs'],
        phys_params['E_a'],
        design_params['Q_gas_in'],
        design_params['T_gas_in'],
        design_params['T_sol_in'],
        design_params['T_bed2_in'],
        design_params['y_O2_in'],
        design_params['w_coke_in'],
        design_params['M_cat']
    ]])
    x_scaled = scaler_X.transform(x)
    with torch.no_grad():
        pred_temp_scaled, pred_frac = model(torch.FloatTensor(x_scaled))
    
    # ★★★ 关键修复：温度需要反归一化 ★★★
    pred_temp = scaler_Y_temp.inverse_transform(pred_temp_scaled.numpy())[0]
    pred_frac = pred_frac.numpy()[0]
    
    # 输出映射
    result = {
        'Tgas_out': pred_temp[0],       # Y_Tgas_out
        'Tsol_out': pred_temp[1],       # Y_Tsol_out
        'Decoke_total': pred_frac[1],   # Decoke_Rate_Total
        'yO2_out': pred_frac[2],        # Y_yO2_out
    }
    return result

# ==========================================
# 4. 重新诊断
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

COMSOL_TRUTH = [
    {'Tgas_out': 471.1, 'Tsol_out': 470.7, 'Decoke_total': 0.5620, 'yO2_out': 0.00205},
    {'Tgas_out': 492.0, 'Tsol_out': 493.3, 'Decoke_total': 0.6668, 'yO2_out': 0.00195},
    {'Tgas_out': 458.1, 'Tsol_out': 458.1, 'Decoke_total': 0.4364, 'yO2_out': 0.00348},
]

print("\n" + "="*70)
print("修正后的 MLP 预测 vs COMSOL 真值")
print("="*70)
print(f"{'工况':<8} {'观测量':<15} {'COMSOL':<12} {'MLP预测':<12} {'偏差':<12} {'偏差%':<10}")
print("-"*70)

total_rel_error = 0
n = 0
for i, case in enumerate(DESIGN_CASES):
    mlp = predict_from_phys(TRUE_PHYS, case)
    comsol = COMSOL_TRUTH[i]
    for key in ['Tgas_out', 'Tsol_out', 'Decoke_total', 'yO2_out']:
        c_val = comsol[key]
        m_val = mlp[key]
        abs_err = m_val - c_val
        if abs(c_val) > 1e-6:
            rel_err = abs_err / abs(c_val) * 100
        else:
            rel_err = float('nan')
        total_rel_error += abs(rel_err) if not np.isnan(rel_err) else 0
        n += 1
        print(f"Case{i+1}   {key:<15} {c_val:<12.4f} {m_val:<12.4f} {abs_err:<12.4f} {rel_err:<10.2f}%")

avg_rel_error = total_rel_error / n
print(f"\n平均相对偏差: {avg_rel_error:.2f}%")

# ==========================================
# 5. 参数扰动测试
# ==========================================
print("\n" + "="*70)
print("参数扰动对 MLP 预测的影响（修正后）")
print("="*70)

for perturb_key in ['alpha_reac', 'alpha_h_gs', 'E_a']:
    print(f"\n扰动 {perturb_key}:")
    print(f"{'扰动':<10} {'Tgas_out':<10} {'Tsol_out':<10} {'Decoke_total':<12} {'yO2_out':<10}")
    print("-"*55)
    
    for factor in [0.8, 0.9, 1.0, 1.1, 1.2]:
        test_phys = TRUE_PHYS.copy()
        test_phys[perturb_key] *= factor
        
        avg_mlp = {'Tgas_out': 0, 'Tsol_out': 0, 'Decoke_total': 0, 'yO2_out': 0}
        for case in DESIGN_CASES:
            mlp = predict_from_phys(test_phys, case)
            for k in avg_mlp:
                avg_mlp[k] += mlp[k] / 3
        
        print(f"{factor:.1f}x     {avg_mlp['Tgas_out']:<10.2f} {avg_mlp['Tsol_out']:<10.2f} "
              f"{avg_mlp['Decoke_total']:<12.4f} {avg_mlp['yO2_out']:<10.5f}")

print("\n" + "="*70)
print("修正完成！请查看温度输出是否恢复到合理范围（~450-490℃）")
print("="*70)