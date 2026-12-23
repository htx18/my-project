import optuna
import mph
import numpy as np
import pandas as pd
import os

# =================================================================
# 1. 核心配置区
# =================================================================
MODEL_NAME = 'Regenerator9.5.mph'
LOG_FILE = 'decoupled_single_tpe_50trials.csv'

# 【工程级精细标尺】
TOL_Y_O2 = 0.001   # 氧分析仪绝对容差：0.1 vol%
TOL_T = 0.3        # 温度容差：放宽至 0.3 ℃ (防止过度敏感导致的震荡)

P_ABS = 300000.0   # 假设反应器绝对压力 300 kPa
R_CONST = 8.314    # 理想气体常数

# 物理真值（3 个 Alpha，其中 w_coke_factor 为化验单系统偏差系数）
TRUE_ALPHAS = {'alpha_reac': 6.0e-3, 'alpha_h': 1000.0, 'w_coke_factor': 1.05}

# 贝叶斯搜索边界
PBOUNDS = {
    'alpha_reac': (4.0e-3, 8.0e-3),
    'alpha_h': (500.0, 1500.0),
    'w_coke_factor': (0.80, 1.20)
}

# 4 组操作工况 (每组包含 5 个独立的 X 变量)
CASES_X = [
    {'Q_gas': '7769[m^3/h]', 'T_gas_in': '471.3[degC]', 'T_sol_in': '452.6[degC]', 'y_O2': '0.0060', 'w_coke_measured': 0.0340},
    {'Q_gas': '8500[m^3/h]', 'T_gas_in': '480.0[degC]', 'T_sol_in': '460.0[degC]', 'y_O2': '0.0065', 'w_coke_measured': 0.0360},
    {'Q_gas': '7000[m^3/h]', 'T_gas_in': '460.0[degC]', 'T_sol_in': '445.0[degC]', 'y_O2': '0.0055', 'w_coke_measured': 0.0330},
    {'Q_gas': '8000[m^3/h]', 'T_gas_in': '465.0[degC]', 'T_sol_in': '455.0[degC]', 'y_O2': '0.0058', 'w_coke_measured': 0.0350}
]

RESULT_TAGS = {'O2_out': 'av1', 'T2_out': 'av3', 'T1_peak': 'max1'}

def extract_val(model, tag):
    try:
        val = model.java.result().numerical(tag).computeResult()[0][0]
        return float(val[0]) if hasattr(val, '__len__') else float(val)
    except:
        return np.nan

# =================================================================
# 2. 生成 4 组虚拟现场数据 (无噪声，纯净解耦)
# =================================================================
def generate_ground_truth(client):
    model = client.load(MODEL_NAME)
    print("\n" + "="*60)
    print(">>> 阶段一：生成 4 组工况的虚拟真值靶点 (解耦架构，无噪声)...")
    
    model.parameter('alpha_reaction', f"{TRUE_ALPHAS['alpha_reac']}[m^3/(mol*s)]")
    model.parameter('alpha_h_gs', f"{TRUE_ALPHAS['alpha_h']}[W/m^3/K]")
    
    truth_data = []
    for i, case in enumerate(CASES_X):
        model.parameter('Q_gas_std', case['Q_gas'])
        model.parameter('T_gas_in1', case['T_gas_in'])
        model.parameter('T_solid_in', case['T_sol_in'])
        model.parameter('y_O2_in1', case['y_O2'])
        
        # 实际入炉含碳量 = 化验单测量值(X) * 系统偏差系数(Alpha)
        actual_w_coke = case['w_coke_measured'] * TRUE_ALPHAS['w_coke_factor']
        model.parameter('w_coke_in', f"{actual_w_coke}")
        
        model.java.sol('sol1').clearSolution()
        model.solve()
        
        s_c_o2 = extract_val(model, RESULT_TAGS['O2_out']) # mol/m^3
        s_t2 = extract_val(model, RESULT_TAGS['T2_out'])
        s_t1p = extract_val(model, RESULT_TAGS['T1_peak'])
        
        # 状态方程逆算回原生的无量纲摩尔分数 y_O2
        true_y_o2 = s_c_o2 * (R_CONST * (s_t2 + 273.15)) / P_ABS
        
        truth_data.append({'y_O2_out': true_y_o2, 'T2_out': s_t2, 'T1_peak': s_t1p})
        print(f"  [Case {i+1}] 目标 -> y_O2:{true_y_o2:.5f} | T2:{s_t2:.1f} | T1p:{s_t1p:.1f}")
        
    model.save('Regenerator9.5_temp.mph')
    return truth_data

# =================================================================
# 3. 执行单目标多变量 TPE 寻优 (50 轮)
# =================================================================
def run_decoupled_single_tpe():
    client = mph.start()
    truth_data = generate_ground_truth(client)
    
    model = client.load('Regenerator9.5_temp.mph')
    if os.path.exists(LOG_FILE): os.remove(LOG_FILE)
    
    print("\n" + "="*60)
    print(f">>> 阶段二：启动高精度单目标 TPE 标定 (TOL_T={TOL_T}K)...")
    print("="*60)

    def objective(trial):
        # 探索 3 个标定参数 (Alphas)
        alpha_reac = trial.suggest_float('alpha_reac', PBOUNDS['alpha_reac'][0], PBOUNDS['alpha_reac'][1])
        alpha_h = trial.suggest_float('alpha_h', PBOUNDS['alpha_h'][0], PBOUNDS['alpha_h'][1])
        w_factor = trial.suggest_float('w_coke_factor', PBOUNDS['w_coke_factor'][0], PBOUNDS['w_coke_factor'][1])
        
        model.parameter('alpha_reaction', f"{alpha_reac}[m^3/(mol*s)]")
        model.parameter('alpha_h_gs', f"{alpha_h}[W/m^3/K]")
        
        total_loss = 0.0
        log_entry = {'trial': trial.number, 'alpha_reac': alpha_reac, 'alpha_h': alpha_h, 'w_coke_factor': w_factor}
        
        for i, case in enumerate(CASES_X):
            # 植入 5 个外部条件 (Xs)
            model.parameter('Q_gas_std', case['Q_gas'])
            model.parameter('T_gas_in1', case['T_gas_in'])
            model.parameter('T_solid_in', case['T_sol_in'])
            model.parameter('y_O2_in1', case['y_O2'])
            
            # 【应用解耦逻辑】：测量值 * 探索中的 factor
            model.parameter('w_coke_in', f"{case['w_coke_measured'] * w_factor}")
            
            try:
                model.java.sol('sol1').clearSolution()
                model.solve()
                
                s_c_o2 = extract_val(model, RESULT_TAGS['O2_out'])
                s_t2 = extract_val(model, RESULT_TAGS['T2_out'])
                s_t1p = extract_val(model, RESULT_TAGS['T1_peak'])
                
                # 浓度逆算为摩尔分数
                sim_y_o2 = s_c_o2 * (R_CONST * (s_t2 + 273.15)) / P_ABS
                
                log_entry[f'c{i+1}_sim_yO2'] = sim_y_o2
                log_entry[f'c{i+1}_sim_T2'] = s_t2
                log_entry[f'c{i+1}_sim_T1p'] = s_t1p
                
                # 【统一尺度】：用严苛的容差分母进行标准化并求平方和
                err_o2 = ((sim_y_o2 - truth_data[i]['y_O2_out']) / TOL_Y_O2)**2
                err_t2 = ((s_t2 - truth_data[i]['T2_out']) / TOL_T)**2
                err_t1p = ((s_t1p - truth_data[i]['T1_peak']) / TOL_T)**2
                
                total_loss += (err_o2 + err_t2 + err_t1p)
                
            except Exception as e:
                return 1e6 # 如果物理发散，给予严重惩罚
                
        log_entry['Total_Std_Loss'] = total_loss
        
        # 实时计算物理误差百分比，方便控制台观察
        err_reac_pct = abs(alpha_reac - TRUE_ALPHAS['alpha_reac']) / TRUE_ALPHAS['alpha_reac'] * 100
        err_h_pct = abs(alpha_h - TRUE_ALPHAS['alpha_h']) / TRUE_ALPHAS['alpha_h'] * 100
        err_fac_pct = abs(w_factor - TRUE_ALPHAS['w_coke_factor']) / TRUE_ALPHAS['w_coke_factor'] * 100
        
        print(f"[Trial {trial.number:02d}] Loss: {total_loss:.4e} | 误差 -> reac:{err_reac_pct:.2f}%, h:{err_h_pct:.2f}%, factor:{err_fac_pct:.2f}%")
        
        pd.DataFrame([log_entry]).to_csv(LOG_FILE, mode='a', header=not os.path.exists(LOG_FILE), index=False)
        return total_loss

    # 启用多元相关性感知 (multivariate=True)，大幅提高深谷底部的收敛效率
    sampler = optuna.samplers.TPESampler(seed=2026, multivariate=True) 
    study = optuna.create_study(direction="minimize", sampler=sampler)
    
    # 50 轮精准突击
    study.optimize(objective, n_trials=50)
    
    client.disconnect()
    
    best = study.best_params
    print("\n" + "="*60)
    print("🎯 50轮 解耦版单目标标定完毕！")
    print(f"最佳 Loss: {study.best_value:.4e}")
    print(f"alpha_reac    : {best['alpha_reac']:.5e} (目标: 6.0e-3)")
    print(f"alpha_h_gs    : {best['alpha_h']:.2f} (目标: 1000.0)")
    print(f"w_coke_factor : {best['w_coke_factor']:.4f} (目标: 1.05)")
    print("日志已保存至 decoupled_single_tpe_50trials.csv")
    print("="*60)

if __name__ == "__main__":
    run_decoupled_single_tpe()