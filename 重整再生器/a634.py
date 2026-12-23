import os
import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
from sklearn.linear_model import LinearRegression
from sklearn.metrics import r2_score
import matplotlib as mpl

# ---------------------------------------------------------
# 0. 环境与配置
# ---------------------------------------------------------
os.chdir(os.path.dirname(os.path.abspath(__file__)))
mpl.rcParams['font.sans-serif'] = ['SimHei', 'Microsoft YaHei']
mpl.rcParams['axes.unicode_minus'] = False 

# ---------------------------------------------------------
# 1. 数据读取与预处理
# ---------------------------------------------------------
print("正在读取数据并计算...")
df = pd.read_csv('padsim_dataset_10params_2D_10000.csv')
df = df[df['Status'] == 'Success'].copy()

# 【修改这里】：强制转换为 float 类型
y_true = df['Y_yO2_out'].astype(float).values * 100  
temp_color = df['Y_Tgas_out'].astype(float).values

# ---------------------------------------------------------
# 2. 测试 A：原始变量的纯线性叠加
# ---------------------------------------------------------
X_raw = df[['X_y_O2_in', 'X_Q_gas_in', 'X_w_coke_in', 'X_M_cat', 'Decoke_Rate_Total']].values
model_raw = LinearRegression().fit(X_raw, y_true)
y_pred_raw = model_raw.predict(X_raw)
r2_raw = r2_score(y_true, y_pred_raw)

# ---------------------------------------------------------
# 3. 测试 B：包含化学计量的代理特征
# ---------------------------------------------------------
df['Consumed_O2_Proxy'] = (df['X_M_cat'] * df['X_w_coke_in'] * df['Decoke_Rate_Total']) / df['X_Q_gas_in']
X_physics = df[['X_y_O2_in', 'Consumed_O2_Proxy']].values
model_physics = LinearRegression().fit(X_physics, y_true)
y_pred_physics = model_physics.predict(X_physics)
r2_physics = r2_score(y_true, y_pred_physics)

# ---------------------------------------------------------
# 4. 可视化生成
# ---------------------------------------------------------
fig, axes = plt.subplots(1, 2, figsize=(16, 7))

# 公共绘图参数
min_val = min(y_true)
max_val = max(y_true)
scatter_kws = {'alpha': 0.7, 'edgecolor': 'w', 'linewidth': 0.5, 's': 40}

# --- 图 A：原始变量拟合 ---
sc_a = axes[0].scatter(y_true, y_pred_raw, c=temp_color, cmap='coolwarm', **scatter_kws)
axes[0].plot([min_val, max_val], [min_val, max_val], 'k--', lw=2, label='完美预测线')
axes[0].set_title(f'测试 A：原始变量直接线性叠加\n$R^2$ = {r2_raw:.4f}', fontsize=14, fontweight='bold')
axes[0].set_xlabel('真实总出口氧分率 (COMSOL) [%]', fontsize=12)
axes[0].set_ylabel('线性回归预测值 [%]', fontsize=12)
axes[0].grid(True, linestyle='--', alpha=0.6)
axes[0].legend()

# --- 图 B：代理特征拟合 ---
sc_b = axes[1].scatter(y_true, y_pred_physics, c=temp_color, cmap='coolwarm', **scatter_kws)
axes[1].plot([min_val, max_val], [min_val, max_val], 'k--', lw=2, label='完美预测线')
axes[1].set_title(f'测试 B：化学计量代理特征拟合\n$R^2$ = {r2_physics:.4f}', fontsize=14, fontweight='bold')
axes[1].set_xlabel('真实总出口氧分率 (COMSOL) [%]', fontsize=12)
axes[1].grid(True, linestyle='--', alpha=0.6)
axes[1].legend()

# --- 添加颜色条 (Colorbar) ---
cbar = fig.colorbar(sc_b, ax=axes.ravel().tolist(), shrink=0.8, pad=0.02)
cbar.set_label('总出口气温 (Y_Tgas_out) [℃]', fontsize=12, fontweight='bold')

# 添加全局标题
plt.suptitle('出口氧分率独立性求证：热力学非线性带来的残差撕裂', fontsize=18, fontweight='bold', y=0.98)

plt.tight_layout(rect=[0, 0, 0.9, 0.95])
plt.savefig('O2_independence_analysis.png', dpi=300)
print("\n✅ 可视化图表已生成：'O2_independence_analysis.png'")
print("请打开图片观察数据点的颜色分层现象。")

input("\n按下回车键退出程序...")