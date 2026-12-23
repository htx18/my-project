import os
import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import matplotlib as mpl
import matplotlib.cm as cm
from matplotlib.colors import Normalize

# =================================================================
# 0. 环境初始化配置
# =================================================================
os.chdir(os.path.dirname(os.path.abspath(__file__)))
mpl.rcParams['font.sans-serif'] = ['SimHei', 'Microsoft YaHei']
mpl.rcParams['axes.unicode_minus'] = False 

# ==========================================
# 1. 读取数据与提取目标特征
# ==========================================
DATA_FILE = 'benchmark_extrapolation_dist2 - 副本.csv'
print(f"正在读取外推测试数据: {DATA_FILE} ...")
df = pd.read_csv(DATA_FILE, low_memory=False)

# 仅保留成功求解的数据
df = df[df['Status'] == 'Success'].copy()

# 10 维特征列
x_cols = [
    'alpha_reac', 'alpha_h_gs', 'E_a', 'Q_gas_meas', 'T_gas_in', 
    'T_sol_in', 'T_bed2_in', 'y_O2_meas', 'w_coke_meas', 'M_cat'
]

x_labels = [
    '反应常数', '换热系数', '活化能Ea', '进气风量', '进气气温', 
    '入炉固温', '二段气温', '入口氧浓', '入口含碳', '催化剂流量'
]

# ==========================================
# 2. 数据归一化 (用于绘图坐标对齐)
# ==========================================
# 提取绝对物理极值
min_vals = df[x_cols].min()
max_vals = df[x_cols].max()

# Min-Max 映射至 [0, 1] 区间
df_norm = (df[x_cols] - min_vals) / (max_vals - min_vals)

# 为了让图更有信息量，我们根据脱碳率 (CO_Decoke_tot) 来进行颜色渐变映射
# 这样能看出哪些走势的线条会导致高脱碳率
c_target = df['CO_Decoke_tot'] * 100
norm_color = Normalize(vmin=c_target.min(), vmax=c_target.max())
cmap = cm.get_cmap('viridis')

# ==========================================
# 3. 手工绘制多轴平行坐标系
# ==========================================
print("正在绘制带独立绝对刻度的多维平行坐标图...")
fig, ax = plt.subplots(figsize=(18, 8))

x_positions = np.arange(len(x_cols))

# (1) 绘制所有工况的折线
for idx, row in df_norm.iterrows():
    # 提取当前工况的脱碳率以赋予颜色
    color = cmap(norm_color(c_target.loc[idx]))
    ax.plot(x_positions, row.values, color=color, alpha=0.5, linewidth=1.5)

# (2) 手工绘制每条垂直坐标轴及其绝对数值刻度
NUM_TICKS = 6 # 每根轴上标 6 个刻度

for i, col in enumerate(x_cols):
    # 画垂直的主轴承线
    ax.axvline(x=i, color='black', linewidth=1.5, zorder=10)
    
    col_min = min_vals[col]
    col_max = max_vals[col]
    
    # 计算刻度的绝对物理数值
    tick_locs_norm = np.linspace(0, 1, NUM_TICKS)
    tick_locs_abs = np.linspace(col_min, col_max, NUM_TICKS)
    
    for loc_norm, loc_abs in zip(tick_locs_norm, tick_locs_abs):
        # 针对不同量级的参数，智能格式化刻度数字
        if abs(loc_abs) > 1000:
            fmt_val = f"{loc_abs:.0f}"  # 活化能、风量等不用小数
        elif abs(loc_abs) < 0.1 and loc_abs != 0:
            fmt_val = f"{loc_abs:.4f}"  # 反应常数、氧浓保留4位
        else:
            fmt_val = f"{loc_abs:.1f}"  # 其他保留1位
            
        # 画突出的小短线 (Tick mark)
        ax.plot([i - 0.05, i], [loc_norm, loc_norm], color='black', lw=1.5, zorder=10)
        
        # 加上文本刻度
        ax.text(i - 0.08, loc_norm, fmt_val, ha='right', va='center', 
                fontsize=10, fontweight='bold', color='#333333', 
                bbox=dict(facecolor='white', edgecolor='none', alpha=0.7, pad=0.5))

# (3) 添加颜色条 (Colorbar) 以指示脱碳率
sm = plt.cm.ScalarMappable(cmap=cmap, norm=norm_color)
sm.set_array([])
cbar = fig.colorbar(sm, ax=ax, pad=0.02, aspect=50)
cbar.set_label('机理模型真实总脱碳率 (%)', fontsize=13, fontweight='bold')

# (4) 图表美化与细节调整
ax.set_xticks(x_positions)
ax.set_xticklabels(x_labels, fontsize=14, fontweight='bold')

# 隐藏全局的 Y 轴和四周的边框线 (因为我们已经自己画了独立的轴)
ax.set_yticks([])
ax.spines['top'].set_visible(False)
ax.spines['bottom'].set_visible(False)
ax.spines['left'].set_visible(False)
ax.spines['right'].set_visible(False)

# 稍微放大 X 轴范围，给最左边和最右边的刻度留出显示空间
ax.set_xlim(-0.8, len(x_cols) - 0.5)
# Y 轴留白
ax.set_ylim(-0.05, 1.05)

plt.title('外推样本的 10 维绝对物理工况全景追踪图', fontsize=22, fontweight='bold', y=1.05)
plt.tight_layout()

output_img = 'absolute_parallel_coordinates.png'
plt.savefig(output_img, dpi=300, bbox_inches='tight', transparent=False)
print(f"\n✅ 绘图完成！带有绝对物理刻度的平行坐标图已保存为 '{output_img}'")

# 保持窗口防止闪退
input("\n按下回车键退出程序...")