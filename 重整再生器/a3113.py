import optuna
import mph
import numpy as np
import pandas as pd
import os

# =================================================================
# 1. 核心配置区
# =================================================================
MODEL_NAME = 'Regenerator9.5.mph'
LOG_FILE = 'motpe_multicase_raw_log.csv'

# 假定的上帝真理 (仅用于双胞胎测试，实战时请替换为真实化验单数据)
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

# 4 个错位操作工况 (X variables)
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
# 2. 阶段一：生成多工况真值靶点 (双胞胎测试专用)
# =================================================================
def generate_ground_truth(client):
    model = client.load(MODEL_NAME)
    print("\n" + "="*60)
    print(">>> 阶段一：计算 4 组工况的绝对真值...")
    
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
        print(f"  [Case {i+1}] 目标 -> O2: {res['O2_out']:.4f}M | T2: {res['T2_out']:.1f}℃ | T1p: {res['T1_peak']:.1f}℃")
    
    model.save('Regenerator9.5_temp.mph')
    return truth_data

# =================================================================
# 3. 阶段二：执行 MOTPE 多目标全记录标定
# =================================================================
def run_motpe_calibration():
    client = mph.start()
    
    # 1. 提取真值目标 (实战中，请把 truth_data 替换为化验单上的 4 组测量值)
    truth_data = generate_ground_truth(client)
    
    model = client.load('Regenerator9.5_temp.mph')
    if os.path.exists(LOG_FILE): os.remove(LOG_FILE)
    
    print("\n" + "="*60)
    print(">>> 阶段二：启动 MOTPE 寻优 (全数据记录模式开启)...")
    print("="*60)

    def objective(trial):
        # 抛出三个连续变量的盲猜
        alpha_reac = trial.suggest_float('alpha_reac', PBOUNDS['alpha_reac'][0], PBOUNDS['alpha_reac'][1])
        alpha_h = trial.suggest_float('alpha_h', PBOUNDS['alpha_h'][0], PBOUNDS['alpha_h'][1])
        w_coke = trial.suggest_float('w_coke', PBOUNDS['w_coke'][0], PBOUNDS['w_coke'][1])
        
        print(f"\n[Trial {trial.number}] 探索点: reac={alpha_reac:.2e}, h={alpha_h:.0f}, coke={w_coke:.4f}")
        
        model.parameter('alpha_reaction', f"{alpha_reac}[m^3/(mol*s)]")
        model.parameter('alpha_h_gs', f"{alpha_h}[W/m^3/K]")
        model.parameter('w_coke_in', f"{w_coke}")
        
        loss_O2_total, loss_T2_total, loss_T1p_total = 0.0, 0.0, 0.0
        
        # 初始化一条详尽的日志记录字典
        log_entry = {
            'trial': trial.number, 
            'alpha_reac': alpha_reac, 'alpha_h': alpha_h, 'w_coke': w_coke
        }
        
        # 遍历 4 个错位工况
        for i, case in enumerate(CASES_X):
            model.parameter('Q_gas_std', case['Q_gas'])
            model.parameter('T_gas_in1', case['T_gas_in'])
            model.parameter('T_solid_in', case['T_sol_in'])
            model.parameter('y_O2_in1', case['y_O2'])
            
            try:
                model.java.sol('sol1').clearSolution()
                model.solve()
                
                # 提取模拟值
                s_o2 = extract_val(model, RESULT_TAGS['O2_out'])
                s_t2 = extract_val(model, RESULT_TAGS['T2_out'])
                s_t1p = extract_val(model, RESULT_TAGS['T1_peak'])
                
                # ！！！核心：保存每一个工况下的原始模拟物理量！！！
                log_entry[f'c{i+1}_sim_O2'] = s_o2
                log_entry[f'c{i+1}_sim_T2'] = s_t2
                log_entry[f'c{i+1}_sim_T1p'] = s_t1p
                
                # 计算相对误差并累加
                loss_O2_total += ((s_o2 - truth_data[i]['O2_out']) / truth_data[i]['O2_out'])**2
                loss_T2_total += ((s_t2 - truth_data[i]['T2_out']) / truth_data[i]['T2_out'])**2
                loss_T1p_total += ((s_t1p - truth_data[i]['T1_peak']) / truth_data[i]['T1_peak'])**2
                
            except Exception as e:
                print(f"  -> Case {i+1} 物理发散!")
                return 1e6, 1e6, 1e6 # 如果中途发散，返回惩罚项
        
        # 将总误差也一并保存入字典
        log_entry['Loss_O2'] = loss_O2_total
        log_entry['Loss_T2'] = loss_T2_total
        log_entry['Loss_T1p'] = loss_T1p_total
        
        print(f"  -> 损失累计: Loss_O2={loss_O2_total:.2e} | Loss_T1p={loss_T1p_total:.2e}")
        
        # 写入 CSV 日志文件
        pd.DataFrame([log_entry]).to_csv(LOG_FILE, mode='a', header=not os.path.exists(LOG_FILE), index=False)
        
        return loss_O2_total, loss_T2_total, loss_T1p_total

    # =======================================================
    # 更换为 TPE 算法 (MOTPE 原生支持多目标)
    # =======================================================
    sampler = optuna.samplers.TPESampler(seed=1024) 
    study = optuna.create_study(directions=["minimize", "minimize", "minimize"], sampler=sampler)
    
    # 因为 TPE 极其高效，给定 50 次迭代，它通常能彻底扎穿谷底
    study.optimize(objective, n_trials=50)
    
    client.disconnect()
    print("\n" + "="*60)
    print("🎯 MOTPE 标定完毕！")
    print("所有原始温度、浓度数据以及误差，已完整记录至 motpe_multicase_raw_log.csv")
    print("="*60)

if __name__ == "__main__":
    run_motpe_calibration()