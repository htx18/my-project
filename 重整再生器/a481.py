import optuna
import mph
import numpy as np
import pandas as pd
import os

# =================================================================
# 1. 核心配置区
# =================================================================
MODEL_NAME = 'Regenerator10.mph'
LOG_FILE = 'robustness_EIV_noisy_100trials.csv'

# 【工业级容差标尺】(吴老师建议的 0.5K 心理预期)
TOL_Y_O2 = 0.001
TOL_T = 0.5        

P_ABS = 300000.0   
R_CONST = 8.314    

# 【物理真值】(包含 2% 以内的系统偏差)
TRUE_ALPHAS = {
    'alpha_reac': 6.0e-3, 
    'alpha_h': 1000.0, 
    'w_coke_factor': 1.015,
    'Q_gas_factor': 0.985,
    'y_O2_factor': 1.012
}

PBOUNDS = {
    'alpha_reac': (4.0e-3, 8.0e-3),
    'alpha_h': (500.0, 1500.0),
    'w_coke_factor': (0.98, 1.02),
    'Q_gas_factor': (0.98, 1.02),
    'y_O2_factor': (0.98, 1.02)
}

# 6 组基础操作工况 (理想的基准 DCS 均值)
CASES_X_BASE = [
    {'Q_gas_meas': 7769, 'T_gas_in': 471.3, 'T_sol_in': 452.6, 'y_O2_meas': 0.0060, 'w_coke_meas': 0.0340},
    {'Q_gas_meas': 8500, 'T_gas_in': 480.0, 'T_sol_in': 460.0, 'y_O2_meas': 0.0065, 'w_coke_meas': 0.0360},
    {'Q_gas_meas': 7000, 'T_gas_in': 460.0, 'T_sol_in': 445.0, 'y_O2_meas': 0.0055, 'w_coke_meas': 0.0330},
    {'Q_gas_meas': 7200, 'T_gas_in': 485.0, 'T_sol_in': 465.0, 'y_O2_meas': 0.0058, 'w_coke_meas': 0.0370},
    {'Q_gas_meas': 8800, 'T_gas_in': 465.0, 'T_sol_in': 440.0, 'y_O2_meas': 0.0062, 'w_coke_meas': 0.0340},
    {'Q_gas_meas': 8000, 'T_gas_in': 475.0, 'T_sol_in': 450.0, 'y_O2_meas': 0.0059, 'w_coke_meas': 0.0350}
]

# =================================================================
# 2. 辅助函数
# =================================================================
def extract_single_val(model, tag):
    try:
        val = model.java.result().numerical(tag).computeResult()[0][0]
        return float(val[0]) if hasattr(val, '__len__') else float(val)
    except:
        return np.nan

def extract_pev_vector(model, tag):
    try:
        raw_array = model.java.result().numerical(tag).computeResult()[0][-1]
        return [float(val) for val in raw_array]
    except Exception as e:
        print(f"[警告] 提取 {tag} 失败: {e}")
        return [np.nan] * 4

# =================================================================
# 3. 核心：生成 X 与 Y 双端带噪的 EIV 靶点数据
# =================================================================
def generate_eiv_noisy_data(client):
    model = client.load(MODEL_NAME)
    print("\n" + "="*65)
    print(">>> 阶段一：生成变量含错(EIV)靶点 —— X 与 Y 双端注入随机噪声...")
    
    np.random.seed(2026) # 固定噪声种子，便于复现对比
    
    model.parameter('alpha_reaction', f"{TRUE_ALPHAS['alpha_reac']}[m^3/(mol*s)]")
    model.parameter('alpha_h_gs', f"{TRUE_ALPHAS['alpha_h']}[W/m^3/K]")
    
    noisy_dataset = []
    
    for i, base_case in enumerate(CASES_X_BASE):
        # ----------------------------------------------------
        # (1) 物理宇宙：使用带系统误差的真实物理参数进行计算
        # ----------------------------------------------------
        actual_Q = base_case['Q_gas_meas'] * TRUE_ALPHAS['Q_gas_factor']
        actual_yO2 = base_case['y_O2_meas'] * TRUE_ALPHAS['y_O2_factor']
        actual_wcoke = base_case['w_coke_meas'] * TRUE_ALPHAS['w_coke_factor']
        
        model.parameter('Q_gas_std', f"{actual_Q}[m^3/h]")
        model.parameter('y_O2_in1', f"{actual_yO2}")
        model.parameter('w_coke_in', f"{actual_wcoke}")
        model.parameter('T_gas_in1', f"{base_case['T_gas_in']}[degC]")
        model.parameter('T_solid_in', f"{base_case['T_sol_in']}[degC]")
        
        model.java.sol('sol1').clearSolution()
        model.solve()
        
        # 获取绝对纯净的 Y
        s_c_o2 = extract_single_val(model, 'av1') 
        s_t2 = extract_single_val(model, 'av3')
        pure_y_o2 = s_c_o2 * (R_CONST * (s_t2 + 273.15)) / P_ABS
        pure_pev = extract_pev_vector(model, 'pev1')
        
        # ----------------------------------------------------
        # (2) DCS 仪表宇宙：为 X 注入【随机测量噪声】
        # ----------------------------------------------------
        noisy_X = {
            'Q_gas_meas': base_case['Q_gas_meas'] + np.random.normal(0, 50.0),      # 流量波动 ±50
            'T_gas_in': base_case['T_gas_in'] + np.random.normal(0, 1.0),           # 进气温波动 ±1℃
            'T_sol_in': base_case['T_sol_in'] + np.random.normal(0, 1.0),           # 进固温波动 ±1℃
            'y_O2_meas': base_case['y_O2_meas'] + np.random.normal(0, 0.0002),      # 氧气测量波动
            'w_coke_meas': base_case['w_coke_meas'] + np.random.normal(0, 0.0005)   # 碳化验单随机波动
        }
        
        # ----------------------------------------------------
        # (3) DCS 仪表宇宙：为 Y 注入【随机测量噪声】
        # ----------------------------------------------------
        noisy_Y = {
            'y_O2_out': pure_y_o2 + np.random.normal(0, 0.0005),
            'T2_out': s_t2 + np.random.normal(0, 1.0),
            'pev_points': [p + np.random.normal(0, 1.0) for p in pure_pev]          # 每个热电偶加 ±1℃ 噪声
        }
        
        noisy_dataset.append({'X': noisy_X, 'Y': noisy_Y})
        print(f"  [Case {i+1}] 注入 X 噪声 & Y 噪声完毕.")
        
    model.save('Regenerator10_temp.mph')
    return noisy_dataset

# =================================================================
# 4. 执行抗噪级空间约束 TPE 寻优 (100 轮)
# =================================================================
def run_robust_eiv_tpe():
    client = mph.start()
    noisy_dataset = generate_eiv_noisy_data(client)
    
    model = client.load('Regenerator10_temp.mph')
    if os.path.exists(LOG_FILE): os.remove(LOG_FILE)
    
    print("\n" + "="*65)
    print(f">>> 阶段二：启动双端带噪 5参数空间约束 TPE...")
    print("="*65)

    def objective(trial):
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
        
        for i, data in enumerate(noisy_dataset):
            nX = data['X']
            nY = data['Y']
            
            # 【算法视角】：只能基于有噪声的 DCS 读数，乘以当前探索的系统误差因子
            model.parameter('Q_gas_std', f"{nX['Q_gas_meas'] * f_Q}[m^3/h]")
            model.parameter('y_O2_in1', f"{nX['y_O2_meas'] * f_yO2}")
            model.parameter('w_coke_in', f"{nX['w_coke_meas'] * f_coke}")
            
            model.parameter('T_gas_in1', f"{nX['T_gas_in']}[degC]")
            model.parameter('T_solid_in', f"{nX['T_sol_in']}[degC]")
            
            try:
                model.java.sol('sol1').clearSolution()
                model.solve()
                
                s_c_o2 = extract_single_val(model, 'av1')
                s_t2 = extract_single_val(model, 'av3')
                s_pev = extract_pev_vector(model, 'pev1')
                
                sim_y_o2 = s_c_o2 * (R_CONST * (s_t2 + 273.15)) / P_ABS
                
                # 【抗噪残差计算】：用算法算出的纯净结果，去贴合带噪的靶点 Y
                err_o2 = ((sim_y_o2 - nY['y_O2_out']) / TOL_Y_O2)**2
                err_t2 = ((s_t2 - nY['T2_out']) / TOL_T)**2
                
                err_pev = 0.0
                if len(s_pev) == len(nY['pev_points']):
                    for j in range(len(s_pev)):
                        err_pev += ((s_pev[j] - nY['pev_points'][j]) / TOL_T)**2
                
                total_loss += (err_o2 + err_t2 + err_pev)
                
            except Exception as e:
                return 1e6 
                
        log_entry['Total_Std_Loss'] = total_loss
        
        e_reac = abs(a_reac - TRUE_ALPHAS['alpha_reac']) / TRUE_ALPHAS['alpha_reac'] * 100
        e_h = abs(a_h - TRUE_ALPHAS['alpha_h']) / TRUE_ALPHAS['alpha_h'] * 100
        
        # 注意：这里的 Loss 绝对不可能降到 0.4 了，因为存在噪声本底！
        print(f"[Trial {trial.number:03d}] Loss: {total_loss:6.1f} | 物理误差: reac {e_reac:4.1f}%, h {e_h:4.1f}%")
        
        pd.DataFrame([log_entry]).to_csv(LOG_FILE, mode='a', header=not os.path.exists(LOG_FILE), index=False)
        return total_loss

    sampler = optuna.samplers.TPESampler(seed=1024, multivariate=True) 
    study = optuna.create_study(direction="minimize", sampler=sampler)
    study.optimize(objective, n_trials=100)
    
    client.disconnect()
    
    print("\n" + "="*65)
    print("🎯 100轮 EIV 双端抗噪标定完毕！")
    print("您将见证多点约束在脏数据下的绝对镇海神针作用。")
    print("日志已保存至 " + LOG_FILE)
    print("="*65)

if __name__ == "__main__":
    run_robust_eiv_tpe()