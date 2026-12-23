import pandas as pd
import numpy as np
import torch
import torch.nn as nn
import torch.optim as optim
from torch.utils.data import TensorDataset, DataLoader
from sklearn.model_selection import train_test_split
from sklearn.preprocessing import StandardScaler
import matplotlib.pyplot as plt
from tqdm import tqdm
import os
import matplotlib as mpl
from sklearn.metrics import r2_score
import joblib  # 【新增】用于持久化保存 StandardScaler

# 设置全局中文字体防乱码
mpl.rcParams['font.sans-serif'] = ['SimHei', 'Microsoft YaHei']
mpl.rcParams['axes.unicode_minus'] = False 

# =================================================================
# 0. 环境初始化配置
# =================================================================
# 将工作目录切换到当前脚本所在文件夹
os.chdir(os.path.dirname(os.path.abspath(__file__)))

# ==========================================
# 1. 数据加载与物理特征清洗
# ==========================================
# 替换为您最新的 20000 组数据文件名
DATA_FILE = 'padsim_dataset_10params_2D_20000.csv' 

print(">>> [1/6] 正在读取并清洗数据...")
df = pd.read_csv(DATA_FILE)

# 排除发散失败的行
df = df[df['Status'] == 'Success'].copy()
print(f"有效数据量: {len(df)} 组")

# 定义 X (10维输入)
x_cols = [
    'X_alpha_reac', 'X_alpha_h_gs', 'X_E_a', 'X_Q_gas_in', 
    'X_T_gas_in', 'X_T_sol_in', 'X_T_bed2_in', 'X_y_O2_in', 
    'X_w_coke_in', 'X_M_cat'
]

# 定义 Y 阵营 A：温度场 (44维，无物理极值限制)
y_temp_cols = [
    'Y_Tgas_out', 'Y_Tsol_out', 'Y_Tgas_stage1', 'Y_Tsol_stage1'
]
# 自动抓取 40 个固定探针的列名
probe_cols = [col for col in df.columns if col.startswith('Y_Probe_')]
y_temp_cols.extend(probe_cols)

# 定义 Y 阵营 B：转化率与摩尔分数 (5维，严格受限于 [0, 1])
y_frac_cols = [
    'Decoke_Rate_Stage1', 'Decoke_Rate_Total', 
    'Y_yO2_out', 'Y_yO2_stage1', 'Y_yO2_stage2_in'
]

# ==========================================
# 2. 数据标准化与张量转换
# ==========================================
print(">>> [2/6] 正在进行数据标准化与切分...")
X = df[x_cols].values
Y_temp = df[y_temp_cols].values
Y_frac = df[y_frac_cols].values

# 对输入 X 进行标准化 (均值 0，方差 1)
scaler_X = StandardScaler()
X_scaled = scaler_X.fit_transform(X)

# 对温度 Y 进行标准化 (防止由于温度值高达 500 而主导 Loss 函数)
scaler_Y_temp = StandardScaler()
Y_temp_scaled = scaler_Y_temp.fit_transform(Y_temp)

# 划分训练集 (80%) 和验证集 (20%)
X_train, X_val, Y_temp_train, Y_temp_val, Y_frac_train, Y_frac_val = train_test_split(
    X_scaled, Y_temp_scaled, Y_frac, test_size=0.2, random_state=42
)

# 转换为 PyTorch Tensors
X_train_t = torch.FloatTensor(X_train)
Y_temp_train_t = torch.FloatTensor(Y_temp_train)
Y_frac_train_t = torch.FloatTensor(Y_frac_train)

X_val_t = torch.FloatTensor(X_val)
Y_temp_val_t = torch.FloatTensor(Y_temp_val)
Y_frac_val_t = torch.FloatTensor(Y_frac_val)

# 构建 DataLoader
batch_size = 64
train_dataset = TensorDataset(X_train_t, Y_temp_train_t, Y_frac_train_t)
train_loader = DataLoader(train_dataset, batch_size=batch_size, shuffle=True)

# ==========================================
# 3. 搭建双头物理多层感知机 (Dual-Head MLP)
# ==========================================
print(">>> [3/6] 正在构建物理神经网络架构...")

class DualHeadMLP(nn.Module):
    def __init__(self, input_dim, temp_dim, frac_dim):
        super(DualHeadMLP, self).__init__()
        
        self.shared_layers = nn.Sequential(
            nn.Linear(input_dim, 256),
            nn.Mish(),
            nn.Linear(256, 256),
            nn.Mish(),
            nn.Linear(256, 128),
            nn.Mish()
        )
        
        self.head_temp = nn.Linear(128, temp_dim)
        
        self.head_frac = nn.Sequential(
            nn.Linear(128, frac_dim),
            nn.Sigmoid()
        )
        
    def forward(self, x):
        shared_features = self.shared_layers(x)
        out_temp = self.head_temp(shared_features)
        out_frac = self.head_frac(shared_features)
        return out_temp, out_frac

model = DualHeadMLP(input_dim=len(x_cols), temp_dim=len(y_temp_cols), frac_dim=len(y_frac_cols))

device = torch.device('cuda' if torch.cuda.is_available() else 'cpu')
model.to(device)
print(f"正在使用计算设备: {device}")

# ==========================================
# 4. 训练核心回路 (炼丹炉)
# ==========================================
print(">>> [4/6] Start Training...")

criterion = nn.MSELoss()
optimizer = optim.Adam(model.parameters(), lr=0.001, weight_decay=1e-5) 

epochs = 500
train_losses = []
val_losses = []

for epoch in range(epochs):
    model.train()
    batch_losses = []
    
    for batch_x, batch_y_temp, batch_y_frac in train_loader:
        batch_x, batch_y_temp, batch_y_frac = batch_x.to(device), batch_y_temp.to(device), batch_y_frac.to(device)
        
        optimizer.zero_grad()
        pred_temp, pred_frac = model(batch_x)
        
        loss_temp = criterion(pred_temp, batch_y_temp)
        loss_decoke = criterion(pred_frac[:, 0:2], batch_y_frac[:, 0:2])
        loss_o2 = criterion(pred_frac[:, 2:5], batch_y_frac[:, 2:5])
        
        # 统一权重：温度1，脱碳率100，氧分率100
        total_loss = 1.0 * loss_temp + 100 * loss_decoke + 100 * loss_o2
        
        total_loss.backward()
        optimizer.step()
        
        batch_losses.append(total_loss.item())
        
    train_losses.append(np.mean(batch_losses))
    
    # 验证环节
    model.eval()
    with torch.no_grad():
        X_val_t = X_val_t.to(device)
        Y_temp_val_t = Y_temp_val_t.to(device)
        Y_frac_val_t = Y_frac_val_t.to(device)
        
        val_pred_temp, val_pred_frac = model(X_val_t)
        
        v_loss_temp = criterion(val_pred_temp, Y_temp_val_t)
        v_loss_decoke = criterion(val_pred_frac[:, 0:2], Y_frac_val_t[:, 0:2])
        v_loss_o2 = criterion(val_pred_frac[:, 2:5], Y_frac_val_t[:, 2:5])
        
        val_loss = 1.0 * v_loss_temp + 10.0 * v_loss_decoke + 1000.0 * v_loss_o2
        val_losses.append(val_loss.item())
        
    if (epoch+1) % 50 == 0:
        print(f"Epoch [{epoch+1}/{epochs}] | Train Loss: {train_losses[-1]:.4f} | Val Loss: {val_losses[-1]:.4f}")

# ==========================================
# 5. 可视化评估与模型保存
# ==========================================
print(">>> [5/6] 训练完毕，正在生成模型诊断报告与保存模型权重...")

val_pred_temp_real = scaler_Y_temp.inverse_transform(val_pred_temp.cpu().numpy())
Y_temp_val_real = scaler_Y_temp.inverse_transform(Y_temp_val)

val_pred_frac_cpu = val_pred_frac.cpu().numpy()
Y_frac_val_cpu = Y_frac_val

fig, axes = plt.subplots(2, 2, figsize=(12, 10))

# 图1
axes[0, 0].plot(train_losses, label='Train Loss', color='#1f77b4', lw=2)
axes[0, 0].plot(val_losses, label='Val Loss', color='#ff7f0e', lw=2)
axes[0, 0].set_title('Loss 收敛曲线', fontsize=14, fontweight='bold')
axes[0, 0].set_xlabel('Epochs', fontsize=12)
axes[0, 0].set_ylabel('Total Loss', fontsize=12)
axes[0, 0].legend()
axes[0, 0].grid(True, linestyle='--', alpha=0.6)

# 图2
idx_t = y_temp_cols.index('Y_Tsol_out')
y_true_t = Y_temp_val_real[:, idx_t]
y_pred_t = val_pred_temp_real[:, idx_t]
r2_t = r2_score(y_true_t, y_pred_t)
axes[0, 1].scatter(y_true_t, y_pred_t, alpha=0.6, color='salmon', edgecolor='w', s=50)
axes[0, 1].plot([min(y_true_t), max(y_true_t)], [min(y_true_t), max(y_true_t)], 'k--', lw=2)
axes[0, 1].set_title(f'二段出口固温 ($R^2$={r2_t:.4f})', fontsize=14, fontweight='bold')
axes[0, 1].set_xlabel('真实值 [℃]', fontsize=12)
axes[0, 1].set_ylabel('预测值 [℃]', fontsize=12)
axes[0, 1].grid(True, linestyle='--', alpha=0.6)

# 图3
idx_d = y_frac_cols.index('Decoke_Rate_Total')
y_true_d = Y_frac_val_cpu[:, idx_d] * 100
y_pred_d = val_pred_frac_cpu[:, idx_d] * 100
r2_d = r2_score(y_true_d, y_pred_d)
axes[1, 0].scatter(y_true_d, y_pred_d, alpha=0.6, color='gray', edgecolor='w', s=50)
axes[1, 0].plot([min(y_true_d), max(y_true_d)], [min(y_true_d), max(y_true_d)], 'k--', lw=2)
axes[1, 0].set_title(f'二段出口脱碳率 ($R^2$={r2_d:.4f})', fontsize=14, fontweight='bold')
axes[1, 0].set_xlabel('真实值 [%]', fontsize=12)
axes[1, 0].set_ylabel('预测值 [%]', fontsize=12)
axes[1, 0].grid(True, linestyle='--', alpha=0.6)

# 图4
idx_o = y_frac_cols.index('Y_yO2_out')
y_true_o = Y_frac_val_cpu[:, idx_o] * 100
y_pred_o = val_pred_frac_cpu[:, idx_o] * 100
r2_o = r2_score(y_true_o, y_pred_o)
axes[1, 1].scatter(y_true_o, y_pred_o, alpha=0.6, color='cornflowerblue', edgecolor='w', s=50)
axes[1, 1].plot([min(y_true_o), max(y_true_o)], [min(y_true_o), max(y_true_o)], 'k--', lw=2)
axes[1, 1].set_title(f'二段出口氧分率 ($R^2$={r2_o:.4f})', fontsize=14, fontweight='bold')
axes[1, 1].set_xlabel('真实值 [%]', fontsize=12)
axes[1, 1].set_ylabel('预测值 [%]', fontsize=12)
axes[1, 1].grid(True, linestyle='--', alpha=0.6)

plt.tight_layout()
plt.savefig('padsim_training_report.png', dpi=300, bbox_inches='tight')

# 保存模型权重与特征归一化器 (.pkl)
torch.save(model.state_dict(), 'padsim_dual_head_model.pth')
joblib.dump(scaler_X, 'scaler_X.pkl')
joblib.dump(scaler_Y_temp, 'scaler_Y_temp.pkl')
print("✅ 模型权重与 Scaler (.pkl) 已成功保存！")

# ==========================================
# 6. 全量数据预测与拼接导出 (全新功能)
# ==========================================
print(">>> [6/6] 正在对全量数据进行预测并计算相对误差...")

# 将全部有效工况输入模型推理
model.eval()
with torch.no_grad():
    X_all_t = torch.FloatTensor(X_scaled).to(device)
    pred_temp_scaled_all, pred_frac_all = model(X_all_t)
    
    # 移回 CPU 并对温度进行反归一化
    pred_temp_real_all = scaler_Y_temp.inverse_transform(pred_temp_scaled_all.cpu().numpy())
    pred_frac_real_all = pred_frac_all.cpu().numpy()

# 拼装真实值与预测值矩阵
Y_true_all = np.hstack((Y_temp, Y_frac))
Y_pred_all = np.hstack((pred_temp_real_all, pred_frac_real_all))
all_y_cols = y_temp_cols + y_frac_cols

# 生成新列的表头
pred_cols = ['Pred_' + col for col in all_y_cols]
err_cols = ['Err_' + col + '(%)' for col in all_y_cols]

# 计算相对误差： abs(预测-真实)/真实 * 100。分母加 1e-8 防止零除警告
relative_errors = np.abs(Y_pred_all - Y_true_all) / (np.abs(Y_true_all) + 1e-8) * 100

# 构建 DataFrame，强制使用原 df 的 index 进行对齐绑定 (完美避开 1-10000 序号重复引发的错位)
df_pred = pd.DataFrame(Y_pred_all, columns=pred_cols, index=df.index)
df_err = pd.DataFrame(relative_errors, columns=err_cols, index=df.index)

# 暴力横向拼接：原始特征(包含失败被筛掉后的) + 预测值 + 误差
df_final = pd.concat([df, df_pred, df_err], axis=1)

# 导出结果
output_csv = 'padsim_full_predictions_with_errors.csv'
df_final.to_csv(output_csv, index=False)
print(f"🎉 任务全部完成！带有预测值与误差的 CSV 已保存为: '{output_csv}'")

input("\n按下回车键退出程序...")