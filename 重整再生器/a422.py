import optuna
import mph
import numpy as np
import pandas as pd
import os

# =================================================================
# 1. 核心配置区
# =================================================================
MODEL_NAME = 'Regenerator12.mph'
LOG_FILE = 'real_dcs_regression_tpe2.csv'  


TOL_Y_O2 = 0.0002   # 氧气容差：0.02%
TOL_T = 1           # 温度容差：1.0 ℃

P_ABS = 300000.0   
R_CONST = 8.314    


PBOUNDS = {
    'alpha_reac': (3e-3, 3e-2),
    'alpha_h': (1000, 10000),    
    'w_coke_factor': (0.8, 1.2),  
    'Q_gas_factor': (0.95, 1.05),   
    'y_O2_factor': (0.95, 1.05)     
}


REAL_X = {
    'Q_gas_meas': 9073.1,   
    'T_gas_in': 471.0,      
    'T_sol_in': 450.7,      
    'y_O2_meas': 0.0061,    
    'w_coke_meas': 0.0373   
}

# 【对应的现场真实观测靶点 (Y)】
REAL_Y = {
    'y_O2_out': 0.0032,     
    'T2_out': 476.8,        
    'pev_points': 509,
}

# =================================================================
# 2. 修正版数据提取辅助函数
# =================================================================
def extract_single_val(model, tag):
    try:
        val = model.java.result().numerical(tag).computeResult()[0][0]
        return float(val[0]) if hasattr(val, '__len__') else float(val)
    except:
        return np.nan

def extract_pev_vector(model, tag):
    """提取空间多点温度向量"""
    try:
        raw_array = model.java.result().numerical(tag).computeResult()[0][-1]
        return [float(val) for val in raw_array]
    except Exception as e:
        print(f"[警告] 提取 {tag} 失败: {e}")
        return [np.nan] * 4

# =================================================================
# 3. TPE 极速现场数据标定
# =================================================================
def run_real_data_regression_tpe():
    client = mph.start()
    model = client.load(MODEL_NAME)
    if os.path.exists(LOG_FILE): os.remove(LOG_FILE)
    
    print("\n" + "="*70)
    print(">>> 启动真实 DCS 数据 TPE 回归 (开启实时全变量监控面板) <<<")
    print("="*70)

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
        
        model.parameter('Q_gas_std', f"{REAL_X['Q_gas_meas'] * f_Q}[m^3/h]")
        model.parameter('y_O2_in1', f"{REAL_X['y_O2_meas'] * f_yO2}")
        model.parameter('w_coke_in', f"{REAL_X['w_coke_meas'] * f_coke}")
        model.parameter('T_gas_in1', f"{REAL_X['T_gas_in']}[degC]")
        model.parameter('T_solid_in', f"{REAL_X['T_sol_in']}[degC]")
        
        try:
            model.java.sol('sol1').clearSolution()
            model.solve()
            
            s_c_o2 = extract_single_val(model, 'av1')
            s_t2 = extract_single_val(model, 'av3')
            s_pev = extract_pev_vector(model, 'pev1')
            
            sim_y_o2 = s_c_o2 * (R_CONST * (s_t2 + 273.15)) / P_ABS
            
            log_entry['sim_yO2'] = sim_y_o2
            log_entry['sim_T2'] = s_t2
            for j, pv in enumerate(s_pev):
                log_entry[f'sim_pev{j}'] = pv
            
            # 【计算各项独立惩罚】
            err_o2 = ((sim_y_o2 - REAL_Y['y_O2_out']) / TOL_Y_O2)**2
            err_t2 = ((s_t2 - REAL_Y['T2_out']) / TOL_T)**2
            
            err_pev_total = 0.0
            err_pev_list = []
            if len(s_pev) == len(REAL_Y['pev_points']):
                for j in range(len(s_pev)):
                    single_pev_err = ((s_pev[j] - REAL_Y['pev_points'][j]) / TOL_T)**2
                    err_pev_list.append(single_pev_err)
                    err_pev_total += single_pev_err
            
            total_loss = err_o2 + err_t2 + err_pev_total
            log_entry['Total_Std_Loss'] = total_loss
            
            # ==============================================================
            # 🚨 实时监控面板输出 🚨
            # ==============================================================
            print(f"\n[Trial {trial.number:03d}] 实时对比清单 (reac: {a_reac:.2e}, h: {a_h:.1f})")
            print("-" * 65)
            print(f"  -> 出口氧浓 (av1)  | 模拟: {sim_y_o2:.5f} | 现场: {REAL_Y['y_O2_out']:.5f} | 惩罚: {err_o2:8.1f}")
            print(f"  -> 出口气温 (av3)  | 模拟: {s_t2:7.1f} | 现场: {REAL_Y['T2_out']:7.1f} | 惩罚: {err_t2:8.1f}")
            
            if len(s_pev) == len(REAL_Y['pev_points']):
                for j in range(len(s_pev)):
                    print(f"  -> 内部气温 (pev{j}) | 模拟: {s_pev[j]:7.1f} | 现场: {REAL_Y['pev_points'][j]:7.1f} | 惩罚: {err_pev_list[j]:8.1f}")
            else:
                print(f"  -> [警告] 内部探针提取数量 ({len(s_pev)}) 与靶点数量 ({len(REAL_Y['pev_points'])}) 不匹配！")
                
            print("-" * 65)
            print(f"  => 当前轮次 Total Loss: {total_loss:10.1f}")
            print("=" * 65)
            # ==============================================================
            
        except Exception as e:
            print(f"\n[Trial {trial.number:03d}] 💥 模型发散或报错: {e}")
            return 1e6 
            
        pd.DataFrame([log_entry]).to_csv(LOG_FILE, mode='a', header=not os.path.exists(LOG_FILE), index=False)
        return total_loss

    sampler = optuna.samplers.TPESampler(seed=1024, multivariate=True) 
    study = optuna.create_study(direction="minimize", sampler=sampler)
    study.optimize(objective, n_trials=100)
    
    client.disconnect()
    
    print("\n" + "="*65)
    print("🎯 现场真实数据 TPE 回归完毕！")
    print(f"最佳拟合 Loss: {study.best_value:.4f}")
    print("="*65)

if __name__ == "__main__":
    run_real_data_regression_tpe()