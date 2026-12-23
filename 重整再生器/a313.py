import optuna
import mph
import numpy as np
import pandas as pd
import os

# =================================================================
# 1. 核心配置区
# =================================================================
MODEL_NAME = 'Regenerator9.5.mph'
LOG_FILE = 'motpe_standardized_log.csv'

# 【工程级标准化权重】：用期望容差统一几何量纲
TOL_O2 = 0.01  # 氧气容差：1 %
TOL_T = 2.0    # 温度容差：2.0 ℃

# 物理真值（双胞胎靶点）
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
# 2. 提取 4 工况靶点数据
# =================================================================
def generate_ground_truth(client):
    model = client.load(MODEL_NAME)
    print("\n" + "="*60)
    print(">>> 阶段一：生成 4 工况虚拟真值靶点...")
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
        print(f"  [Case {i+1}] 目标 -> O2:{res['O2_out']:.4f} | T2:{res['T2_out']:.1f} | T1p:{res['T1_peak']:.1f}")
    model.save('Regenerator9.5_temp.mph')
    return truth_data

# =================================================================
# 3. 执行标准化 MOTPE 算法
# =================================================================
def run_standardized_motpe():
    client = mph.start()
    truth_data = generate_ground_truth(client)
    
    model = client.load('Regenerator9.5_temp.mph')
    if os.path.exists(LOG_FILE): os.remove(LOG_FILE)
    
    print("\n" + "="*60)
    print(">>> 阶段二：启动 标准化多目标 TPE (Standardized MOTPE)...")
    print("="*60)

    def objective(trial):
        alpha_reac = trial.suggest_float('alpha_reac', PBOUNDS['alpha_reac'][0], PBOUNDS['alpha_reac'][1])
        alpha_h = trial.suggest_float('alpha_h', PBOUNDS['alpha_h'][0], PBOUNDS['alpha_h'][1])
        w_coke = trial.suggest_float('w_coke', PBOUNDS['w_coke'][0], PBOUNDS['w_coke'][1])
        
        print(f"\n[Trial {trial.number}] 探索点: reac={alpha_reac:.2e}, h={alpha_h:.0f}, coke={w_coke:.4f}")
        
        model.parameter('alpha_reaction', f"{alpha_reac}[m^3/(mol*s)]")
        model.parameter('alpha_h_gs', f"{alpha_h}[W/m^3/K]")
        model.parameter('w_coke_in', f"{w_coke}")
        
        # 初始化 3 个独立且标准化的 Loss
        loss_O2_std, loss_T2_std, loss_T1p_std = 0.0, 0.0, 0.0
        
        log_entry = {
            'trial': trial.number, 
            'alpha_reac': alpha_reac, 'alpha_h': alpha_h, 'w_coke': w_coke
        }
        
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
                
                # 记录原始模拟数据
                log_entry[f'c{i+1}_sim_O2'] = s_o2
                log_entry[f'c{i+1}_sim_T2'] = s_t2
                log_entry[f'c{i+1}_sim_T1p'] = s_t1p
                
                # ！！！核心重构：基于物理容差的多目标标准化！！！
                # 计算偏离了多少个“允许误差倍数”的平方
                loss_O2_std += ((s_o2 - truth_data[i]['O2_out']) / TOL_O2)**2
                loss_T2_std += ((s_t2 - truth_data[i]['T2_out']) / TOL_T)**2
                loss_T1p_std += ((s_t1p - truth_data[i]['T1_peak']) / TOL_T)**2
                
            except Exception as e:
                print(f"  -> Case {i+1} 发散!")
                return 1e6, 1e6, 1e6 # 惩罚项也保持等价的三维尺度
        
        log_entry['Loss_O2_std'] = loss_O2_std
        log_entry['Loss_T2_std'] = loss_T2_std
        log_entry['Loss_T1p_std'] = loss_T1p_std
        
        print(f"  -> 标准化残差: O2={loss_O2_std:.2f} | T2={loss_T2_std:.2f} | T1p={loss_T1p_std:.2f}")
        
        pd.DataFrame([log_entry]).to_csv(LOG_FILE, mode='a', header=not os.path.exists(LOG_FILE), index=False)
        
        # 将标准化的三个残差独立抛给 Optuna 去寻找帕累托前沿
        return loss_O2_std, loss_T2_std, loss_T1p_std

    # 使用多目标 TPE
    sampler = optuna.samplers.TPESampler(seed=1024) 
    study = optuna.create_study(directions=["minimize", "minimize", "minimize"], sampler=sampler)
    
    # 因为多目标的探索面更广，建议给予 30 次迭代
    study.optimize(objective, n_trials=30)
    
    client.disconnect()
    print("\n" + "="*60)
    print("🎯 标准化 MOTPE 标定完毕！")
    print("所有原始数据以及【等价标准化残差】已完整记录至 motpe_standardized_log.csv")
    print("="*60)

if __name__ == "__main__":
    run_standardized_motpe()