import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import seaborn as sns
import matplotlib as mpl
import math

# Set global font styling
mpl.rcParams['font.family'] = 'serif'
mpl.rcParams['font.serif'] = ['Times New Roman']
mpl.rcParams['font.size'] = 10
mpl.rcParams['axes.unicode_minus'] = False 

def plot_histograms(df_subset, subset_name, y_cols):
    """
    针对传入的子数据集进行直方图绘制并保存。
    """
    print(f"开始绘制 [{subset_name}]... 数据行数: {len(df_subset)}")
    if len(df_subset) == 0:
        print(f"[{subset_name}] 没有数据，跳过绘图。\n")
        return

    # Calculate grid size for subplots
    n_cols = 4
    n_rows = math.ceil(len(y_cols) / n_cols)
    
    fig, axes = plt.subplots(n_rows, n_cols, figsize=(20, 4 * n_rows))
    axes = axes.flatten()
    
    # Generate histograms
    for i, col in enumerate(y_cols):
        ax = axes[i]
        # Drop NaNs for plotting
        data = df_subset[col].dropna()
        
        # Choose color based on variable type for better visual distinction
        color = 'skyblue'
        if 'Temp' in col or '_T' in col or 'Tgas' in col or 'Tsol' in col:
            color = 'salmon'
        elif 'coke' in col.lower() or 'Decoke' in col:
            color = 'gray'
        elif 'O2' in col:
            color = 'lightgreen'
        elif '_Z' in col:
            color = 'plum'
            
        sns.histplot(data, bins=50, kde=True, color=color, ax=ax, edgecolor='black', alpha=0.7)
        
        # Calculate some stats for the title
        mean_val = data.mean() if not data.empty else 0
        std_val = data.std() if not data.empty else 0
        
        ax.set_title(f"{col}\nMean: {mean_val:.2f} | Std: {std_val:.2f}", fontweight='bold', fontsize=11)
        ax.set_xlabel('Value')
        ax.set_ylabel('Frequency')
        ax.grid(True, linestyle='--', alpha=0.5)
    
    # Hide any unused subplots
    for j in range(len(y_cols), len(axes)):
        fig.delaxes(axes[j])
    
    # 增加总标题，区分不同数据集
    fig.suptitle(f"Output Variables Histograms - {subset_name}", fontsize=16, fontweight='bold', y=1.02)
    plt.tight_layout()
    
    # 保存图片，按子集名称动态命名
    filename = f'y_variables_histograms_{subset_name.replace(" ", "_")}.png'
    plt.savefig(filename, dpi=300, bbox_inches='tight')
    plt.close() # 释放内存
    print(f"成功保存直方图至: {filename}\n")


# 1. Read data
df = pd.read_csv('padsim_dataset_10params_10000.csv')
success_df = df[df['Status'] == 'Success'].copy()
print(f"Total rows: {len(df)}, Success rows: {len(success_df)}")

# 2. Identify all output variables (Y_* and Decoke_*)
y_cols = [c for c in success_df.columns if c.startswith('Y_') or c.startswith('Decoke_')]
print(f"Found {len(y_cols)} output variables.\n")

# 3. Convert to numeric just in case
for c in y_cols:
    success_df[c] = pd.to_numeric(success_df[c], errors='coerce')

# 4. 根据热点位置筛选数据
# 逻辑：一段热点温度 (Y_HotSpot_Sol_S1_T) 大于 二段热点温度 (Y_HotSpot_Sol_S2_T)
mask_stage1_hotspot = success_df['Y_HotSpot_Sol_S1_T'] > success_df['Y_HotSpot_Sol_S2_T']

df_s1_hotspot = success_df[mask_stage1_hotspot].copy()
df_s2_hotspot = success_df[~mask_stage1_hotspot].copy()

# 5. 分别调用函数作图
plot_histograms(df_s1_hotspot, "Stage 1 Hotspot", y_cols)
plot_histograms(df_s2_hotspot, "Stage 2 Hotspot", y_cols)