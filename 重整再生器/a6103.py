import os
import pandas as pd
import numpy as np
import torch
import torch.nn as nn
import joblib

# =================================================================
# 0. 环境初始化配置
# =================================================================
# 将工作目录切换到当前脚本所在文件夹
os.chdir(os.path.dirname(os.path.abspath(__file__)))

DATA_FILE = 'padsim_dataset_10params_2D_20000.csv'
WEIGHTS_FILE = 'padsim_dual_head_model.pth'
SCALER_X_FILE = 'scaler_X.pkl'
SCALER_Y_TEMP_FILE = 'scaler_Y_temp.pkl'
OUTPUT_CSV = 'padsim_full_predictions_with_errors.csv'

# ==========================================
# 1. 重新定义完全一致的神经网络架构
# ==========================================
print(">>> [1/4] 正在重构 Dual-Head MLP 网络架构...")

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
# 2. 读取数据与还原特征列
# ==========================================
# 2. 读取数据与还原特征列
print(f">>> [2/4] 正在读取数据集: {DATA_FILE} ...")
df = pd.read_csv(DATA_FILE)

# 【强制修复】：确保所有列都转换为数值类型，无法转换的变为 NaN
# 这一步能彻底扫除“字符串干扰”
for col in df.columns:
    if col != 'Status': # Status 列是字符串，不要转换它
        df[col] = pd.to_numeric(df[col], errors='coerce')

# 排除发散失败的行
df = df[df['Status'] == 'Success'].copy()
print(f"有效数据量: {len(df)} 组")

# 重建严格一致的特征列顺序
x_cols = ['X_alpha_reac', 'X_alpha_h_gs', 'X_E_a', 'X_Q_gas_in', 'X_T_gas_in', 
          'X_T_sol_in', 'X_T_bed2_in', 'X_y_O2_in', 'X_w_coke_in', 'X_M_cat']
y_temp_cols = ['Y_Tgas_out', 'Y_Tsol_out', 'Y_Tgas_stage1', 'Y_Tsol_stage1']
probe_cols = [col for col in df.columns if col.startswith('Y_Probe_')]
y_temp_cols.extend(probe_cols)
y_frac_cols = ['Decoke_Rate_Stage1', 'Decoke_Rate_Total', 'Y_yO2_out', 'Y_yO2_stage1', 'Y_yO2_stage2_in']

X_raw = df[x_cols].values
Y_temp_raw = df[y_temp_cols].values
Y_frac_raw = df[y_frac_cols].values

# ==========================================
# 3. 加载记忆 (Scaler 与 模型权重)
# ==========================================
print(">>> [3/4] 正在加载 Scaler 与 模型权重 (.pkl & .pth) ...")
try:
    scaler_X = joblib.load(SCALER_X_FILE)
    scaler_Y_temp = joblib.load(SCALER_Y_TEMP_FILE)
except FileNotFoundError as e:
    print(f"❌ 错误: 找不到必要的 .pkl 文件！请确认文件是否存在。\n({e})")
    input("\n按下回车键退出程序...")
    exit()

model = DualHeadMLP(input_dim=len(x_cols), temp_dim=len(y_temp_cols), frac_dim=len(y_frac_cols))
try:
    model.load_state_dict(torch.load(WEIGHTS_FILE, map_location='cpu'))
except Exception as e:
    print(f"❌ 错误: 无法加载 .pth 模型权重！请确认文件是否匹配。\n({e})")
    input("\n按下回车键退出程序...")
    exit()

model.eval()

# ==========================================
# 4. 全量数据预测与误差拼接
# ==========================================
print(">>> [4/4] 正在执行全量推理并计算相对误差...")

with torch.no_grad():
    # 1. 缩放输入并转为张量
    X_scaled = scaler_X.transform(X_raw)
    X_tensor = torch.FloatTensor(X_scaled)
    
    # 2. 神经网络前向传播
    pred_temp_scaled, pred_frac = model(X_tensor)
    
    # 3. 数据反归一化并提取到 CPU
    pred_temp_real = scaler_Y_temp.inverse_transform(pred_temp_scaled.numpy())
    pred_frac_real = pred_frac.numpy()

# 4. 拼装真实值与预测值矩阵
Y_true_all = np.hstack((Y_temp_raw, Y_frac_raw))
Y_pred_all = np.hstack((pred_temp_real, pred_frac_real))
all_y_cols = y_temp_cols + y_frac_cols

# 5. 生成新列的表头
pred_cols = ['Pred_' + col for col in all_y_cols]
err_cols = ['Err_' + col + '(%)' for col in all_y_cols]

# 6. 计算相对误差： abs(预测-真实)/真实 * 100
relative_errors = np.abs(Y_pred_all - Y_true_all) / (np.abs(Y_true_all) + 1e-8) * 100

# 7. 构建 DataFrame，强制使用原 df 的 index 进行对齐绑定
df_pred = pd.DataFrame(Y_pred_all, columns=pred_cols, index=df.index)
df_err = pd.DataFrame(relative_errors, columns=err_cols, index=df.index)

# 8. 暴力横向拼接：原始特征(包含失败被筛掉后的) + 预测值 + 误差
df_final = pd.concat([df, df_pred, df_err], axis=1)

# 9. 导出结果
df_final.to_csv(OUTPUT_CSV, index=False)

print("\n" + "="*60)
print(f"🎉 抢救成功！\n全量 20000 组数据的预测值与误差已精准拼接。")
print(f"输出文件: {OUTPUT_CSV}")
print("="*60)

# 防止脚本执行完毕后命令行窗口直接闪退关闭
input("\n按下回车键退出程序...")