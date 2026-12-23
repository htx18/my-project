import optuna
import mph
import numpy as np
import pandas as pd
import os

# =================================================================
# 1. 核心配置区
# =================================================================
MODEL_NAME = 'Regenerator9.5.mph'
LOG_FILE = 'mobo_robustness_test_log.csv'

# 上帝视角 (Ground Truth Alphas) - 算法需要透过噪声找回它们
TRUE_ALPHAS = {
    'alpha_reac': 6.0e-3,
    'alpha_h': 1000.0,
    'w_coke': 0.0350
}

# 盲搜参数边界
PBOUNDS = {
    'alpha_reac': (4.0e-3, 8.0e-3),
    'alpha_h': (500.0, 1500.0),
    'w_coke': (0.0300, 0.0400)
}

# 4 个工业复合操作工况 (X variables)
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
# 2. 阶段一：生成带有工业噪声的“脏数据” (Noisy Ground Truth)
# =================================================================
def generate_noisy_ground_truth(client):
    model = client.load(MODEL_NAME)
    print("\n" + "="*60)
    print(">>> 阶段一：生成 4 组工况的带噪声现场数据 (脏数据)...")
    
    model.parameter('alpha_reaction', f"{TRUE_ALPHAS['alpha_reac']}[m^3/(mol*s)]")
    model.parameter('alpha_h_gs', f"{TRUE_ALPHAS['alpha_h']}[W/m^3/K]")
    model.parameter('w_coke_in', f"{TRUE_ALPHAS['w_coke']}")
    
    noisy_truth_data = []
    
    # 设置固定的随机种子，保证每次运行生成的噪声一致，方便排错
    np.random.seed(42) 
    
    for i, case in enumerate(CASES_X):
        model.parameter('Q_gas_std', case['Q_gas'])
        model.parameter('T_gas_in1', case['T_gas_in'])
        model.parameter('T_solid_in', case['T_sol_in'])
        model.parameter('y_O2_in1', case['y_O2'])
        
        model.java.sol('sol1').clearSolution()
        model.solve()
        
        # 1. 获取物理绝对真值
        exact_o2 = extract_val(model, RESULT_TAGS['O2_out'])
        exact_t2 = extract_val(model, RESULT_TAGS['T2_out'])
        exact_t1p = extract_val(model, RESULT_TAGS['T1_peak'])
        
        # 2. 注入工业级测量噪声 (Gaussian Noise)
        # 氧气浓度：加上标准差为自身 5% 的相对误差
        noise_o2 = np.random.normal(0, exact_o2 * 0.05)
        # 温度测点：加上标准差为 3 度的绝对误差
        noise_t2 = np.random.normal(0, 3.0)
        noise_t1p = np.random.normal(0, 3.0)
        
        noisy_res = {
            'O2_out': exact_o2 + noise_o2,
            'T2_out': exact_t2 + noise_t2,
            'T1_peak': exact_t1p + noise_t1p
        }
        noisy_truth_data.append(noisy_res)
        
        print(f"  [Case {i+1}] 真实值 -> O2:{exact_o2:.4f} | T2:{exact_t2:.1f} | T1p:{exact_t1p:.1f}")
        print(f"           加噪后 -> O2:{noisy_res['O2_out']:.4f} | T2:{noisy_res['T2_out']:.1f} | T1p:{noisy_res['T1_peak']:.1f}")
        print("-" * 40)
        
    model.save('Regenerator9.5_noisy_temp.mph')
    return noisy_truth_data

# =================================================================
# 3. 阶段二：执行 Optuna 抗干扰寻优 (Robust MOBO)
# =================================================================
def run_robust_mobo():
    client = mph.start()
    noisy_truth_data = generate_noisy_ground_truth(client)
    
    model = client.load('Regenerator9.5_noisy_temp.mph')
    if os.path.exists(LOG_FILE): os.remove(LOG_FILE)
    
    print("\n" + "="*60)
    print(">>> 阶段二：启动带噪数据的 Optuna 寻优 (抗干扰压力测试)...")
    print("="*60)

    def objective(trial):
        alpha_reac = trial.suggest_float('alpha_reac', PBOUNDS['alpha_reac'][0], PBOUNDS['alpha_reac'][1])
        alpha_h = trial.suggest_float('alpha_h', PBOUNDS['alpha_h'][0], PBOUNDS['alpha_h'][1])
        w_coke = trial.suggest_float('w_coke', PBOUNDS['w_coke'][0], PBOUNDS['w_coke'][1])
        
        print(f"\n[Trial {trial.number}] 尝试: reac={alpha_reac:.2e}, h={alpha_h:.0f}, coke={w_coke:.4f}")
        
        model.parameter('alpha_reaction', f"{alpha_reac}[m^3/(mol*s)]")
        model.parameter('alpha_h_gs', f"{alpha_h}[W/m^3/K]")
        model.parameter('w_coke_in', f"{w_coke}")
        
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
                
                # 核心逻辑：向带有噪声的假目标 (noisy_truth_data) 去拟合
                loss_O2_total += ((s_o2 - noisy_truth_data[i]['O2_out']) / noisy_truth_data[i]['O2_out'])**2
                loss_T2_total += ((s_t2 - noisy_truth_data[i]['T2_out']) / noisy_truth_data[i]['T2_out'])**2
                loss_T1p_total += ((s_t1p - noisy_truth_data[i]['T1_peak']) / noisy_truth_data[i]['T1_peak'])**2
                
            except Exception as e:
                print(f"  -> Case {i+1} 物理发散!")
                return 1e6, 1e6, 1e6 
        
        print(f"  -> 累计误差: Loss_O2={loss_O2_total:.2e} | Loss_T2={loss_T2_total:.2e} | Loss_T1p={loss_T1p_total:.2e}")
        
        log_entry = {
            'trial': trial.number, 'alpha_reac': alpha_reac, 'alpha_h': alpha_h, 'w_coke': w_coke,
            'Loss_O2': loss_O2_total, 'Loss_T2': loss_T2_total, 'Loss_T1p': loss_T1p_total
        }
        pd.DataFrame([log_entry]).to_csv(LOG_FILE, mode='a', header=not os.path.exists(LOG_FILE), index=False)
        
        return loss_O2_total, loss_T2_total, loss_T1p_total

    sampler = optuna.samplers.NSGAIISampler(seed=1024)
    study = optuna.create_study(directions=["minimize", "minimize", "minimize"], sampler=sampler)
    
    # 鉴于加入了噪声，建议给予算法更多的试错空间，这里设为 30-40 次
    study.optimize(objective, n_trials=30)
    
    client.disconnect()
    print("\n" + "="*60)
    print("抗干扰压力测试完成！您可以提取 CSV 日志，查看参数是否被噪声带偏。")

if __name__ == "__main__":
    run_robust_mobo()