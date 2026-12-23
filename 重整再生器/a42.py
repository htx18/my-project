import optuna
import mph
import numpy as np
import pandas as pd
import os

# =================================================================
MODEL_NAME = 'Regenerator9.5.mph'
LOG_FILE = 'robustness_noisy_5cases_100trials.csv'

TOL_Y_O2 = 0.001   # 出口氧摩尔分数的容差
TOL_T = 0.2        # 温度的容差

TRUE_ALPHAS = {'alpha_reac': 6.0e-3, 'alpha_h': 1000.0}

PBOUNDS = {
    'alpha_reac': (4.0e-3, 8.0e-3),
    'alpha_h': (500.0, 1500.0)
}

CASES_X = [
    # Case 1
    {'Q_gas': '7769[m^3/h]', 'T_gas_in': '471.3[degC]', 'T_sol_in': '452.6[degC]', 'y_O2': '0.0060', 'w_coke_in': '0.0350'},
    # Case 2
    {'Q_gas': '8500[m^3/h]', 'T_gas_in': '480.0[degC]', 'T_sol_in': '460.0[degC]', 'y_O2': '0.0065', 'w_coke_in': '0.0360'},
    # Case 3
    {'Q_gas': '7000[m^3/h]', 'T_gas_in': '460.0[degC]', 'T_sol_in': '445.0[degC]', 'y_O2': '0.0055', 'w_coke_in': '0.0330'},
    # Case 4
    {'Q_gas': '7200[m^3/h]', 'T_gas_in': '485.0[degC]', 'T_sol_in': '465.0[degC]', 'y_O2': '0.0058', 'w_coke_in': '0.0370'},
    # Case 5
    {'Q_gas': '8800[m^3/h]', 'T_gas_in': '465.0[degC]', 'T_sol_in': '440.0[degC]', 'y_O2': '0.0062', 'w_coke_in': '0.0340'}
]

RESULT_TAGS = {'O2_out': 'av1', 'T2_out': 'av3', 'T1_peak': 'max1'}

def extract_val(model, tag):
    try:
        val = model.java.result().numerical(tag).computeResult()[0][0]
        return float(val[0]) if hasattr(val, '__len__') else float(val)
    except:
        return np.nan

def generate_noisy_ground_truth(client):
    model = client.load(MODEL_NAME)
    print("\n" + "="*60)
    
    model.parameter('alpha_reaction', f"{TRUE_ALPHAS['alpha_reac']}[m^3/(mol*s)]")
    model.parameter('alpha_h_gs', f"{TRUE_ALPHAS['alpha_h']}[W/m^3/K]")
    
    truth_data = []
    np.random.seed(2026) 
    
    for i, case in enumerate(CASES_X):
        model.parameter('Q_gas_std', case['Q_gas'])
        model.parameter('T_gas_in1', case['T_gas_in'])
        model.parameter('T_solid_in', case['T_sol_in'])
        model.parameter('y_O2_in1', case['y_O2'])
        model.parameter('w_coke_in', case['w_coke_in'])
        
        model.java.sol('sol1').clearSolution()
        model.solve()
        
        pure_y_o2 = extract_val(model, RESULT_TAGS['O2_out'])
        pure_t2 = extract_val(model, RESULT_TAGS['T2_out'])
        pure_t1p = extract_val(model, RESULT_TAGS['T1_peak'])
        
        noise_y_o2 = np.random.normal(0, 0.0005)
        noise_t2 = np.random.normal(0, 1.0)
        noise_t1p = np.random.normal(0, 1.0)
        
        dirty_y_o2 = pure_y_o2 + noise_y_o2
        dirty_t2 = pure_t2 + noise_t2
        dirty_t1p = pure_t1p + noise_t1p
        
        truth_data.append({
            'y_O2_out': dirty_y_o2,
            'T2_out': dirty_t2,
            'T1_peak': dirty_t1p
        })
        
        print(f"  [Case {i+1}] 纯净值 -> O2:{pure_y_o2:.5f} | T2:{pure_t2:.1f} | T1p:{pure_t1p:.1f}")
        print(f"            脏数据 -> O2:{dirty_y_o2:.5f} | T2:{dirty_t2:.1f} | T1p:{dirty_t1p:.1f}")
        
    model.save('Regenerator9.5_temp.mph')
    return truth_data

def run_robust_calibration():
    client = mph.start()
    noisy_truth_data = generate_noisy_ground_truth(client)
    
    model = client.load('Regenerator9.5_temp.mph')
    if os.path.exists(LOG_FILE): os.remove(LOG_FILE)
    
    print("\n" + "="*60)
    print("="*60)

    def objective(trial):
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
                
                err_o2 = ((sim_y_o2 - noisy_truth_data[i]['y_O2_out']) / TOL_Y_O2)**2
                err_t2 = ((s_t2 - noisy_truth_data[i]['T2_out']) / TOL_T)**2
                err_t1p = ((s_t1p - noisy_truth_data[i]['T1_peak']) / TOL_T)**2
                
                total_loss += (err_o2 + err_t2 + err_t1p)
                
            except Exception as e:
                return 1e6 
                
        log_entry['Total_Std_Loss'] = total_loss
        
        err_reac_pct = abs(alpha_reac - TRUE_ALPHAS['alpha_reac']) / TRUE_ALPHAS['alpha_reac'] * 100
        err_h_pct = abs(alpha_h - TRUE_ALPHAS['alpha_h']) / TRUE_ALPHAS['alpha_h'] * 100
        
        print(f"[Trial {trial.number:02d}] Loss: {total_loss:.2f} |  -> reac: {err_reac_pct:.2f}%, h: {err_h_pct:.2f}%")
        
        pd.DataFrame([log_entry]).to_csv(LOG_FILE, mode='a', header=not os.path.exists(LOG_FILE), index=False)
        return total_loss

    sampler = optuna.samplers.TPESampler(seed=1024, multivariate=True) 
    study = optuna.create_study(direction="minimize", sampler=sampler)
    
    study.optimize(objective, n_trials=100)
    client.disconnect()

if __name__ == "__main__":
    run_robust_calibration()