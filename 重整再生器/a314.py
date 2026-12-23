import optuna
import mph
import numpy as np
import pandas as pd
import os

# =================================================================
# 1. 核心配置区
# =================================================================
MODEL_NAME = 'Regenerator9.5.mph'
LOG_FILE = 'motpe_decoupled_factor_log.csv'

# 【工程级标准化权重】：回归仪表原生量纲！
TOL_Y_O2 = 0.001   # 氧分析仪绝对容差：0.1 vol% (摩尔分数 0.001)
TOL_T = 0.3        # 热电偶绝对容差：2.0 ℃
P_ABS = 300000.0   # 假设反应器绝对压力 300 kPa (用于浓度与摩尔分数转换)
R_CONST = 8.314    # 理想气体常数

# 【真实标定靶点】：w_coke 退化为 factor (假设化验单有 5% 的系统性偏低，真值为 1.05)
TRUE_ALPHAS = {'alpha_reac': 6.0e-3, 'alpha_h': 1000.0, 'w_coke_factor': 1.05}

# 贝叶斯搜索边界
PBOUNDS = {
    'alpha_reac': (4.0e-3, 8.0e-3),
    'alpha_h': (500.0, 1500.0),
    'w_coke_factor': (0.80, 1.20)  # 允许化验单存在 ±20% 的系统偏差
}

# 4 个真实波动的独立操作工况 (新增化验单给出的波动碳含量 w_coke_measured)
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
# 2. 提取 4 工况靶点数据 (带原生量纲反算)
# =================================================================
def generate_ground_truth(client):
    model = client.load(MODEL_NAME)
    print("\n" + "="*60)
    print(">>> 阶段一：生成 4 工况虚拟真值靶点 (基于解耦 Factor)...")
    
    model.parameter('alpha_reaction', f"{TRUE_ALPHAS['alpha_reac']}[m^3/(mol*s)]")
    model.parameter('alpha_h_gs', f"{TRUE_ALPHAS['alpha_h']}[W/m^3/K]")
    
    truth_data = []
    for i, case in enumerate(CASES_X):
        model.parameter('Q_gas_std', case['Q_gas'])
        model.parameter('T_gas_in1', case['T_gas_in'])
        model.parameter('T_solid_in', case['T_sol_in'])
        model.parameter('y_O2_in1', case['y_O2'])
        
        # 【模型计算核心】：实际入炉碳 = 测定值 * 系统偏差系数
        actual_w_coke = case['w_coke_measured'] * TRUE_ALPHAS['w_coke_factor']
        model.parameter('w_coke_in', f"{actual_w_coke}")
        
        model.java.sol('sol1').clearSolution()
        model.solve()
        
        # 提取数据
        s_c_o2 = extract_val(model, RESULT_TAGS['O2_out']) # 这里出来的是浓度 mol/m^3
        s_t2 = extract_val(model, RESULT_TAGS['T2_out'])
        s_t1p = extract_val(model, RESULT_TAGS['T1_peak'])
        
        # 【物理逆运算】：将浓度 mol/m^3 转换为摩尔分数 y_O2
        true_y_o2 = s_c_o2 * (R_CONST * (s_t2 + 273.15)) / P_ABS
        
        truth_data.append({
            'y_O2_out': true_y_o2,
            'T2_out': s_t2,
            'T1_peak': s_t1p
        })
        print(f"  [Case {i+1}] 目标 -> y_O2:{true_y_o2:.5f} | T2:{s_t2:.1f} | T1p:{s_t1p:.1f} (入炉含碳:{actual_w_coke:.5f})")
        
    model.save('Regenerator9.5_temp.mph')
    return truth_data

# =================================================================
# 3. 执行标准化 MOTPE 算法 (因子解耦版)
# =================================================================
def run_decoupled_motpe():
    client = mph.start()
    truth_data = generate_ground_truth(client)
    
    model = client.load('Regenerator9.5_temp.mph')
    if os.path.exists(LOG_FILE): os.remove(LOG_FILE)
    
    print("\n" + "="*60)
    print(">>> 阶段二：启动 因子解耦版 MOTPE...")
    print("="*60)

    def objective(trial):
        alpha_reac = trial.suggest_float('alpha_reac', PBOUNDS['alpha_reac'][0], PBOUNDS['alpha_reac'][1])
        alpha_h = trial.suggest_float('alpha_h', PBOUNDS['alpha_h'][0], PBOUNDS['alpha_h'][1])
        w_factor = trial.suggest_float('w_coke_factor', PBOUNDS['w_coke_factor'][0], PBOUNDS['w_coke_factor'][1])
        
        print(f"\n[Trial {trial.number}] 探索点: reac={alpha_reac:.2e}, h={alpha_h:.0f}, factor={w_factor:.4f}")
        
        model.parameter('alpha_reaction', f"{alpha_reac}[m^3/(mol*s)]")
        model.parameter('alpha_h_gs', f"{alpha_h}[W/m^3/K]")
        
        loss_O2_std, loss_T2_std, loss_T1p_std = 0.0, 0.0, 0.0
        log_entry = {'trial': trial.number, 'alpha_reac': alpha_reac, 'alpha_h': alpha_h, 'w_coke_factor': w_factor}
        
        for i, case in enumerate(CASES_X):
            model.parameter('Q_gas_std', case['Q_gas'])
            model.parameter('T_gas_in1', case['T_gas_in'])
            model.parameter('T_solid_in', case['T_sol_in'])
            model.parameter('y_O2_in1', case['y_O2'])
            
            # 【应用解耦】：用当前探索的 factor 乘以该工况的测定值
            model.parameter('w_coke_in', f"{case['w_coke_measured'] * w_factor}")
            
            try:
                model.java.sol('sol1').clearSolution()
                model.solve()
                
                s_c_o2 = extract_val(model, RESULT_TAGS['O2_out'])
                s_t2 = extract_val(model, RESULT_TAGS['T2_out'])
                s_t1p = extract_val(model, RESULT_TAGS['T1_peak'])
                
                # 逆算为 y_O2 摩尔分数
                sim_y_o2 = s_c_o2 * (R_CONST * (s_t2 + 273.15)) / P_ABS
                
                # 记录原始模拟数据
                log_entry[f'c{i+1}_sim_yO2'] = sim_y_o2
                log_entry[f'c{i+1}_sim_T2'] = s_t2
                log_entry[f'c{i+1}_sim_T1p'] = s_t1p
                
                # 计算“偏离了多少个允许误差倍数”
                loss_O2_std += ((sim_y_o2 - truth_data[i]['y_O2_out']) / TOL_Y_O2)**2
                loss_T2_std += ((s_t2 - truth_data[i]['T2_out']) / TOL_T)**2
                loss_T1p_std += ((s_t1p - truth_data[i]['T1_peak']) / TOL_T)**2
                
            except Exception as e:
                return 1e6, 1e6, 1e6 
        
        log_entry['Loss_O2_std'] = loss_O2_std
        log_entry['Loss_T2_std'] = loss_T2_std
        log_entry['Loss_T1p_std'] = loss_T1p_std
        
        print(f"  -> 标准化残差: O2={loss_O2_std:.2f} | T2={loss_T2_std:.2f} | T1p={loss_T1p_std:.2f}")
        pd.DataFrame([log_entry]).to_csv(LOG_FILE, mode='a', header=not os.path.exists(LOG_FILE), index=False)
        
        return loss_O2_std, loss_T2_std, loss_T1p_std

    sampler = optuna.samplers.TPESampler(seed=42) 
    study = optuna.create_study(directions=["minimize", "minimize", "minimize"], sampler=sampler)
    
    # 30 次迭代
    study.optimize(objective, n_trials=50)
    
    client.disconnect()
    print("\n" + "="*60)
    print("🎯 解耦版 MOTPE 标定完毕！结果已记录至 motpe_decoupled_factor_log.csv")
    print("="*60)

if __name__ == "__main__":
    run_decoupled_motpe()