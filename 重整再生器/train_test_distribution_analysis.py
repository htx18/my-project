import os
import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import seaborn as sns
import matplotlib as mpl
from sklearn.model_selection import train_test_split

# =================================================================
# 0. 环境初始化配置
# =================================================================
os.chdir(os.path.dirname(os.path.abspath(__file__)))

# 设置全局中文字体防乱码
mpl.rcParams['font.sans-serif'] = ['SimHei', 'Microsoft YaHei']
mpl.rcParams['axes.unicode_minus'] = False 

# ==========================================
# 1. 数据读取与原汁原味的集合划分
# ==========================================
DATA_FILE = 'padsim_full_predictions_with_errors.csv'
print(f"正在读取预测文件: {DATA_FILE} ...")
df = pd.read_csv(DATA_FILE)

# 严格采用与训练代码完全相同的划分种子 (random_state=42)
# 以保证这里切出来的 df_train 和 df_test 与模型训练时完全一致
df_train, df_test = train_test_split(df, test_size=0.2, random_state=42)

train_count = len(df_train)
test_count = len(df_test)

print(f"全量有效数据: {len(df)} 组")
print(f"训练集划分: {train_count} 组 (80%)")
print(f"测试集划分: {test_count} 组 (20%)")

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
print("正在绘制训练集与测试集特征分布对比直方图...")
fig, axes = plt.subplots(2, 5, figsize=(24, 10))
axes = axes.flatten()

label_train = f'训练集 (Train)\n(n={train_count})'
label_test = f'测试集 (Test)\n(n={test_count})'

for i, col in enumerate(x_cols):
    ax = axes[i]
    
    # 绘制训练集直方图：stat='density' 保证面积归一化，消除数量差异带来的视觉误导
    sns.histplot(
        df_train[col], bins=40, stat='density', ax=ax, 
        color='cornflowerblue', alpha=0.5, linewidth=0, label=label_train
    )
    
    # 绘制测试集直方图
    sns.histplot(
        df_test[col], bins=40, stat='density', ax=ax, 
        color='salmon', alpha=0.5, linewidth=0, label=label_test
    )
    
    ax.set_title(x_labels[i], fontsize=14, fontweight='bold')
    ax.set_xlabel('')
    ax.set_ylabel('数据密度' if i % 5 == 0 else '', fontsize=12)
    ax.grid(True, linestyle='--', alpha=0.5)
    
    # 隐藏 y 轴的具体刻度数值
    ax.set_yticks([]) 
    
    # 仅在第一张图中显示完整图例
    if i == 0:
        ax.legend(loc='best', fontsize=11, framealpha=0.9)

plt.suptitle(f'数据集一致性校验：训练集 (80%) 与测试集 (20%) 参数空间分布对比', fontsize=20, fontweight='bold', y=0.98)
plt.tight_layout(rect=[0, 0, 1, 0.96])

output_img = 'train_test_distribution.png'
plt.savefig(output_img, dpi=300, bbox_inches='tight')
print(f"\n校验完成！分布对比图已保存为 '{output_img}'")

# ==========================================
# 3. 阻塞退出
# ==========================================
input("\n按下回车键退出程序...")