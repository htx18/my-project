import pandas as pd
import matplotlib.pyplot as plt
import ast

# 读取数据
df = pd.read_csv('calibration_results_final.csv')

# 数据清洗函数
def parse_val(val):
    if isinstance(val, str):
        # 处理类似 "[0.232]" 的字符串格式
        try:
            clean = val.replace('[m/s]', '').replace('%', '')
            if '[' in clean:
                return float(ast.literal_eval(clean)[0])
            return float(clean)
        except:
            return None
    return float(val)

df['c_O2_num'] = df['c_O2_out2_sim'].apply(parse_val)
df['Velocity_Num'] = df['Velocity_Inward'].apply(parse_val)
df['Coke_Num'] = df['w_coke_in']

# 绘图
plt.figure(figsize=(10, 6))

coke_values = sorted(df['Coke_Num'].unique())
markers = ['o', 's', '^', 'D']

for i, coke in enumerate(coke_values):
    subset = df[df['Coke_Num'] == coke].sort_values('Velocity_Num')
    plt.plot(subset['Velocity_Num'], subset['c_O2_num'], 
             marker=markers[i % len(markers)], 
             linewidth=2,
             label=f'Coke_in = {coke}')

# 绘制目标线
target_val = 0.3026
plt.axhline(y=target_val, color='r', linestyle='--', linewidth=2, label=f'Target = {target_val}')

plt.title('Parameter Calibration: O2 Concentration vs Velocity')
plt.xlabel('Inward Velocity [m/s]')
plt.ylabel('Outlet O2 Concentration [mol/m^3]')
plt.grid(True, linestyle=':', alpha=0.6)
plt.legend()
plt.tight_layout()
plt.show() # 如果在脚本中请使用 plt.savefig('plot.png')