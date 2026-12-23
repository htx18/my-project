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
# 1. 数据读取与绝对误差计算
# ==========================================
DATA_FILE = 'padsim_full_predictions_with_errors.csv'
print(f"正在读取预测文件: {DATA_FILE} ...")
df = pd.read_csv(DATA_FILE)

# 计算“总脱碳率”的绝对误差，单位转换为百分点 (%)
# 例如：预测为 0.73 (73%)，真实为 0.72 (72%)，则绝对误差为 1.0 (%)
df['AbsErr_Decoke_Total'] = (df['Pred_Decoke_Rate_Total'] - df['Decoke_Rate_Total']).abs() * 100

# 自定义绝对误差阈值 (您可以根据工程接受度自行修改，此处假设为误差超出 0.5%)
ERR_THRESHOLD = 0.3

# 提取超出该绝对误差阈值的数据集
df_worst = df[df['AbsErr_Decoke_Total'] >= ERR_THRESHOLD]
total_count = len(df)
worst_count = len(df_worst)

print(f"全量有效数据: {total_count} 组")
print(f"设定绝对误差阈值: >= {ERR_THRESHOLD}%")
print(f"筛选出极大误差集: {worst_count} 组 (占比 {(worst_count/total_count)*100:.2f}%)")

# 10 个输入特征的列名与标签
x_cols = [
    'X_alpha_reac', 'X_alpha_h_gs', 'X_E_a', 'X_Q_gas_in', 
    'X_T_gas_in', 'X_T_sol_in', 'X_T_bed2_in', 'X_y_O2_in', 
    'X_w_coke_in', 'X_M_cat'
]
x_labels = [
    '本征反应系数', '气固传热系数', '活化能 Ea', '进气风量 Q', 
    '进气气温', '入炉固温', '二段入炉气温', '入口氧浓度', 
    '入口含碳量', '催化剂流量'
]

# ==========================================
# 2. 绘制 2x5 的无边框直方图
# ==========================================
print("正在绘制基于绝对误差的特征分布直方图...")
fig, axes = plt.subplots(2, 5, figsize=(24, 10))
axes = axes.flatten()

# 统一设定图例中的标签内容，将阈值与数量信息包含进去
label_all = f'全量数据基准\n(n={total_count})'
label_worst = f'极大误差集\n(脱碳率偏差 $\geq$ {ERR_THRESHOLD}%)\n(共 {worst_count} 组)'

for i, col in enumerate(x_cols):
    ax = axes[i]
    
    # 绘制全量数据直方图：stat='density' 保证面积归一化，linewidth=0 消除边缘线
    sns.histplot(
        df[col], bins=40, stat='density', ax=ax, 
        color='cornflowerblue', alpha=0.3, linewidth=0, label=label_all
    )
    
    # 绘制极大误差集直方图，如果该集为空则跳过以防报错
    if worst_count > 0:
        sns.histplot(
            df_worst[col], bins=40, stat='density', ax=ax, 
            color='salmon', alpha=0.7, linewidth=0, label=label_worst
        )
    
    ax.set_title(x_labels[i], fontsize=14, fontweight='bold')
    ax.set_xlabel('')
    ax.set_ylabel('数据密度' if i % 5 == 0 else '', fontsize=12)
    ax.grid(True, linestyle='--', alpha=0.5)
    
    # 隐藏 y 轴的具体刻度数值，仅保留横向网格线做对比参考
    ax.set_yticks([]) 
    
    # 仅在第一张图中显示完整图例
    if i == 0:
        ax.legend(loc='best', fontsize=11, framealpha=0.9)

plt.suptitle(f'极大误差分布特征：基于脱碳率绝对误差的硬性切割定位', fontsize=20, fontweight='bold', y=0.98)
plt.tight_layout(rect=[0, 0, 1, 0.96])

output_img = 'absolute_error_distribution.png'
plt.savefig(output_img, dpi=300, bbox_inches='tight')
print(f"\n✅ 绘图完成！新的直方图诊断报告已保存为 '{output_img}'")

# ==========================================
# 3. 阻塞退出
# ==========================================
input("\n按下回车键退出程序...")