import os
import pandas as pd
import numpy as np
import torch
import torch.nn as nn
import joblib
import matplotlib.pyplot as plt
import matplotlib as mpl
import mph
import time

# =================================================================
# 0. 环境初始化配置
# =================================================================
os.chdir(os.path.dirname(os.path.abspath(__file__)))

# 设置全局中文字体防乱码
mpl.rcParams['font.sans-serif'] = ['SimHei', 'Microsoft YaHei']
mpl.rcParams['axes.unicode_minus'] = False

# COMSOL 物理常数（与竞技场代码保持一致）
P_ABS = 300000.0
R_CONST = 8.314
RHO_B = 560.0
M_C = 0.012

# 文件路径
DATA_FILE = 'padsim_full_predictions_with_errors.csv'  # 改用该文件
WEIGHTS_FILE = 'padsim_dual_head_model.pth'
COMSOL_MODEL = 'Regenerator14.mph'

# ==========================================
# 1. 重新定义一致的神经网络架构
# ==========================================
class DualHeadMLP(nn.Module):
    def __init__(self, input_dim, temp_dim, frac_dim):
        super(DualHeadMLP, self).__init__()
        self.shared_layers = nn.Sequential(
            nn.Linear(input_dim, 256), nn.Mish(),
            nn.Linear(256, 256), nn.Mish(),
            nn.Linear(256, 128), nn.Mish()
        )
        self.head_temp = nn.Linear(128, temp_dim)
        self.head_frac = nn.Sequential(
            nn.Linear(128, frac_dim), nn.Sigmoid()
        )

    def forward(self, x):
        shared_features = self.shared_layers(x)
        out_temp = self.head_temp(shared_features)
        out_frac = self.head_frac(shared_features)
        return out_temp, out_frac

# ==========================================
# 2. 读取数据以获取边界、基准工况与重构 Scaler
# ==========================================
print(">>> 正在加载数据与模型权重...")
df = pd.read_csv(DATA_FILE, low_memory=False)
df = df[df['Status'] == 'Success'].copy()

x_cols = [
    'X_alpha_reac', 'X_alpha_h_gs', 'X_E_a', 'X_Q_gas_in', 'X_T_gas_in',
    'X_T_sol_in', 'X_T_bed2_in', 'X_y_O2_in', 'X_w_coke_in', 'X_M_cat'
]
x_labels = [
    '本征反应系数', '气固传热系数', '活化能 Ea', '进气风量 Q', '进气气温',
    '入炉固温', '二段入炉气温', '入口氧浓度', '入口含碳量', '催化剂流量'
]

# 提取各变量的边界极值和基准工况（中位数）
bounds = {col: (df[col].min(), df[col].max()) for col in x_cols}
baseline_x = df[x_cols].median().values  # 使用中位数作为典型平稳工况

# 动态确定模型输出维度（保证与权重文件匹配）
probe_cols = [c for c in df.columns if c.startswith('Y_Probe_')]
temp_dim = 4 + len(probe_cols)   # Y_Tgas_out, Y_Tsol_out, Y_Tgas_stage1, Y_Tsol_stage1 + probes
frac_dim = 5                     # Decoke_Rate_Stage1, Decoke_Rate_Total, Y_yO2_out, Y_yO2_stage1, Y_yO2_stage2_in
print(f"   温度探头数量: {len(probe_cols)}, 模型温度输出维度: {temp_dim}")

# 重新拟合 Scaler（从该数据文件）
from sklearn.preprocessing import StandardScaler
scaler_X = StandardScaler().fit(df[x_cols].values)

# 加载模型
model = DualHeadMLP(input_dim=10, temp_dim=temp_dim, frac_dim=frac_dim)
model.load_state_dict(torch.load(WEIGHTS_FILE, map_location='cpu'))
model.eval()

# ==========================================
# 3. 启动 COMSOL 并定义辅助函数
# ==========================================
print(">>> 正在启动 COMSOL 物理引擎...")
client = mph.start()
comsol_model = client.load(COMSOL_MODEL)

def extract_val(m, tag):
    """提取单值结果"""
    try:
        v = m.java.result().numerical(tag).computeResult()[0][0]
        return float(v[0]) if hasattr(v, '__len__') else float(v)
    except:
        return np.nan

def extract_pev_vector(m, tag):
    """提取探针向量（备用，此处未使用）"""
    try:
        raw = m.java.result().numerical(tag).computeResult()[0][-1]
        return [float(v) for v in raw]
    except:
        return []

# 输入向量 -> COMSOL 物理参数字典
def map_to_phys(x_vec):
    """将 10 维输入向量映射为 COMSOL 参数字典"""
    return {
        'alpha_reac':   x_vec[0],
        'alpha_h_gs':   x_vec[1],
        'E_a':          x_vec[2],
        'Q_gas_meas':   x_vec[3],
        'T_gas_in':     x_vec[4],
        'T_sol_in':     x_vec[5],
        'T_bed2_in':    x_vec[6],
        'y_O2_meas':    x_vec[7],
        'w_coke_meas':  x_vec[8],
        'M_cat':        x_vec[9]
    }

def solve_comsol_and_get_decoke(phys_params):
    """
    设置参数并求解 COMSOL，返回总脱碳率（小数），求解失败返回 np.nan
    """
    try:
        comsol_model.parameter('alpha_reaction', f"{phys_params['alpha_reac']}[m^3/(mol*s)]")
        comsol_model.parameter('alpha_h_gs', f"{phys_params['alpha_h_gs']}[W/m^3/K]")
        comsol_model.parameter('E_a', f"{phys_params['E_a']}[J/mol]")
        comsol_model.parameter('Q_gas_std', f"{phys_params['Q_gas_meas']}[m^3/h]")
        comsol_model.parameter('T_gas_in1', f"{phys_params['T_gas_in']}[degC]")
        comsol_model.parameter('T_solid_in', f"{phys_params['T_sol_in']}[degC]")
        comsol_model.parameter('T_bed2_Top_exp', f"{phys_params['T_bed2_in']}[degC]")
        comsol_model.parameter('y_O2_in1', f"{phys_params['y_O2_meas']}")
        comsol_model.parameter('w_coke_in', f"{phys_params['w_coke_meas']}")
        comsol_model.parameter('M_cat', f"{phys_params['M_cat']}[kg/h]")

        comsol_model.java.sol('sol1').clearSolution()
        comsol_model.solve()

        # 提取出口碳浓度
        c_coke_out = extract_val(comsol_model, 'av2')
        if np.isnan(c_coke_out):
            return np.nan
        # 入口碳浓度
        c_coke_in = RHO_B * phys_params['w_coke_meas'] / M_C
        if c_coke_in == 0:
            return np.nan
        decoke_total = (c_coke_in - c_coke_out) / c_coke_in
        return float(decoke_total)
    except Exception as e:
        print(f"      [!] COMSOL 求解失败: {str(e)[:50]}")
        return np.nan

# 预先求解基准工况（中位数）的 COMSOL 脱碳率
print(">>> 正在求解基准工况的 COMSOL 结果...")
baseline_phys = map_to_phys(baseline_x)
baseline_co_decoke = solve_comsol_and_get_decoke(baseline_phys)
if np.isnan(baseline_co_decoke):
    print("   ⚠ 基准工况 COMSOL 求解失败，将不显示 COMSOL 基准点。")
else:
    print(f"   基准 COMSOL 总脱碳率 = {baseline_co_decoke*100:.2f}%")

# 预先计算基准工况的 MLP 脱碳率
with torch.no_grad():
    X_baseline_scaled = torch.FloatTensor(scaler_X.transform(baseline_x.reshape(1, -1)))
    _, pred_frac_baseline = model(X_baseline_scaled)
    baseline_mlp_decoke = pred_frac_baseline.numpy()[0, 1] * 100  # 百分比

# ==========================================
# 4. 扫掠推理与可视化绘图（每变量 5 个点）
# ==========================================
print(">>> 正在进行灵敏度对比分析（COMSOL vs MLP，每变量5个点）...")
fig, axes = plt.subplots(2, 5, figsize=(24, 10))
axes = axes.flatten()

NUM_TEST_POINTS = 5  # 每个变量 5 个测试点

for i, col in enumerate(x_cols):
    ax = axes[i]
    min_val, max_val = bounds[col]
    val_range = max_val - min_val

    # 外推幅度：向外拓展 30%
    extrap_margin = val_range * 0.3
    sweep_min = min_val - extrap_margin
    sweep_max = max_val + extrap_margin

    # 生成 5 个平滑测试点
    sweep_vals = np.linspace(sweep_min, sweep_max, NUM_TEST_POINTS)

    # 构建测试矩阵：其他 9 个参数固定在 baseline_x
    test_X_matrix = np.tile(baseline_x, (NUM_TEST_POINTS, 1))
    test_X_matrix[:, i] = sweep_vals

    # ----- 代理模型 MLP 预测 -----
    with torch.no_grad():
        X_tensor = torch.FloatTensor(scaler_X.transform(test_X_matrix))
        _, pred_frac = model(X_tensor)
    mlp_decoke = pred_frac.numpy()[:, 1] * 100  # 百分比

    # ----- COMSOL 预测 -----
    co_decoke = []
    for j in range(NUM_TEST_POINTS):
        phys_params = map_to_phys(test_X_matrix[j, :])
        d = solve_comsol_and_get_decoke(phys_params)
        co_decoke.append(d * 100 if not np.isnan(d) else np.nan)
    co_decoke = np.array(co_decoke)

    # ----- 绘图 -----
    # MLP 预测曲线（蓝色实线 + 圆点）
    ax.plot(sweep_vals, mlp_decoke, color='#1f77b4', lw=2, marker='o', markersize=6,
            label='MLP 代理模型')
    # COMSOL 预测曲线（橙色虚线 + 方块）
    ax.plot(sweep_vals, co_decoke, color='#ff7f0e', lw=2, linestyle='--', marker='s',
            markersize=6, label='COMSOL 物理模型')

    # 标注基准点
    baseline_val = baseline_x[i]
    # MLP 基准点（黑色圆）
    ax.scatter(baseline_val, baseline_mlp_decoke, color='black', zorder=5, s=80,
               label='MLP 基准点', edgecolors='white', linewidth=0.8)
    # COMSOL 基准点（红色星号，如果求解成功）
    if not np.isnan(baseline_co_decoke):
        ax.scatter(baseline_val, baseline_co_decoke * 100, color='red', marker='*',
                   zorder=5, s=120, label='COMSOL 基准点', edgecolors='white', linewidth=0.5)

    # 绘制物理边界虚线
    ax.axvline(min_val, color='k', linestyle='--', alpha=0.8, lw=1.5)
    ax.axvline(max_val, color='k', linestyle='--', alpha=0.8, lw=1.5)

    # 填充背景：绿色=训练域内，红色=外推域
    ax.axvspan(sweep_min, min_val, color='salmon', alpha=0.15, label='下边界外推区')
    ax.axvspan(max_val, sweep_max, color='salmon', alpha=0.15, label='上边界外推区')
    ax.axvspan(min_val, max_val, color='lightgreen', alpha=0.15, label='训练集覆盖区')

    ax.set_title(x_labels[i], fontsize=14, fontweight='bold')
    if i % 5 == 0:
        ax.set_ylabel('总出口脱碳率 (%)', fontsize=12)
    ax.grid(True, linestyle=':', alpha=0.7)

    if i == 0:
        ax.legend(loc='best', fontsize=10)

plt.suptitle('COMSOL 与 MLP 代理模型灵敏度对比 (每变量 5 点外推)',
             fontsize=20, fontweight='bold', y=0.98)
plt.tight_layout(rect=[0, 0, 1, 0.96])

output_img = 'sensitivity_comparison_5points.png'
plt.savefig(output_img, dpi=300, bbox_inches='tight')
print(f"\n✅ 分析完成！对比图已保存为 '{output_img}'")

# 断开 COMSOL 连接
client.disconnect()

input("\n按下回车键退出程序...")