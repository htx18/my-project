import os
import pandas as pd
import numpy as np
import torch
import torch.nn as nn
import joblib
import matplotlib.pyplot as plt
import matplotlib as mpl

# =================================================================
# 0. 环境初始化配置
# =================================================================
os.chdir(os.path.dirname(os.path.abspath(__file__)))
mpl.rcParams['font.sans-serif'] = ['SimHei', 'Microsoft YaHei']
mpl.rcParams['axes.unicode_minus'] = False 

# ==========================================
# 1. 重构神经网络架构
# ==========================================
class DualHeadMLP(nn.Module):
    def __init__(self, input_dim, temp_dim, frac_dim):
        super(DualHeadMLP, self).__init__()
        self.shared_layers = nn.Sequential(
            nn.Linear(input_dim, 256), nn.Mish(),
            nn.Linear(256, 256), nn.Mish(),
            nn.Linear(256, 128), nn.Mish()
        )
        self.head_temp = nn.Linear(128, temp_dim)
        self.head_frac = nn.Sequential(
            nn.Linear(128, frac_dim), nn.Sigmoid()
        )
    def forward(self, x):
        shared_features = self.shared_layers(x)
        out_temp = self.head_temp(shared_features)
        out_frac = self.head_frac(shared_features)
        return out_temp, out_frac

# ==========================================
# 2. 加载数据与模型
# ==========================================
DATA_FILE = 'padsim_dataset_10params_2D_20000.csv'
WEIGHTS_FILE = 'padsim_dual_head_model.pth'
SCALER_X_FILE = 'scaler_X.pkl'

print(">>> 正在加载数据与模型权重...")
df = pd.read_csv(DATA_FILE)
df = df[df['Status'] == 'Success'].copy()

x_cols = [
    'X_alpha_reac', 'X_alpha_h_gs', 'X_E_a', 'X_Q_gas_in', 'X_T_gas_in', 
    'X_T_sol_in', 'X_T_bed2_in', 'X_y_O2_in', 'X_w_coke_in', 'X_M_cat'
]
x_labels = [
    '本征反应系数', '气固传热系数', '活化能 Ea', '进气风量 Q', '进气气温', 
    '入炉固温', '二段入炉气温', '入口氧浓度', '入口含碳量', '催化剂流量'
]

bounds = {col: (df[col].min(), df[col].max()) for col in x_cols}
baseline_S0 = df[x_cols].median().values  # 初始基准

scaler_X = joblib.load(SCALER_X_FILE)
model = DualHeadMLP(input_dim=10, temp_dim=44, frac_dim=5)
model.load_state_dict(torch.load(WEIGHTS_FILE, map_location='cpu'))
model.eval()

# ==========================================
# 3. 定义 6 个极端边界压力测试基准 (S1-S6)
# ==========================================
stress_cases = {
    'S1': ('X_w_coke_in', 'max', '入口含碳量上边界'),
    'S2': ('X_M_cat', 'max', '催化剂流率上边界'),
    'S3': ('X_y_O2_in', 'min', '入口氧浓度下边界'),
    'S4': ('X_Q_gas_in', 'min', '进气风量下边界'),
    'S5': ('X_T_gas_in', 'min', '进气气温下边界'),
    'S6': ('X_alpha_reac', 'min', '反应速率常数下边界')
}

# ==========================================
# 4. 循环生成 6 张压力测试报告图
# ==========================================
for s_name, (focus_col, direction, desc) in stress_cases.items():
    print(f"\n>>> 正在生成压力测试报告 [{s_name}]: 锚定 {desc}")
    
    # 构造新的极限基准点 S_n
    baseline_Sn = baseline_S0.copy()
    focus_idx = x_cols.index(focus_col)
    baseline_Sn[focus_idx] = bounds[focus_col][1] if direction == 'max' else bounds[focus_col][0]
    
    # 提前计算该极限基准点的准确脱碳率
    with torch.no_grad():
        X_base_tensor = torch.FloatTensor(scaler_X.transform([baseline_Sn]))
        _, pred_frac_base = model(X_base_tensor)
        base_pred_decoke = pred_frac_base.numpy()[0, 1] * 100
        
    fig, axes = plt.subplots(2, 5, figsize=(24, 10))
    axes = axes.flatten()
    
    for i, col in enumerate(x_cols):
        ax = axes[i]
        min_val, max_val = bounds[col]
        extrap_margin = (max_val - min_val) * 0.3
        sweep_min, sweep_max = min_val - extrap_margin, max_val + extrap_margin
        
        sweep_vals = np.linspace(sweep_min, sweep_max, 100)
        
        # 构建测试矩阵
        test_X_matrix = np.tile(baseline_Sn, (100, 1))
        test_X_matrix[:, i] = sweep_vals
        
        with torch.no_grad():
            X_tensor = torch.FloatTensor(scaler_X.transform(test_X_matrix))
            _, pred_frac = model(X_tensor)
        
        pred_decoke = pred_frac.numpy()[:, 1] * 100
        
        ax.plot(sweep_vals, pred_decoke, color='#1f77b4', lw=3, label='MLP 预测斜率')
        
        # 绘制极值基准点 (小黑点)
        ax.scatter([baseline_Sn[i]], [base_pred_decoke], color='black', zorder=5, s=80, label=f'{s_name} 基准点')
        
        ax.axvline(min_val, color='k', linestyle='--', alpha=0.8, lw=1.5)
        ax.axvline(max_val, color='k', linestyle='--', alpha=0.8, lw=1.5)
        
        ax.axvspan(sweep_min, min_val, color='salmon', alpha=0.15)
        ax.axvspan(max_val, sweep_max, color='salmon', alpha=0.15)
        ax.axvspan(min_val, max_val, color='lightgreen', alpha=0.15)
        
        ax.set_title(x_labels[i], fontsize=14, fontweight='bold')
        if i % 5 == 0:
            ax.set_ylabel('总出口脱碳率 (%)', fontsize=12)
        ax.grid(True, linestyle=':', alpha=0.7)
        if i == 0:
            ax.legend(loc='best', fontsize=10)

    plt.suptitle(f'极端工况压力测试 {s_name}：锚定【{desc}】', fontsize=20, fontweight='bold', y=0.98)
    plt.tight_layout(rect=[0, 0, 1, 0.96])
    
    output_img = f'stress_test_{s_name}.png'
    plt.savefig(output_img, dpi=300, bbox_inches='tight')
    # 释放内存，防止图太多卡死
    plt.close(fig) 

print("\n" + "="*60)
print("✅ 巅峰对决：6组交叉非线性压力测试已全部生成！")
print("请在文件夹中查看 'stress_test_S1.png' 到 'stress_test_S6.png'")
print("="*60)
input("\n按下回车键退出程序...")