import optuna
import mph
import numpy as np
import pandas as pd
import os

# =================================================================
# 1. 核心配置区
# =================================================================
MODEL_NAME = 'Regenerator10.mph'
LOG_FILE = 'wallfacer_clean_tpe_100trials.csv'

TOL_Y_O2 = 0.001   # 氧气容差：0.1%
TOL_T = 0.5        # 温度容差：0.5 ℃

P_ABS = 300000.0   
R_CONST = 8.314    

TRUE_ALPHAS = {
    'alpha_reac': 6.0e-3, 
    'alpha_h': 1000.0, 
    'w_coke_factor': 1.015,
    'Q_gas_factor': 0.985,
    'y_O2_factor': 1.012
}

PBOUNDS = {
    'alpha_reac': (4.0e-3, 8.0e-3),
    'alpha_h': (800.0, 1200.0),
    'w_coke_factor': (0.98, 1.02),
    'Q_gas_factor': (0.98, 1.02),
    'y_O2_factor': (0.98, 1.02)
}

CASES_X = [
    {'Q_gas_meas': 7769, 'T_gas_in': 471.3, 'T_sol_in': 452.6, 'y_O2_meas': 0.0060, 'w_coke_meas': 0.0350},
    {'Q_gas_meas': 8500, 'T_gas_in': 480.0, 'T_sol_in': 460.0, 'y_O2_meas': 0.0065, 'w_coke_meas': 0.0360},
    {'Q_gas_meas': 7000, 'T_gas_in': 460.0, 'T_sol_in': 445.0, 'y_O2_meas': 0.0055, 'w_coke_meas': 0.0330},
    {'Q_gas_meas': 9200, 'T_gas_in': 465.0, 'T_sol_in': 440.0, 'y_O2_meas': 0.0068, 'w_coke_meas': 0.0310},
    {'Q_gas_meas': 6500, 'T_gas_in': 485.0, 'T_sol_in': 465.0, 'y_O2_meas': 0.0052, 'w_coke_meas': 0.0390},
    {'Q_gas_meas': 8000, 'T_gas_in': 475.0, 'T_sol_in': 450.0, 'y_O2_meas': 0.0059, 'w_coke_meas': 0.0340}
]

# =================================================================
# 2. 数据提取辅助函数
# =================================================================
def extract_single_val(model, tag):
    try:
        val = model.java.result().numerical(tag).computeResult()[0][0]
        return float(val[0]) if hasattr(val, '__len__') else float(val)
    except:
        return np.nan

def extract_pev_vector(model, tag):
    """提取空间多点温度向量 (兼容 3D Java Array)"""
    try:
        raw_array = model.java.result().numerical(tag).computeResult()[0][-1]
        return [float(val) for val in raw_array]
    except Exception as e:
        print(f"[警告] 提取 {tag} 失败: {e}")
        return [np.nan] * 4

# =================================================================
# 3. 阶段一：生成 6 组绝对纯净的虚拟靶点
# =================================================================
def generate_ground_truth(client):
    model = client.load(MODEL_NAME)
    print("\n" + "="*65)
    print(">>> 阶段一：生成 6 组靶点 (5参数解耦, 6目标提取, 无噪声)...")
    
    model.parameter('alpha_reaction', f"{TRUE_ALPHAS['alpha_reac']}[m^3/(mol*s)]")
    model.parameter('alpha_h_gs', f"{TRUE_ALPHAS['alpha_h']}[W/m^3/K]")
    
    truth_data = []
    for i, case in enumerate(CASES_X):
        # 实际入炉物理量 = 测量值 * 真实仪表系统误差
        actual_Q = case['Q_gas_meas'] * TRUE_ALPHAS['Q_gas_factor']
        actual_yO2 = case['y_O2_meas'] * TRUE_ALPHAS['y_O2_factor']
        actual_wcoke = case['w_coke_meas'] * TRUE_ALPHAS['w_coke_factor']
        
        model.parameter('Q_gas_std', f"{actual_Q}[m^3/h]")
        model.parameter('y_O2_in1', f"{actual_yO2}")
        model.parameter('w_coke_in', f"{actual_wcoke}")
        model.parameter('T_gas_in1', f"{case['T_gas_in']}[degC]")
        model.parameter('T_solid_in', f"{case['T_sol_in']}[degC]")
        
        model.java.sol('sol1').clearSolution()
        model.solve()
        
        s_c_o2 = extract_single_val(model, 'av1') 
        s_t2 = extract_single_val(model, 'av3')
        true_y_o2 = s_c_o2 * (R_CONST * (s_t2 + 273.15)) / P_ABS
        
        # 提取 4 个气相空间测温点 (pev1)
        s_pev = extract_pev_vector(model, 'pev1')
        
        truth_data.append({
            'y_O2_out': true_y_o2,
            'T2_out': s_t2,
            'pev_points': s_pev
        })
        
        pev_str = ", ".join([f"{v:.1f}" for v in s_pev])
        print(f"  [Case {i+1}] 目标 -> yO2:{true_y_o2:.5f} | 出口气温:{s_t2:.1f} | 内部气温:[{pev_str}]")
        
    model.save('Regenerator10_temp.mph')
    return truth_data

# =================================================================
# 4. 阶段二：终极空间约束 TPE 标定 (100 轮)
# =================================================================
def run_wallfacer_tpe():
    client = mph.start()
    truth_data = generate_ground_truth(client)
    
    model = client.load('Regenerator10_temp.mph')
    if os.path.exists(LOG_FILE): os.remove(LOG_FILE)
    
    print("\n" + "="*65)
    print(f">>> 阶段二：启动 5参数×6工况 空间约束 TPE (TOL_T={TOL_T}K)...")
    print("="*65)

    def objective(trial):
        # 算法在黑盒中盲眼摸索这 5 个参数
        a_reac = trial.suggest_float('alpha_reac', PBOUNDS['alpha_reac'][0], PBOUNDS['alpha_reac'][1])
        a_h = trial.suggest_float('alpha_h', PBOUNDS['alpha_h'][0], PBOUNDS['alpha_h'][1])
        f_coke = trial.suggest_float('w_coke_factor', PBOUNDS['w_coke_factor'][0], PBOUNDS['w_coke_factor'][1])
        f_Q = trial.suggest_float('Q_gas_factor', PBOUNDS['Q_gas_factor'][0], PBOUNDS['Q_gas_factor'][1])
        f_yO2 = trial.suggest_float('y_O2_factor', PBOUNDS['y_O2_factor'][0], PBOUNDS['y_O2_factor'][1])
        
        model.parameter('alpha_reaction', f"{a_reac}[m^3/(mol*s)]")
        model.parameter('alpha_h_gs', f"{a_h}[W/m^3/K]")
        
        total_loss = 0.0
        log_entry = {
            'trial': trial.number, 'alpha_reac': a_reac, 'alpha_h': a_h, 
            'w_coke_factor': f_coke, 'Q_gas_factor': f_Q, 'y_O2_factor': f_yO2
        }
        
        for i, case in enumerate(CASES_X):
            # 将测得值乘以探索中的误差因子送入模型
            model.parameter('Q_gas_std', f"{case['Q_gas_meas'] * f_Q}[m^3/h]")
            model.parameter('y_O2_in1', f"{case['y_O2_meas'] * f_yO2}")
            model.parameter('w_coke_in', f"{case['w_coke_meas'] * f_coke}")
            model.parameter('T_gas_in1', f"{case['T_gas_in']}[degC]")
            model.parameter('T_solid_in', f"{case['T_sol_in']}[degC]")
            
            try:
                model.java.sol('sol1').clearSolution()
                model.solve()
                
                s_c_o2 = extract_single_val(model, 'av1')
                s_t2 = extract_single_val(model, 'av3')
                s_pev = extract_pev_vector(model, 'pev1')
                
                sim_y_o2 = s_c_o2 * (R_CONST * (s_t2 + 273.15)) / P_ABS
                
                # 计算 6 个目标的残差并利用容限惩罚
                err_o2 = ((sim_y_o2 - truth_data[i]['y_O2_out']) / TOL_Y_O2)**2
                err_t2 = ((s_t2 - truth_data[i]['T2_out']) / TOL_T)**2
                
                err_pev = 0.0
                if len(s_pev) == len(truth_data[i]['pev_points']):
                    for j in range(len(s_pev)):
                        err_pev += ((s_pev[j] - truth_data[i]['pev_points'][j]) / TOL_T)**2
                
                total_loss += (err_o2 + err_t2 + err_pev)
                
            except Exception as e:
                return 1e6 # 严重发散惩罚
                
        log_entry['Total_Std_Loss'] = total_loss
        
        e_reac = abs(a_reac - TRUE_ALPHAS['alpha_reac']) / TRUE_ALPHAS['alpha_reac'] * 100
        e_h = abs(a_h - TRUE_ALPHAS['alpha_h']) / TRUE_ALPHAS['alpha_h'] * 100
        
        print(f"[Trial {trial.number:03d}] Loss: {total_loss:8.3f} | 物理误差: reac {e_reac:4.1f}%, h {e_h:4.1f}%")
        
        pd.DataFrame([log_entry]).to_csv(LOG_FILE, mode='a', header=not os.path.exists(LOG_FILE), index=False)
        return total_loss

    sampler = optuna.samplers.TPESampler(seed=2026, multivariate=True) 
    study = optuna.create_study(direction="minimize", sampler=sampler)
    study.optimize(objective, n_trials=100)
    
    client.disconnect()
    
    print("\n" + "="*65)
    print("🎯 100轮 '破壁'标定完毕！")
    print("日志已保存至 " + LOG_FILE)
    print("请检查CSV，感受补偿对角线被彻底撕裂的快感！")
    print("="*65)

if __name__ == "__main__":
    run_wallfacer_tpe()