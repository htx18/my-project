import os
os.chdir(os.path.dirname(os.path.abspath(__file__)))

import pandas as pd
import seaborn as sns
import matplotlib.pyplot as plt
import matplotlib as mpl

# 统一设置中文字体
mpl.rcParams['font.sans-serif'] = ['SimHei', 'Microsoft YaHei', 'sans-serif']
mpl.rcParams['axes.unicode_minus'] = False

# 1. 读取数据并计算衍生变量
df = pd.read_csv('geometry_sweep_cylindrical.csv')
df['Bed_Thickness_m'] = df['Ra2_m'] - df['Ra1_m']

# 2. 绘制性能权衡气泡图
plt.figure(figsize=(10, 6))
scatter = plt.scatter(df['Max_Probe_Temp_C'], df['Decoke_Rate_wt'], 
                      c=df['Bed_Thickness_m'], s=(df['H1_m']-1)*100, 
                      cmap='coolwarm', alpha=0.8, edgecolors='k')
plt.colorbar(scatter, label='床层厚度 (m)')
plt.title('性能权衡: 热点温度 vs 脱碳率 (气泡大小=床层高度)')
plt.xlabel('热点温度 (°C)')
plt.ylabel('脱碳率 (wt%)')
plt.grid(True, linestyle='--', alpha=0.6)
plt.tight_layout()
plt.show()

input()