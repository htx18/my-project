import os
import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import seaborn as sns
import matplotlib as mpl

# =================================================================
# 0. 环境初始化配置
# =================================================================
os.chdir(os.path.dirname(os.path.abspath(__file__)))

# 设置全局中文字体防乱码
mpl.rcParams['font.sans-serif'] = ['SimHei', 'Microsoft YaHei']
mpl.rcParams['axes.unicode_minus'] = False 

# ==========================================
# 1. 数据读取与预处理
# ==========================================
DATA_FILE = 'padsim_full_predictions_with_errors.csv'
print(f"正在读取预测文件: {DATA_FILE} ...")
df = pd.read_csv(DATA_FILE)

# 确保只使用成功的数据
if 'Status' in df.columns:
    df = df[df['Status'] == 'Success'].copy()

# 定义 10 个输入特征
x_cols = [
    'X_alpha_reac', 'X_alpha_h_gs', 'X_E_a', 'X_Q_gas_in', 
    'X_T_gas_in', 'X_T_sol_in', 'X_T_bed2_in', 'X_y_O2_in', 
    'X_w_coke_in', 'X_M_cat'
]

# ==========================================
# 2. 计算相对欧氏距离
# ==========================================
print("正在计算所有工况相对于超立方体中心的归一化欧氏距离...")

# Min-Max 归一化：将每个变量的取值范围线性映射到 [0, 1] 之间
df_norm = (df[x_cols] - df[x_cols].min()) / (df[x_cols].max() - df[x_cols].min())

# 超立方体的中心点为所有维度均为 0.5
center_point = np.full(len(x_cols), 0.5)

# 计算每个数据点到中心点的欧氏距离： D = sqrt( sum( (x_i - 0.5)^2 ) )
df['Euclidean_Distance'] = np.sqrt(((df_norm - center_point)**2).sum(axis=1))

# 计算二段脱碳率（即总脱碳率）的绝对误差 (%)
df['True_Decoke'] = df['Decoke_Rate_Total'] * 100
df['AbsErr_Decoke'] = (df['Pred_Decoke_Rate_Total'] - df['Decoke_Rate_Total']).abs() * 100

# ==========================================
# 3. 数据可视化绘图
# ==========================================
print("正在绘制距离与脱碳率分布曲线...")
fig, axes = plt.subplots(1, 2, figsize=(18, 7))

# 为了画出清晰的“曲线”，我们对距离进行区间分箱（Binning），计算每个区间的均值
bins = np.linspace(df['Euclidean_Distance'].min(), df['Euclidean_Distance'].max(), 30)
df['Dist_Bin'] = pd.cut(df['Euclidean_Distance'], bins)
bin_centers = 0.5 * (bins[:-1] + bins[1:])
mean_true = df.groupby('Dist_Bin', observed=False)['True_Decoke'].mean().values
mean_err = df.groupby('Dist_Bin', observed=False)['AbsErr_Decoke'].mean().values

# --- 左图：中心距离 vs 真实脱碳率 ---
ax1 = axes[0]
ax1.scatter(df['Euclidean_Distance'], df['True_Decoke'], alpha=0.2, s=15, color='cornflowerblue', edgecolors='none', label='具体工况散点')
ax1.plot(bin_centers, mean_true, color='darkblue', lw=3, label='趋势均线 (平均脱碳率)')
ax1.set_title('超立方体中心距离 vs 真实脱碳率物理分布', fontsize=15, fontweight='bold')
ax1.set_xlabel('相对欧氏距离 (值越大越靠近多维参数边界)', fontsize=13)
ax1.set_ylabel('真实脱碳率 (%)', fontsize=13)
ax1.grid(True, linestyle='--', alpha=0.6)
ax1.legend(loc='best', fontsize=11)

# --- 右图：中心距离 vs 预测绝对误差 ---
ax2 = axes[1]
ax2.scatter(df['Euclidean_Distance'], df['AbsErr_Decoke'], alpha=0.2, s=15, color='salmon', edgecolors='none', label='单点误差散点')
ax2.plot(bin_centers, mean_err, color='darkred', lw=3, label='趋势均线 (平均绝对误差)')

# 添加一条代表可接受阈值的参考线（比如 0.5%）
ax2.axhline(0.5, color='black', linestyle=':', lw=2, label='0.5% 误差警戒线')

ax2.set_title('超立方体中心距离 vs 代理模型预测误差', fontsize=15, fontweight='bold')
ax2.set_xlabel('相对欧氏距离 (值越大越靠近多维参数边界)', fontsize=13)
ax2.set_ylabel('脱碳率预测绝对误差 (%)', fontsize=13)
ax2.grid(True, linestyle='--', alpha=0.6)
ax2.legend(loc='upper left', fontsize=11)

plt.suptitle('参数空间位置对脱碳率预测精度的影响分析', fontsize=18, fontweight='bold', y=0.98)
plt.tight_layout(rect=[0, 0, 1, 0.95])

output_img = 'distance_decoke_analysis.png'
plt.savefig(output_img, dpi=300, bbox_inches='tight')
print(f"\n✅ 分析完成！特征曲线已保存为 '{output_img}'")

# ==========================================
# 4. 阻塞退出
# ==========================================
input("\n按下回车键退出程序...")