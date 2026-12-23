import optuna
import mph
import numpy as np
import pandas as pd
import time
import os

# =================================================================
# 1. 核心配置区
# =================================================================
MODEL_NAME = 'Regenerator9.5.mph'
LOG_FILE = 'mobo_multicase_log.csv'

# 假定的物理真值 (Ground Truth Alphas)
TRUE_ALPHAS = {
    'alpha_reac': 6.0e-3,
    'alpha_h': 1000.0,
    'w_coke': 0.0350
}

# 参数搜索边界
PBOUNDS = {
    'alpha_reac': (4.0e-3, 8.0e-3),
    'alpha_h': (500.0, 1500.0),
    'w_coke': (0.0300, 0.0400)
}

# 4 个复合操作工况 (X variables)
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
# 2. 阶段一：生成多工况“虚拟现场数据” (Ground Truth)
# =================================================================
def generate_ground_truth(client):
    model = client.load(MODEL_NAME)
    print("\n" + "="*60)
    print(">>> 阶段一：生成 4 组工况的虚拟现场数据...")
    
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
        print(f"  [Case {i+1}] O2: {res['O2_out']:.4f}M | T2_out: {res['T2_out']:.1f}℃ | T1_peak: {res['T1_peak']:.1f}℃")
    
    model.save('Regenerator9.5_temp.mph')
    return truth_data

# =================================================================
# 3. 阶段二：执行 Optuna 多目标贝叶斯标定 (MOBO)
# =================================================================
def run_mobo_multicase():
    client = mph.start()
    truth_data = generate_ground_truth(client)
    
    model = client.load('Regenerator9.5_temp.mph')
    if os.path.exists(LOG_FILE): os.remove(LOG_FILE)
    
    print("\n" + "="*60)
    print(">>> 阶段二：启动 Optuna NSGA-II 算法，寻找帕累托前沿真值...")
    print("="*60)

    def objective(trial):
        # 1. 建议参数
        alpha_reac = trial.suggest_float('alpha_reac', PBOUNDS['alpha_reac'][0], PBOUNDS['alpha_reac'][1])
        alpha_h = trial.suggest_float('alpha_h', PBOUNDS['alpha_h'][0], PBOUNDS['alpha_h'][1])
        w_coke = trial.suggest_float('w_coke', PBOUNDS['w_coke'][0], PBOUNDS['w_coke'][1])
        
        print(f"\n[Trial {trial.number}] 尝试: reac={alpha_reac:.2e}, h={alpha_h:.0f}, coke={w_coke:.4f}")
        
        model.parameter('alpha_reaction', f"{alpha_reac}[m^3/(mol*s)]")
        model.parameter('alpha_h_gs', f"{alpha_h}[W/m^3/K]")
        model.parameter('w_coke_in', f"{w_coke}")
        
        # 2. 初始化 3 个独立的累计 Loss
        loss_O2_total = 0.0
        loss_T2_total = 0.0
        loss_T1p_total = 0.0
        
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
                
                # 分别累计 3 个维度的相对平方误差
                loss_O2_total += ((s_o2 - truth_data[i]['O2_out']) / truth_data[i]['O2_out'])**2
                loss_T2_total += ((s_t2 - truth_data[i]['T2_out']) / truth_data[i]['T2_out'])**2
                loss_T1p_total += ((s_t1p - truth_data[i]['T1_peak']) / truth_data[i]['T1_peak'])**2
                
            except Exception as e:
                print(f"  -> Case {i+1} 物理发散!")
                return 1e6, 1e6, 1e6 # 严重惩罚三个目标
        
        print(f"  -> 累计误差: Loss_O2={loss_O2_total:.2e} | Loss_T2={loss_T2_total:.2e} | Loss_T1p={loss_T1p_total:.2e}")
        
        # 记录到 CSV
        log_entry = {
            'trial': trial.number, 'alpha_reac': alpha_reac, 'alpha_h': alpha_h, 'w_coke': w_coke,
            'Loss_O2': loss_O2_total, 'Loss_T2': loss_T2_total, 'Loss_T1p': loss_T1p_total
        }
        pd.DataFrame([log_entry]).to_csv(LOG_FILE, mode='a', header=not os.path.exists(LOG_FILE), index=False)
        
        # 核心：必须返回 3 个独立的误差，Optuna 将同时优化它们
        return loss_O2_total, loss_T2_total, loss_T1p_total

    # 创建一个 3目标的 Study，所有目标均为最小化
    sampler = optuna.samplers.NSGAIISampler(seed=42) # 经典的 NSGA-II 多目标遗传算法
    study = optuna.create_study(directions=["minimize", "minimize", "minimize"], sampler=sampler)
    
    # 执行 30 次评估 (每次含 4 个工况计算)
    study.optimize(objective, n_trials=30)
    
    client.disconnect()
    print("\n" + "="*60)
    print("标定测试完成！请查看生成的帕累托最优解。")

if __name__ == "__main__":
    run_mobo_multicase()