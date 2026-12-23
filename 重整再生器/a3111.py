import mph
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import os

# =================================================================
# 1. 核心配置区
# =================================================================
MODEL_NAME = 'Regenerator9.5.mph'
LOG_FILE = 'sensitivity_alpha_h_log.csv'

# 锁死的最佳参数 (来自之前 MOBO 的 Trial 6)
FIXED_REAC = 5.7278e-3
FIXED_COKE = 0.0361

# 要扫描的 alpha_h_gs 范围 (从 500 到 1500，扫 11 个点，步长 100)
ALPHA_H_SCAN = np.linspace(500, 1500, 11)

# 物理真值 (用于计算误差标准答案)
TRUE_ALPHAS = {'alpha_reac': 6.0e-3, 'alpha_h': 1000.0, 'w_coke': 0.0350}

# 4 个测试工况
CASES_X = [
    {'Q_gas': '7769[m^3/h]', 'T_gas_in': '471.3[degC]', 'T_sol_in': '452.6[degC]', 'y_O2': '0.0060'},
    {'Q_gas': '8500[m^3/h]', 'T_gas_in': '480.0[degC]', 'T_sol_in': '460.0[degC]', 'y_O2': '0.0065'},
    {'Q_gas': '7000[m^3/h]', 'T_gas_in': '460.0[degC]', 'T_sol_in': '445.0[degC]', 'y_O2': '0.0055'},
    {'Q_gas': '8000[m^3/h]', 'T_gas_in': '465.0[degC]', 'T_sol_in': '455.0[degC]', 'y_O2': '0.0058'}
]

RESULT_TAGS = {'O2_out': 'av1', 'T2_out': 'av3', 'T1_peak': 'max1'}

def extract_val(model, tag):
    try:
        val = model.java.result().numerical(tag).computeResult()[0][0]
        return float(val[0]) if hasattr(val, '__len__') else float(val)
    except:
        return np.nan

# =================================================================
# 2. 敏感度测试主函数
# =================================================================
def run_sensitivity():
    client = mph.start()
    model = client.load(MODEL_NAME)
    
    # 步骤 A：获取上帝视角的标准答案 (Ground Truth)
    print(">>> 正在提取 4 工况的标准答案...")
    model.parameter('alpha_reaction', f"{TRUE_ALPHAS['alpha_reac']}[m^3/(mol*s)]")
    model.parameter('alpha_h_gs', f"{TRUE_ALPHAS['alpha_h']}[W/m^3/K]")
    model.parameter('w_coke_in', f"{TRUE_ALPHAS['w_coke']}")
    
    truth_data = []
    for case in CASES_X:
        model.parameter('Q_gas_std', case['Q_gas'])
        model.parameter('T_gas_in1', case['T_gas_in'])
        model.parameter('T_solid_in', case['T_sol_in'])
        model.parameter('y_O2_in1', case['y_O2'])
        model.solve()
        truth_data.append({
            'O2_out': extract_val(model, RESULT_TAGS['O2_out']),
            'T2_out': extract_val(model, RESULT_TAGS['T2_out']),
            'T1_peak': extract_val(model, RESULT_TAGS['T1_peak'])
        })

    # 步骤 B：锁定另外两个变量，执行 alpha_h_gs 扫描
    print(f"\n>>> 锁定参数: reac={FIXED_REAC:.2e}, coke={FIXED_COKE}")
    print(">>> 开始扫描 alpha_h_gs (500 -> 1500) ...")
    
    model.parameter('alpha_reaction', f"{FIXED_REAC}[m^3/(mol*s)]")
    model.parameter('w_coke_in', f"{FIXED_COKE}")
    
    results = []
    if os.path.exists(LOG_FILE): os.remove(LOG_FILE)
    
    for h_val in ALPHA_H_SCAN:
        print(f" -> 测试 alpha_h_gs = {h_val:.0f} ...", end=" ")
        model.parameter('alpha_h_gs', f"{h_val}[W/m^3/K]")
        
        loss_O2, loss_T2, loss_T1p = 0.0, 0.0, 0.0
        try:
            for i, case in enumerate(CASES_X):
                model.parameter('Q_gas_std', case['Q_gas'])
                model.parameter('T_gas_in1', case['T_gas_in'])
                model.parameter('T_solid_in', case['T_sol_in'])
                model.parameter('y_O2_in1', case['y_O2'])
                model.solve()
                
                loss_O2 += ((extract_val(model, RESULT_TAGS['O2_out']) - truth_data[i]['O2_out']) / truth_data[i]['O2_out'])**2
                loss_T2 += ((extract_val(model, RESULT_TAGS['T2_out']) - truth_data[i]['T2_out']) / truth_data[i]['T2_out'])**2
                loss_T1p += ((extract_val(model, RESULT_TAGS['T1_peak']) - truth_data[i]['T1_peak']) / truth_data[i]['T1_peak'])**2
            
            sum_loss = loss_O2 + loss_T2 + loss_T1p
            print(f"完成! 总Loss = {sum_loss:.4e}")
            results.append({'alpha_h': h_val, 'Loss_O2': loss_O2, 'Loss_T2': loss_T2, 'Loss_T1p': loss_T1p, 'Sum_Loss': sum_loss})
            pd.DataFrame([results[-1]]).to_csv(LOG_FILE, mode='a', header=not os.path.exists(LOG_FILE), index=False)
            
        except Exception as e:
            print("崩溃发散!")
            
    client.disconnect()
    
    # 步骤 C：生成敏感度曲线图
    print("\n>>> 正在绘制敏感度曲线...")
    df = pd.DataFrame(results)
    
    plt.figure(figsize=(8, 6))
    plt.plot(df['alpha_h'], df['Loss_O2'], marker='o', label='Loss O2 (Concentration)')
    plt.plot(df['alpha_h'], df['Loss_T1p'], marker='s', label='Loss T1_peak (Solid Temp)')
    plt.plot(df['alpha_h'], df['Loss_T2'], marker='^', label='Loss T2 (Gas Temp)')
    plt.plot(df['alpha_h'], df['Sum_Loss'], marker='d', color='k', linewidth=2, linestyle='--', label='Sum Loss')
    
    plt.yscale('log')
    plt.xlabel(r'Heat Transfer Coefficient $\alpha_{h,gs}$ [W/m$^3$/K]', fontsize=12, fontweight='bold')
    plt.ylabel('Relative Loss (Log Scale)', fontsize=12, fontweight='bold')
    plt.title('Sensitivity Analysis of $\\alpha_{h,gs}$', fontsize=14, fontweight='bold')
    plt.grid(True, which="both", ls="--", alpha=0.5)
    plt.legend()
    plt.tight_layout()
    plt.savefig('alpha_h_sensitivity.png', dpi=300)
    print(">>> 扫描完毕！结果已保存至 sensitivity_alpha_h_log.csv 和 alpha_h_sensitivity.png")

if __name__ == "__main__":
    run_sensitivity()