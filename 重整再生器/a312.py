import optuna
import mph
import numpy as np
import pandas as pd
import os

# =================================================================
# 1. 核心配置区
# =================================================================
MODEL_NAME = 'Regenerator9.5.mph'
LOG_FILE = 'fast_weighted_tpe_log.csv'

# 【核心修正】：用“期望精度”代替真实的“仪表容限”，强制对齐量纲！
# 我们期望的绝对误差界限：氧气 0.01 mol/m^3，温度 2.0 ℃
TOL_O2 = 0.01  
TOL_T = 2.0    

TRUE_ALPHAS = {'alpha_reac': 6.0e-3, 'alpha_h': 1000.0, 'w_coke': 0.0350}

PBOUNDS = {
    'alpha_reac': (4.0e-3, 8.0e-3),
    'alpha_h': (500.0, 1500.0),
    'w_coke': (0.0300, 0.0400)
}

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
# 2. 阶段一：生成 4 工况靶点数据 (同前)
# =================================================================
def generate_ground_truth(client):
    model = client.load(MODEL_NAME)
    print("\n" + "="*50)
    print(">>> 生成虚拟真值 (Ground Truth)...")
    model.parameter('alpha_reaction', f"{TRUE_ALPHAS['alpha_reac']}[m^3/(mol*s)]")
    model.parameter('alpha_h_gs', f"{TRUE_ALPHAS['alpha_h']}[W/m^3/K]")
    model.parameter('w_coke_in', f"{TRUE_ALPHAS['w_coke']}")
    
    truth_data = []
    for i, case in enumerate(CASES_X):
        model.parameter('Q_gas_std', case['Q_gas'])
        model.parameter('T_gas_in1', case['T_gas_in'])
        model.parameter('T_solid_in', case['T_sol_in'])
        model.parameter('y_O2_in1', case['y_O2'])
        model.java.sol('sol1').clearSolution()
        model.solve()
        res = {
            'O2_out': extract_val(model, RESULT_TAGS['O2_out']),
            'T2_out': extract_val(model, RESULT_TAGS['T2_out']),
            'T1_peak': extract_val(model, RESULT_TAGS['T1_peak'])
        }
        truth_data.append(res)
    model.save('Regenerator9.5_temp.mph')
    return truth_data

# =================================================================
# 3. 阶段二：执行 Optuna 单目标 TPE 极速寻优
# =================================================================
def run_fast_weighted_tpe():
    client = mph.start()
    truth_data = generate_ground_truth(client)
    
    model = client.load('Regenerator9.5_temp.mph')
    if os.path.exists(LOG_FILE): os.remove(LOG_FILE)
    
    print("\n" + "="*50)
    print(">>> 启动科学加权 单目标 TPE 极速标定...")
    print("="*50)

    def objective(trial):
        alpha_reac = trial.suggest_float('alpha_reac', PBOUNDS['alpha_reac'][0], PBOUNDS['alpha_reac'][1])
        alpha_h = trial.suggest_float('alpha_h', PBOUNDS['alpha_h'][0], PBOUNDS['alpha_h'][1])
        w_coke = trial.suggest_float('w_coke', PBOUNDS['w_coke'][0], PBOUNDS['w_coke'][1])
        
        model.parameter('alpha_reaction', f"{alpha_reac}[m^3/(mol*s)]")
        model.parameter('alpha_h_gs', f"{alpha_h}[W/m^3/K]")
        model.parameter('w_coke_in', f"{w_coke}")
        
        total_weighted_loss = 0.0
        
        for i, case in enumerate(CASES_X):
            model.parameter('Q_gas_std', case['Q_gas'])
            model.parameter('T_gas_in1', case['T_gas_in'])
            model.parameter('T_solid_in', case['T_sol_in'])
            model.parameter('y_O2_in1', case['y_O2'])
            
            try:
                model.java.sol('sol1').clearSolution()
                model.solve()
                
                s_o2 = extract_val(model, RESULT_TAGS['O2_out'])
                s_t2 = extract_val(model, RESULT_TAGS['T2_out'])
                s_t1p = extract_val(model, RESULT_TAGS['T1_peak'])
                
                # 【核心逻辑重构】：基于期望容差计算惩罚倍数平方
                err_o2 = ((s_o2 - truth_data[i]['O2_out']) / TOL_O2)**2
                err_t2 = ((s_t2 - truth_data[i]['T2_out']) / TOL_T)**2
                err_t1p = ((s_t1p - truth_data[i]['T1_peak']) / TOL_T)**2
                
                total_weighted_loss += (err_o2 + err_t2 + err_t1p)
                
            except Exception as e:
                return 1e6 # 物理发散惩罚
        
        print(f"[Trial {trial.number}] Total Loss={total_weighted_loss:.2f} | reac={alpha_reac:.2e}, h={alpha_h:.0f}, coke={w_coke:.4f}")
        
        # 记录日志
        log_entry = {
            'trial': trial.number, 'alpha_reac': alpha_reac, 'alpha_h': alpha_h, 'w_coke': w_coke,
            'Total_Weighted_Loss': total_weighted_loss
        }
        pd.DataFrame([log_entry]).to_csv(LOG_FILE, mode='a', header=not os.path.exists(LOG_FILE), index=False)
        
        return total_weighted_loss

    # 使用 TPE 算法，单目标极速寻优
    sampler = optuna.samplers.TPESampler(seed=42)
    study = optuna.create_study(direction="minimize", sampler=sampler)
    
    # 时间紧急，只给 25 次迭代！TPE 通常能在 20 次左右找到极佳解。
    study.optimize(objective, n_trials=25)
    
    client.disconnect()
    
    print("\n" + "="*50)
    print("🎯 极速标定完成！")
    print("【上帝真值】: reac=6.00e-3, h=1000, coke=0.0350")
    print(f"【找回参数】: reac={study.best_params['alpha_reac']:.2e}, "
          f"h={study.best_params['alpha_h']:.0f}, "
          f"coke={study.best_params['w_coke']:.4f}")
    print("="*50)

if __name__ == "__main__":
    run_fast_weighted_tpe()