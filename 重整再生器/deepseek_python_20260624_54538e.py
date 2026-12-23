import os
import pandas as pd
import numpy as np
import torch
import torch.nn as nn
import matplotlib.pyplot as plt
import matplotlib as mpl
import mph
import time
from datetime import datetime
from sklearn.preprocessing import StandardScaler

# =================================================================
# 0. 环境与配置
# =================================================================
os.chdir(os.path.dirname(os.path.abspath(__file__)))

mpl.rcParams['font.sans-serif'] = ['SimHei', 'Microsoft YaHei']
mpl.rcParams['axes.unicode_minus'] = False

# 物理常数
P_ABS = 300000.0
R_CONST = 8.314
RHO_B = 560.0
M_C = 0.012

# 文件路径
DATA_FILE = 'padsim_full_predictions_with_errors.csv'
WEIGHTS_FILE = 'padsim_dual_head_model.pth'
COMSOL_MODEL = 'Regenerator14.mph'
LOG_CSV = 'sensitivity_real_time_log.csv'

# ==========================================
# 1. 神经网络模型定义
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

# ==========================================
# 2. 加载数据，构建 Scaler 与基线
# ==========================================
print(">>> 加载数据并构建 Scaler...")
df = pd.read_csv(DATA_FILE, low_memory=False)
df = df[df['Status'] == 'Success'].copy()

x_cols = [
    'X_alpha_reac', 'X_alpha_h_gs', 'X_E_a', 'X_Q_gas_in', 'X_T_gas_in',
    'X_T_sol_in', 'X_T_bed2_in', 'X_y_O2_in', 'X_w_coke_in', 'X_M_cat'
]
x_labels = [
    '本征反应系数', '气固传热系数', '活化能', '进气风量', '进气气温',
    '入炉固温', '二段入炉气温', '入口氧浓度', '入口含碳量', '催化剂流量'
]

bounds = {col: (df[col].min(), df[col].max()) for col in x_cols}
baseline_x = df[x_cols].median().values

# 动态确定输出维度
probe_cols = [c for c in df.columns if c.startswith('Y_Probe_')]
temp_dim = 4 + len(probe_cols)
frac_dim = 5
print(f"   温度探头数: {len(probe_cols)}, 模型输出维度: {temp_dim}")

scaler_X = StandardScaler().fit(df[x_cols].values)

# 加载代理模型
model = DualHeadMLP(10, temp_dim, frac_dim)
model.load_state_dict(torch.load(WEIGHTS_FILE, map_location='cpu'))
model.eval()

# 基线 MLP 预测
with torch.no_grad():
    X_base = torch.FloatTensor(scaler_X.transform(baseline_x.reshape(1, -1)))
    _, base_frac = model(X_base)
base_mlp_decoke = base_frac.numpy()[0, 1] * 100

# ==========================================
# 3. 启动 COMSOL 与辅助函数
# ==========================================
print(">>> 启动 COMSOL...")
client = mph.start()
comsol_model = client.load(COMSOL_MODEL)

def extract_val(m, tag):
    try:
        v = m.java.result().numerical(tag).computeResult()[0][0]
        return float(v[0]) if hasattr(v, '__len__') else float(v)
    except:
        return np.nan

def phys_params_from_vector(x_vec):
    return {
        'alpha_reac': x_vec[0], 'alpha_h_gs': x_vec[1], 'E_a': x_vec[2],
        'Q_gas_meas': x_vec[3], 'T_gas_in': x_vec[4], 'T_sol_in': x_vec[5],
        'T_bed2_in': x_vec[6], 'y_O2_meas': x_vec[7], 'w_coke_meas': x_vec[8],
        'M_cat': x_vec[9]
    }

def run_comsol(phys):
    """运行一次 COMSOL，返回 (总脱碳率小数, 耗时秒)"""
    t0 = time.perf_counter()
    try:
        comsol_model.parameter('alpha_reaction', f"{phys['alpha_reac']}[m^3/(mol*s)]")
        comsol_model.parameter('alpha_h_gs', f"{phys['alpha_h_gs']}[W/m^3/K]")
        comsol_model.parameter('E_a', f"{phys['E_a']}[J/mol]")
        comsol_model.parameter('Q_gas_std', f"{phys['Q_gas_meas']}[m^3/h]")
        comsol_model.parameter('T_gas_in1', f"{phys['T_gas_in']}[degC]")
        comsol_model.parameter('T_solid_in', f"{phys['T_sol_in']}[degC]")
        comsol_model.parameter('T_bed2_Top_exp', f"{phys['T_bed2_in']}[degC]")
        comsol_model.parameter('y_O2_in1', f"{phys['y_O2_meas']}")
        comsol_model.parameter('w_coke_in', f"{phys['w_coke_meas']}")
        comsol_model.parameter('M_cat', f"{phys['M_cat']}[kg/h]")

        comsol_model.java.sol('sol1').clearSolution()
        comsol_model.solve()

        c_coke_out = extract_val(comsol_model, 'av2')
        if np.isnan(c_coke_out):
            return np.nan, time.perf_counter() - t0
        c_coke_in = RHO_B * phys['w_coke_meas'] / M_C
        if c_coke_in == 0:
            return np.nan, time.perf_counter() - t0
        return (c_coke_in - c_coke_out) / c_coke_in, time.perf_counter() - t0
    except Exception as e:
        return np.nan, time.perf_counter() - t0

# 基线 COMSOL 求解（不记入日志）
print(">>> 求解基线 COMSOL 工况...")
base_phys = phys_params_from_vector(baseline_x)
base_co_decoke, _ = run_comsol(base_phys)
if np.isnan(base_co_decoke):
    print("   ⚠ 基线 COMSOL 求解失败！")
else:
    print(f"   基线 COMSOL 脱碳率 = {base_co_decoke*100:.2f}%")

# ==========================================
# 4. 灵敏度扫描（每个变量5个点，实时打印+记录）
# ==========================================
print(">>> 开始灵敏度扫描（每个变量 5 个外推点）...\n")
NUM_PTS = 5
fig, axes = plt.subplots(2, 5, figsize=(24, 10))
axes = axes.flatten()

for i, col in enumerate(x_cols):
    ax = axes[i]
    lo, hi = bounds[col]
    span = hi - lo
    margin = 0.3 * span
    sweep_vals = np.linspace(lo - margin, hi + margin, NUM_PTS)

    # 构建输入矩阵
    X_mat = np.tile(baseline_x, (NUM_PTS, 1))
    X_mat[:, i] = sweep_vals

    # MLP 预测
    with torch.no_grad():
        X_t = torch.FloatTensor(scaler_X.transform(X_mat))
        _, frac_pred = model(X_t)
    mlp_decoke = frac_pred.numpy()[:, 1] * 100

    # COMSOL 逐个求解
    co_decoke = []
    for j in range(NUM_PTS):
        phys = phys_params_from_vector(X_mat[j])
        dec, elapsed = run_comsol(phys)
        co_val = dec * 100 if not np.isnan(dec) else np.nan
        co_decoke.append(co_val)

        # 实时日志
        success = not np.isnan(co_val)
        log_row = {
            'timestamp': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
            'variable': col,
            'variable_label': x_labels[i],
            'sweep_value': sweep_vals[j],
            **{x_cols[k]: X_mat[j, k] for k in range(10)},
            'MLP_Decoke_pct': mlp_decoke[j],
            'COMSOL_Decoke_pct': co_val,
            'COMSOL_time_s': elapsed,
            'COMSOL_success': success
        }
        pd.DataFrame([log_row]).to_csv(
            LOG_CSV, mode='a', header=not os.path.exists(LOG_CSV), index=False
        )

        # 进度打印
        status = '✓' if success else '✗'
        print(f"  [{x_labels[i]}] 点 {j+1}/{NUM_PTS} "
              f"值={sweep_vals[j]:.4g} | COMSOL {'成功' if success else '失败'} "
              f"耗时 {elapsed:.1f}s 脱碳率={co_val:.2f}% {status}")

    co_decoke = np.array(co_decoke)

    # 绘图
    ax.plot(sweep_vals, mlp_decoke, 'b-o', lw=2, ms=6, label='MLP 代理模型')
    ax.plot(sweep_vals, co_decoke, '--s', color='#ff7f0e', lw=2, ms=6,
            label='COMSOL 物理模型')
    # 基线点
    ax.scatter(baseline_x[i], base_mlp_decoke, c='black', s=80, zorder=5,
               label='MLP 基线', edgecolors='white', linewidth=0.8)
    if not np.isnan(base_co_decoke):
        ax.scatter(baseline_x[i], base_co_decoke * 100, c='red', marker='*', s=120,
                   zorder=5, label='COMSOL 基线', edgecolors='white', linewidth=0.5)
    # 边界与区域
    ax.axvline(lo, color='k', ls='--', alpha=0.8, lw=1.5)
    ax.axvline(hi, color='k', ls='--', alpha=0.8, lw=1.5)
    ax.axvspan(lo - margin, lo, color='salmon', alpha=0.15)
    ax.axvspan(hi, hi + margin, color='salmon', alpha=0.15)
    ax.axvspan(lo, hi, color='lightgreen', alpha=0.15)

    ax.set_title(x_labels[i], fontsize=14, fontweight='bold')
    if i % 5 == 0:
        ax.set_ylabel('总出口脱碳率 (%)', fontsize=12)
    ax.grid(True, linestyle=':', alpha=0.7)
    if i == 0:
        ax.legend(loc='best', fontsize=9)

plt.suptitle('COMSOL 与 MLP 代理模型灵敏度对比 (每变量5个外推点)',
             fontsize=20, fontweight='bold', y=0.98)
plt.tight_layout(rect=[0, 0, 1, 0.96])
plt.savefig('sensitivity_5pts_comparison.png', dpi=300, bbox_inches='tight')

print(f"\n✅ 全部完成！图表已保存，实时日志在 '{LOG_CSV}'")
client.disconnect()
input("\n按回车键退出...")