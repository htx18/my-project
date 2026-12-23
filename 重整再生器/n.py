import pandas as pd
import matplotlib.pyplot as plt
import matplotlib.tri as tri
import numpy as np
import ast

# --- 1. 数据加载与归一化 ---
def clean_val(val):
    if pd.isna(val): return np.nan
    if isinstance(val, (int, float)): return float(val)
    if isinstance(val, str):
        val = val.replace('[m/s]', '').replace('[degC]', '').replace('%', '').strip()
        if val.startswith('[') and val.endswith(']'):
            try:
                parsed = ast.literal_eval(val)
                if isinstance(parsed, list): return float(parsed[0])
            except: pass
        try: return float(val)
        except: return np.nan
    return np.nan

df = pd.read_csv('scan_3params_2targets.csv')
for col in ['Velocity_Inward', 'w_coke_in', 'T_gas_in1', 'Result_O2', 'Result_Temp']:
    if col in df.columns: df[col] = df[col].apply(clean_val)
df_clean = df.dropna(subset=['Result_O2', 'Result_Temp'])

if len(df_clean) > 0:
    # 归一化参数到 0-1 范围，用于计算重心坐标
    # 注意：这里展示的是参数的"相对强度"，而非绝对值
    v_norm = (df_clean['Velocity_Inward'] - df_clean['Velocity_Inward'].min()) / (df_clean['Velocity_Inward'].max() - df_clean['Velocity_Inward'].min() + 1e-9)
    c_norm = (df_clean['w_coke_in'] - df_clean['w_coke_in'].min()) / (df_clean['w_coke_in'].max() - df_clean['w_coke_in'].min() + 1e-9)
    t_norm = (df_clean['T_gas_in1'] - df_clean['T_gas_in1'].min()) / (df_clean['T_gas_in1'].max() - df_clean['T_gas_in1'].min() + 1e-9)

    # 计算相对权重 (a+b+c=1)
    total = v_norm + c_norm + t_norm
    total[total == 0] = 1.0
    a = v_norm / total # Velocity 权重 (对应顶点 Top)
    b = c_norm / total # Coke 权重 (对应顶点 Left)
    c = t_norm / total # Temp 权重 (对应顶点 Right)

    # 转换为笛卡尔坐标 (Cartesian Coordinates) 用于绘图
    # Top: (0.5, sqrt(3)/2), Left: (0, 0), Right: (1, 0)
    corner_top = np.array([0.5, np.sqrt(3)/2]) 
    corner_left = np.array([0.0, 0.0])         
    corner_right = np.array([1.0, 0.0])        
    
    x = a * corner_top[0] + b * corner_left[0] + c * corner_right[0]
    y = a * corner_top[1] + b * corner_left[1] + c * corner_right[1]
    
    # --- 2. 绘图 ---
    fig, axes = plt.subplots(1, 2, figsize=(18, 8))
    fig.suptitle('Ternary Heatmaps: Relative Parameter Importance', fontsize=20, fontweight='bold', y=1.05)
    
    targets = [('Result_O2', 'O2 Concentration', 'viridis'), ('Result_Temp', 'Outlet Temperature', 'magma')]
    
    for i, (target_col, title, cmap_name) in enumerate(targets):
        ax = axes[i]
        ax.set_aspect('equal')
        ax.axis('off') # 隐藏坐标轴
        
        # 画三角形边框
        triangle_x = [0, 1, 0.5, 0]
        triangle_y = [0, 0, np.sqrt(3)/2, 0]
        ax.plot(triangle_x, triangle_y, 'k-', linewidth=2)
        
        # 标注顶点
        ax.text(0.5, np.sqrt(3)/2 + 0.05, 'High Velocity', ha='center', fontsize=12, fontweight='bold')
        ax.text(0.0, -0.05, 'High Coke', ha='center', fontsize=12, fontweight='bold')
        ax.text(1.0, -0.05, 'High Temp', ha='center', fontsize=12, fontweight='bold')
        
        # 绘制热图 (Contour)
        # 使用 matplotlib 的三角网格插值
        triang = tri.Triangulation(x, y)
        cntr = ax.tricontourf(triang, df_clean[target_col], levels=14, cmap=cmap_name)
        
        # 绘制实际数据点
        ax.scatter(x, y, c='k', s=40, alpha=0.6, label='Simulated Points')
        
        # 添加颜色条
        cbar = plt.colorbar(cntr, ax=ax, shrink=0.7)
        cbar.set_label(title, fontsize=12)
        ax.set_title(title, y=0.95, fontsize=16)

    plt.tight_layout()
    plt.savefig('scan_ternary_plot.png')
    print("正三角形热图 (Ternary Heatmap) 已生成！")
else:
    print("无有效数据")