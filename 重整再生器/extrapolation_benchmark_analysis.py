import os
import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import matplotlib as mpl
from sklearn.metrics import r2_score, mean_absolute_error

# =================================================================
# 0. 环境初始化配置
# =================================================================
os.chdir(os.path.dirname(os.path.abspath(__file__)))

# 设置全局中文字体防乱码
mpl.rcParams['font.sans-serif'] = ['SimHei', 'Microsoft YaHei']
mpl.rcParams['axes.unicode_minus'] = False 

# ==========================================
# 1. 读取数据与清洗
# ==========================================
DATA_FILE = 'benchmark_extrapolation_dist2 - 副本.csv'
print(f"正在读取外推测试数据: {DATA_FILE} ...")
df = pd.read_csv(DATA_FILE)

total_samples = len(df)
# 过滤出 COMSOL 成功求解的样本，并剔除因特殊原因导致目标变量为 NaN 的行
df_success = df[df['Status'] == 'Success'].copy()
df_success = df_success.dropna(subset=['CO_Decoke_tot', 'AI_Decoke_tot', 'CO_MaxT_s2', 'AI_MaxT_s2'])
success_count = len(df_success)

print("-" * 50)
print(f"外推测试总样本数: {total_samples}")
print(f"COMSOL 成功收敛数: {success_count} (收敛率: {success_count/total_samples*100:.1f}%)")
print(f"平均 AI 推理耗时: {df_success['AI_Time_s'].mean()*1000:.2f} ms")
print(f"平均 COMSOL 求解耗时: {df_success['COMSOL_Time_s'].mean():.2f} s")
print(f"计算加速比: 约 {int(df_success['COMSOL_Time_s'].mean() / df_success['AI_Time_s'].mean())} 倍")
print("-" * 50)

# ==========================================
# 2. 核心指标对角线散点图 (Parity Plots)
# ==========================================
print("正在绘制代理模型 vs 机理模型的外推性能校验图...")

fig, axes = plt.subplots(2, 2, figsize=(14, 12))
axes = axes.flatten()

# 定义需要绘制的 4 个子图信息
plot_configs = [
    {
        'title': '总脱碳率外推表现',
        'co_col': 'CO_Decoke_tot', 'ai_col': 'AI_Decoke_tot',
        'multiplier': 100, 'unit': '%', 'color': 'gray'
    },
    {
        'title': '二段探针最高温 (热点) 外推表现',
        'co_col': 'CO_MaxT_s2', 'ai_col': 'AI_MaxT_s2',
        'multiplier': 1, 'unit': '℃', 'color': 'salmon'
    },
    {
        'title': '总出口固温外推表现',
        'co_col': 'CO_Tsol_out', 'ai_col': 'AI_Tsol_out',
        'multiplier': 1, 'unit': '℃', 'color': 'coral'
    },
    {
        'title': '总出口氧分率外推表现',
        'co_col': 'CO_yO2_out', 'ai_col': 'AI_yO2_out',
        'multiplier': 100, 'unit': '%', 'color': 'cornflowerblue'
    }
]

for i, config in enumerate(plot_configs):
    ax = axes[i]
    
    # 提取并乘以缩放系数 (用于将分率转为百分比)
    y_true = df_success[config['co_col']].values * config['multiplier']
    y_pred = df_success[config['ai_col']].values * config['multiplier']
    
    # 计算指标
    r2 = r2_score(y_true, y_pred)
    mae = mean_absolute_error(y_true, y_pred)
    
    # 绘制散点
    ax.scatter(y_true, y_pred, alpha=0.7, color=config['color'], edgecolor='w', s=60)
    
    # 绘制 y=x 理想对角线
    min_val = min(np.min(y_true), np.min(y_pred))
    max_val = max(np.max(y_true), np.max(y_pred))
    # 稍微拓宽一点边界以容纳所有点
    margin = (max_val - min_val) * 0.05
    ax.plot([min_val - margin, max_val + margin], 
            [min_val - margin, max_val + margin], 
            'k--', lw=2, label='理想预测线 (y=x)')
    
    # 动态误差带 (± 2个单位或 ±0.5%，依据变量类型设定视觉辅助线)
    if config['unit'] == '℃':
        err_band = 5.0 # 摄氏度允许5度偏离带
    else:
        err_band = 0.5 # 百分比允许0.5%偏离带
        
    ax.fill_between([min_val - margin, max_val + margin], 
                    [min_val - margin - err_band, max_val + margin - err_band],
                    [min_val - margin + err_band, max_val + margin + err_band],
                    color='gray', alpha=0.1, label=f'±{err_band}{config["unit"]} 误差带')
    
    # 设置图表属性
    ax.set_title(config['title'], fontsize=15, fontweight='bold')
    ax.set_xlabel(f'COMSOL 真实值 [{config["unit"]}]', fontsize=12)
    ax.set_ylabel(f'MLP 预测值 [{config["unit"]}]', fontsize=12)
    
    # 在图表左上角/右下角标注精度得分
    textstr = '\n'.join((
        f'$R^2$ = {r2:.4f}',
        f'MAE = {mae:.3f} {config["unit"]}'
    ))
    props = dict(boxstyle='round', facecolor='white', alpha=0.8, edgecolor='gray')
    ax.text(0.05, 0.95, textstr, transform=ax.transAxes, fontsize=12,
            verticalalignment='top', bbox=props)
    
    ax.grid(True, linestyle='--', alpha=0.5)
    ax.legend(loc='lower right', fontsize=10)

plt.suptitle(f'代理模型外推性能评估 (相对欧氏距离=2.0, 有效样本: {success_count} 组)', 
             fontsize=20, fontweight='bold', y=0.96)
plt.tight_layout(rect=[0, 0, 1, 0.94])

output_img = 'extrapolation_parity_plot.png'
plt.savefig(output_img, dpi=300, bbox_inches='tight')
print(f"\n✅ 绘图完成！外推性能评估图已保存为 '{output_img}'")

# ==========================================
# 3. 阻塞退出
# ==========================================
input("\n按下回车键退出程序...")