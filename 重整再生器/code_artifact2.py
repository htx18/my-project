import os
import numpy as np
import pandas as pd
import torch
import torch.nn as nn
import joblib
import matplotlib.pyplot as plt
import matplotlib as mpl

# ==========================================
# 0. 环境初始化配置
# ==========================================
os.chdir(os.path.dirname(os.path.abspath(__file__)))
mpl.rcParams['font.sans-serif'] = ['SimHei', 'Microsoft YaHei']
mpl.rcParams['axes.unicode_minus'] = False 

# ==========================================
# 1. 还原模型结构与加载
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

print(">>> [1/5] 加载预训练代理模型与标定好的物理参数...")
try:
    scaler_X = joblib.load('scaler_X.pkl')
    scaler_Y_temp = joblib.load('scaler_Y_temp.pkl')
    model = DualHeadMLP(10, 44, 5)
    model.load_state_dict(torch.load('padsim_dual_head_model.pth', map_location='cpu'))
    model.eval()
except Exception as e:
    print(f"⚠️ 模型或Scaler加载失败，请确保当前目录下有训练好的 pkl 和 pth 文件。错误: {e}")
    exit()

# 假定物理特征 (已标定)
CALIBRATED_PHYS = {'alpha_reac': 1.05e-2, 'alpha_h_gs': 3850.0, 'E_a': -125000.0}
# 假定当前恶劣工况：高碳负荷
FIXED_W_COKE = 0.055 
FIXED_M_CAT = 700.0

# ==========================================
# 2. 张量化批量生成随机操作空间 (Monte Carlo 10万次)
# ==========================================
NUM_SAMPLES = 100000
print(f">>> [2/5] 正在生成 {NUM_SAMPLES} 组操作参数，进行全空间扫描...")

np.random.seed(42)
# 彻底放宽工艺区间，探索极限边缘 (极高氧、极高温)
Q_gas_rand = np.random.uniform(5000, 13000, NUM_SAMPLES)
T_gas_rand = np.random.uniform(400, 550, NUM_SAMPLES)
y_O2_rand  = np.random.uniform(0.002, 0.012, NUM_SAMPLES)

X_batch = np.zeros((NUM_SAMPLES, 10))
X_batch[:, 0] = CALIBRATED_PHYS['alpha_reac']
X_batch[:, 1] = CALIBRATED_PHYS['alpha_h_gs']
X_batch[:, 2] = CALIBRATED_PHYS['E_a']
X_batch[:, 3] = Q_gas_rand
X_batch[:, 4] = T_gas_rand
X_batch[:, 5] = 450.0 
X_batch[:, 6] = T_gas_rand - 5.0
X_batch[:, 7] = y_O2_rand
X_batch[:, 8] = FIXED_W_COKE
X_batch[:, 9] = FIXED_M_CAT

# ==========================================
# 3. 极速代理模型推理
# ==========================================
print(">>> [3/5] 开启 PyTorch 极速张量推理...")
X_scaled = scaler_X.transform(X_batch)
with torch.no_grad():
    pred_temp_scaled, pred_frac = model(torch.FloatTensor(X_scaled))

pred_temps_all = scaler_Y_temp.inverse_transform(pred_temp_scaled.numpy())
pred_fracs = pred_frac.numpy()

# 提取关键指标：探针最高温、总脱碳率
probe_temps = pred_temps_all[:, 4:44]
max_hotspots = np.max(probe_temps, axis=1)
decoke_tots = pred_fracs[:, 1] * 100  # 转为百分比 %

# ==========================================
# 4. 极速提取真正的物理边界 (Pareto Front)
# ==========================================
print(">>> [4/5] 正在计算权衡空间与 Pareto 物理极限边界...")
# 目标：最小化热点温度 (X)，最大化脱碳率 (Y)
# 采用字典排序极速查找法，避免 O(N^2) 的双层循环卡死
sort_idx = np.lexsort((-decoke_tots, max_hotspots))
sorted_hotspots = max_hotspots[sort_idx]
sorted_decokes = decoke_tots[sort_idx]

pareto_x = []
pareto_y = []
pareto_indices = []

current_max_decoke = -np.inf
for i in range(len(sorted_hotspots)):
    # 只要脱碳率比当前记录的最大值还要高，它就必定在 Pareto 前沿上
    if sorted_decokes[i] > current_max_decoke:
        pareto_x.append(sorted_hotspots[i])
        pareto_y.append(sorted_decokes[i])
        pareto_indices.append(sort_idx[i])
        current_max_decoke = sorted_decokes[i]

pareto_x = np.array(pareto_x)
pareto_y = np.array(pareto_y)

# 标记所有数据的 Pareto 状态
is_pareto = np.zeros(NUM_SAMPLES, dtype=bool)
is_pareto[pareto_indices] = True

# ==========================================
# 5. 落盘并可视化全景空间
# ==========================================
csv_filename = 'tradeoff_landscape_results.csv'
print(f">>> [5/5] 正在保存 10 万组数据至 {csv_filename} 并绘图...")

df_results = pd.DataFrame({
    'Q_gas_m3h': Q_gas_rand,
    'T_gas_in_C': T_gas_rand,
    'y_O2_in': y_O2_rand,
    'Max_Hotspot_C': max_hotspots,
    'Decoke_Rate_Pct': decoke_tots,
    'Is_Pareto_Optimal': is_pareto
})
df_results.to_csv(csv_filename, index=False)

plt.figure(figsize=(11, 7))

# 绘制 10 万组海量散点，使用主风量进行着色
scatter = plt.scatter(max_hotspots, decoke_tots, c=Q_gas_rand, cmap='viridis', 
                      alpha=0.1, s=5, edgecolors='none', label='所有可能的工况状态')

# 绘制最外侧的物理边界 (Pareto 前沿)
plt.plot(pareto_x, pareto_y, color='red', lw=3, label='Pareto 前沿 (系统物理极限)')

# 图表美化与标题规范
cbar = plt.colorbar(scatter)
cbar.set_label('主循环风量 Q_gas (m^3/h)', fontsize=12)

plt.title(f'高碳负荷下全空间扫描：设备热点 vs 脱碳质量博弈全景图\n(入口含碳 {FIXED_W_COKE*100:.1f}%)', fontsize=16, fontweight='bold', pad=15)
plt.xlabel('极限热点温度 (℃)', fontsize=13)
plt.ylabel('总脱碳率 (%)', fontsize=13)

# 调整坐标轴范围，使趋势更清晰
plt.xlim(max_hotspots.min() - 5, max_hotspots.max() + 5)
plt.ylim(decoke_tots.min() - 1, min(100.2, decoke_tots.max() + 1))

plt.grid(True, linestyle='--', alpha=0.6)
leg = plt.legend(loc='lower right', fontsize=12, framealpha=0.9)
# 强制让图例中的散点不透明，方便查看
for handle in leg.legend_handles:
    handle.set_alpha(1.0)

plt.tight_layout()
plt.savefig('Tradeoff_Landscape_Analysis.png', dpi=300)
print("\n✅ 全空间探查完毕！您可以通过观察图片直观感受当前负荷下的系统极限。")