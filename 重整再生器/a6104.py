import os
import pandas as pd
import numpy as np
import torch
import torch.nn as nn
import joblib
import matplotlib.pyplot as plt
import matplotlib as mpl

# =================================================================
# 0. 环境初始化配置
# =================================================================
os.chdir(os.path.dirname(os.path.abspath(__file__)))

# 设置全局中文字体防乱码
mpl.rcParams['font.sans-serif'] = ['SimHei', 'Microsoft YaHei']
mpl.rcParams['axes.unicode_minus'] = False 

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
# 2. 读取数据以获取边界与基准工况
# ==========================================
DATA_FILE = 'padsim_dataset_10params_2D_20000.csv'
WEIGHTS_FILE = 'padsim_dual_head_model.pth'
SCALER_X_FILE = 'scaler_X.pkl'

print(">>> 正在加载数据与模型权重...")
df = pd.read_csv(DATA_FILE)
df = df[df['Status'] == 'Success'].copy()

x_cols = [
    'X_alpha_reac', 'X_alpha_h_gs', 'X_E_a', 'X_Q_gas_in', 'X_T_gas_in', 
    'X_T_sol_in', 'X_T_bed2_in', 'X_y_O2_in', 'X_w_coke_in', 'X_M_cat'
]
x_labels = [
    '本征反应系数', '气固传热系数', '活化能 Ea', '进气风量 Q', '进气气温', 
    '入炉固温', '二段入炉气温', '入口氧浓度', '入口含碳量', '催化剂流量'
]

# 提取各变量的边界极值和基准工况 (中位数)
bounds = {col: (df[col].min(), df[col].max()) for col in x_cols}
baseline_x = df[x_cols].median().values  # 使用中位数作为典型平稳工况

# 加载模型和 Scaler
scaler_X = joblib.load(SCALER_X_FILE)
model = DualHeadMLP(input_dim=10, temp_dim=44, frac_dim=5)
model.load_state_dict(torch.load(WEIGHTS_FILE, map_location='cpu'))
model.eval()

# ==========================================
# 3. 扫掠推理与可视化绘图
# ==========================================
print(">>> 正在进行灵敏度分析与外推扫掠...")
fig, axes = plt.subplots(2, 5, figsize=(24, 10))
axes = axes.flatten()

# 对 10 个变量逐一进行测试
for i, col in enumerate(x_cols):
    ax = axes[i]
    min_val, max_val = bounds[col]
    val_range = max_val - min_val
    
    # 设定外推幅度：向外拓展 30%
    # (注意：数学外推可能导致氧气等参数小于0，但这正是测试模型鲁棒性的好机会)
    extrap_margin = val_range * 0.3
    sweep_min = min_val - extrap_margin
    sweep_max = max_val + extrap_margin
    
    # 生成 100 个平滑测试点
    sweep_vals = np.linspace(sweep_min, sweep_max, 100)
    
    # 构建测试矩阵：其他 9 个参数死死固定在 baseline_x，只变动当前参数
    test_X_matrix = np.tile(baseline_x, (100, 1))
    test_X_matrix[:, i] = sweep_vals
    
    # 归一化并推理
    with torch.no_grad():
        X_tensor = torch.FloatTensor(scaler_X.transform(test_X_matrix))
        _, pred_frac = model(X_tensor)
        
    # 提取第 2 列：Decoke_Rate_Total (总脱碳率)，转为百分比
    pred_decoke = pred_frac.numpy()[:, 1] * 100
    
    # 绘图：预测曲线
    ax.plot(sweep_vals, pred_decoke, color='#1f77b4', lw=3, label='MLP 预测曲线')
    
    # 标出基准点位置
    baseline_val = baseline_x[i]
    baseline_pred = pred_decoke[np.argmin(np.abs(sweep_vals - baseline_val))]
    ax.scatter([baseline_val], [baseline_pred], color='black', zorder=5, s=60, label='基准平稳点')
    
    # 绘制物理边界虚线
    ax.axvline(min_val, color='k', linestyle='--', alpha=0.8, lw=1.5)
    ax.axvline(max_val, color='k', linestyle='--', alpha=0.8, lw=1.5)
    
    # 填充背景颜色：绿色代表训练域内，红色代表外推域
    ax.axvspan(sweep_min, min_val, color='salmon', alpha=0.15, label='下边界外推区')
    ax.axvspan(max_val, sweep_max, color='salmon', alpha=0.15, label='上边界外推区')
    ax.axvspan(min_val, max_val, color='lightgreen', alpha=0.15, label='训练集覆盖区')
    
    ax.set_title(x_labels[i], fontsize=14, fontweight='bold')
    if i % 5 == 0:
        ax.set_ylabel('总出口脱碳率 (%)', fontsize=12)
    ax.grid(True, linestyle=':', alpha=0.7)
    
    if i == 0:
        ax.legend(loc='best', fontsize=10)

plt.suptitle('单变量灵敏度与边界外推分析 (基准点：中位数工况)', fontsize=20, fontweight='bold', y=0.98)
plt.tight_layout(rect=[0, 0, 1, 0.96])

output_img = 'sensitivity_extrapolation_analysis.png'
plt.savefig(output_img, dpi=300, bbox_inches='tight')
print(f"\n✅ 分析完成！高清可视化报告已保存为 '{output_img}'")

input("\n按下回车键退出程序...")