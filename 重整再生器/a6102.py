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
# 1. 数据读取与误差指标定义
# ==========================================
DATA_FILE = 'padsim_full_predictions_with_errors.csv'
print(f"正在读取全量预测文件: {DATA_FILE} ...")
df = pd.read_csv(DATA_FILE)

# 我们选择一个最具代表性的核心指标的相对误差作为评判标准
# 您也可以换成 'Err_Y_yO2_out(%)' 或者它们的平均值
TARGET_ERR_COL = 'Err_Decoke_Rate_Total(%)'

# 提取排名前 5% 的极大误差阈值
threshold = df[TARGET_ERR_COL].quantile(0.95)
df_worst = df[df[TARGET_ERR_COL] >= threshold]

print(f"全量有效数据: {len(df)} 组")
print(f"已锁定相对误差最大的前 5% 数据: {len(df_worst)} 组 (阈值 >= {threshold:.2f}%)")

# 10 个输入特征的列名
x_cols = [
    'X_alpha_reac', 'X_alpha_h_gs', 'X_E_a', 'X_Q_gas_in', 
    'X_T_gas_in', 'X_T_sol_in', 'X_T_bed2_in', 'X_y_O2_in', 
    'X_w_coke_in', 'X_M_cat'
]

# 对应的中文物理含义（用于画图更直观）
x_labels = [
    '本征反应系数', '气固传热系数', '活化能 Ea', '进气风量 Q', 
    '进气气温', '入炉固温', '二段入炉气温', '入口氧浓度', 
    '入口含碳量', '催化剂流量'
]

# ==========================================
# 2. 绘制 2x5 的特征空间分布密度图
# ==========================================
print("正在绘制极大误差空间分布定位图...")
fig, axes = plt.subplots(2, 5, figsize=(22, 9))
axes = axes.flatten()

for i, col in enumerate(x_cols):
    ax = axes[i]
    
    # 绘制全量数据的分布 (蓝色基准)
    sns.kdeplot(df[col], ax=ax, fill=True, color='cornflowerblue', alpha=0.3, label='全量数据 (均布基准)')
    
    # 绘制极大误差集的数据分布 (红色高亮)
    sns.kdeplot(df_worst[col], ax=ax, fill=True, color='salmon', alpha=0.6, label='Top 5% 极大误差集')
    
    ax.set_title(x_labels[i], fontsize=14, fontweight='bold')
    ax.set_xlabel('')
    ax.set_ylabel('概率密度' if i % 5 == 0 else '', fontsize=12)
    ax.grid(True, linestyle='--', alpha=0.5)
    
    # 隐藏 y 轴的具体刻度数值（因为我们只看相对分布形状）
    ax.set_yticks([]) 
    
    if i == 0:
        ax.legend(loc='upper right', fontsize=11)

plt.suptitle(f'极大误差空间分布定位 (基于 {TARGET_ERR_COL})', fontsize=20, fontweight='bold', y=0.98)
plt.tight_layout(rect=[0, 0, 1, 0.96])

output_img = 'error_spatial_distribution.png'
plt.savefig(output_img, dpi=300, bbox_inches='tight')
print(f"\n✅ 诊断完成！极其直观的分布定位图已保存为 '{output_img}'")

# ==========================================
# 3. 阻塞退出
# ==========================================
input("\n按下回车键退出程序...")