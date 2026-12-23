import optuna
import mph
import numpy as np
import pandas as pd
import os

# =================================================================
# 1. 核心配置区
# =================================================================
MODEL_NAME = 'Regenerator9.5.mph'
LOG_FILE = 'calibration_2d_100trials.csv'

# 物理容差 (作为分母，把不同量纲的误差拉平到同一个碗里)
TOL_Y_O2 = 0.001   # 出口氧摩尔分数的容差 (0.1%)
TOL_T = 2.0        # 温度的容差 (2.0 ℃)

# 物理真值（双胞胎靶点），这次只标定这两个
TRUE_ALPHAS = {
    'alpha_reac': 6.0e-3, 
    'alpha_h': 1000.0
}

# 贝叶斯搜索边界
PBOUNDS = {
    'alpha_reac': (4.0e-3, 8.0e-3),
    'alpha_h': (500.0, 1500.0)
}

# 3组精心设计的操作工况 X (包含5个变量)
CASES_X = [
    {'Q_gas': '7769[m^3/h]', 'T_gas_in': '471.3[degC]', 'T_sol_in': '452.6[degC]', 'y_O2': '0.0060', 'w_coke_in': '0.0350'},
    {'Q_gas': '8500[m^3/h]', 'T_gas_in': '480.0[degC]', 'T_sol_in': '460.0[degC]', 'y_O2': '0.0065', 'w_coke_in': '0.0360'},
    {'Q_gas': '7000[m^3/h]', 'T_gas_in': '460.0[degC]', 'T_sol_in': '445.0[degC]', 'y_O2': '0.0055', 'w_coke_in': '0.0330'}
]

RESULT_TAGS = {'O2_out': 'av1', 'T2_out': 'av3', 'T1_peak': 'max1'}

def extract_val(model, tag):
    try:
        val = model.java.result().numerical(tag).computeResult()[0][0]
        return float(val[0]) if hasattr(val, '__len__') else float(val)
    except:
        return np.nan

# =================================================================
# 2. 生成 3 组真值靶点数据
# =================================================================
def generate_ground_truth(client):
    model = client.load(MODEL_NAME)
    print("\n" + "="*60)
    print(">>> 阶段一：生成 3 组工况的虚拟真值靶点...")
    
    # 植入需要找回的 2 个真值参数
    model.parameter('alpha_reaction', f"{TRUE_ALPHAS['alpha_reac']}[m^3/(mol*s)]")
    model.parameter('alpha_h_gs', f"{TRUE_ALPHAS['alpha_h']}[W/m^3/K]")
    
    truth_data = []
    for i, case in enumerate(CASES_X):
        # 植入 5 个操作变量 X
        model.parameter('Q_gas_std', case['Q_gas'])
        model.parameter('T_gas_in1', case['T_gas_in'])
        model.parameter('T_solid_in', case['T_sol_in'])
        model.parameter('y_O2_in1', case['y_O2'])
        model.parameter('w_coke_in', case['w_coke_in'])
        
        model.java.sol('sol1').clearSolution()
        model.solve()
        
        # 提取 3 个观测目标 Y (这里假设 av1 已经是摩尔分数单位)
        res = {
            'y_O2_out': extract_val(model, RESULT_TAGS['O2_out']),
            'T2_out': extract_val(model, RESULT_TAGS['T2_out']),
            'T1_peak': extract_val(model, RESULT_TAGS['T1_peak'])
        }
        truth_data.append(res)
        print(f"  [Case {i+1}] 目标 -> y_O2:{res['y_O2_out']:.5f} | T2:{res['T2_out']:.1f} | T1p:{res['T1_peak']:.1f}")
        
    model.save('Regenerator9.5_temp.mph')
    return truth_data

# =================================================================
# 3. 执行 2D 高精度多元 TPE 标定
# =================================================================
def run_2d_precision_calibration():
    client = mph.start()
    truth_data = generate_ground_truth(client)
    
    model = client.load('Regenerator9.5_temp.mph')
    if os.path.exists(LOG_FILE): os.remove(LOG_FILE)
    
    print("\n" + "="*60)
    print(">>> 阶段二：启动高精度 2D TPE 寻优 (100 轮目标: 误差 < 0.1%)...")
    print("="*60)

    def objective(trial):
        # 只有 2 个搜索维度
        alpha_reac = trial.suggest_float('alpha_reac', PBOUNDS['alpha_reac'][0], PBOUNDS['alpha_reac'][1])
        alpha_h = trial.suggest_float('alpha_h', PBOUNDS['alpha_h'][0], PBOUNDS['alpha_h'][1])
        
        model.parameter('alpha_reaction', f"{alpha_reac}[m^3/(mol*s)]")
        model.parameter('alpha_h_gs', f"{alpha_h}[W/m^3/K]")
        
        total_loss = 0.0
        log_entry = {'trial': trial.number, 'alpha_reac': alpha_reac, 'alpha_h': alpha_h}
        
        for i, case in enumerate(CASES_X):
            model.parameter('Q_gas_std', case['Q_gas'])
            model.parameter('T_gas_in1', case['T_gas_in'])
            model.parameter('T_solid_in', case['T_sol_in'])
            model.parameter('y_O2_in1', case['y_O2'])
            model.parameter('w_coke_in', case['w_coke_in'])
            
            try:
                model.java.sol('sol1').clearSolution()
                model.solve()
                
                sim_y_o2 = extract_val(model, RESULT_TAGS['O2_out'])
                s_t2 = extract_val(model, RESULT_TAGS['T2_out'])
                s_t1p = extract_val(model, RESULT_TAGS['T1_peak'])
                
                log_entry[f'c{i+1}_sim_yO2'] = sim_y_o2
                log_entry[f'c{i+1}_sim_T2'] = s_t2
                log_entry[f'c{i+1}_sim_T1p'] = s_t1p
                
                # 【终极数学目标】：将误差除以容差后求平方和
                err_o2 = ((sim_y_o2 - truth_data[i]['y_O2_out']) / TOL_Y_O2)**2
                err_t2 = ((s_t2 - truth_data[i]['T2_out']) / TOL_T)**2
                err_t1p = ((s_t1p - truth_data[i]['T1_peak']) / TOL_T)**2
                
                total_loss += (err_o2 + err_t2 + err_t1p)
                
            except Exception as e:
                return 1e6 # 严重惩罚
                
        log_entry['Total_Std_Loss'] = total_loss
        
        err_reac_pct = abs(alpha_reac - TRUE_ALPHAS['alpha_reac']) / TRUE_ALPHAS['alpha_reac'] * 100
        err_h_pct = abs(alpha_h - TRUE_ALPHAS['alpha_h']) / TRUE_ALPHAS['alpha_h'] * 100
        
        print(f"[Trial {trial.number:02d}] Loss: {total_loss:.4e} | reac误差: {err_reac_pct:.2f}% | h误差: {err_h_pct:.2f}%")
        
        pd.DataFrame([log_entry]).to_csv(LOG_FILE, mode='a', header=not os.path.exists(LOG_FILE), index=False)
        return total_loss

    # 【隐藏的大招】：开启 multivariate=True，让算法捕捉 2 个参数的协方差相关性，极速逼近谷底！
    sampler = optuna.samplers.TPESampler(seed=42, multivariate=True) 
    study = optuna.create_study(direction="minimize", sampler=sampler)
    
    # 放开步数，100 轮彻底砸穿谷底
    study.optimize(objective, n_trials=100)
    
    client.disconnect()
    
    best = study.best_params
    err_reac = abs(best['alpha_reac'] - TRUE_ALPHAS['alpha_reac']) / TRUE_ALPHAS['alpha_reac'] * 100
    err_h = abs(best['alpha_h'] - TRUE_ALPHAS['alpha_h']) / TRUE_ALPHAS['alpha_h'] * 100
    
    print("\n" + "="*60)
    print("🎯 100轮 2D 高精度标定完毕！")
    print(f"最佳 Loss: {study.best_value:.4e}")
    print(f"alpha_reac : {best['alpha_reac']:.5e} (最终误差: {err_reac:.3f}%)")
    print(f"alpha_h_gs : {best['alpha_h']:.2f} (最终误差: {err_h:.3f}%)")
    print("日志已保存至 calibration_2d_100trials.csv")
    print("="*60)

if __name__ == "__main__":
    run_2d_precision_calibration()