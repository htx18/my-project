import optuna
import mph
import numpy as np
import pandas as pd
import os

# =================================================================
# 1. 核心配置区
# =================================================================
MODEL_NAME = 'Regenerator10.mph'
LOG_FILE = 'spatial_constrained_tpe_100trials.csv'

# 【工业级容差标尺】
TOL_Y_O2 = 0.001   # 氧气绝对容差：0.1 vol%
TOL_T = 0.5        # 温度容差：采纳吴老师建议，放宽至 0.5 ℃

P_ABS = 300000.0   # 假设绝对压力 300 kPa
R_CONST = 8.314    # 理想气体常数

# 【5 个待求参数真值】 (3 个误差因子均收紧在 2% 左右)
TRUE_ALPHAS = {
    'alpha_reac': 6.0e-3, 
    'alpha_h': 1000.0, 
    'w_coke_factor': 1.015, # 碳量系统性偏高 1.5%
    'Q_gas_factor': 0.985,  # 流量计系统性偏低 1.5%
    'y_O2_factor': 1.012    # 氧分析仪系统性偏高 1.2%
}

# 【严格控制的先验边界】
PBOUNDS = {
    'alpha_reac': (4.0e-3, 8.0e-3),
    'alpha_h': (500.0, 1500.0),
    'w_coke_factor': (0.98, 1.02),
    'Q_gas_factor': (0.98, 1.02),
    'y_O2_factor': (0.98, 1.02)
}

# 【6 组大跨度独立工况 (包含测量值)】
CASES_X = [
    {'Q_gas_meas': 7769, 'T_gas_in': 471.3, 'T_sol_in': 452.6, 'y_O2_meas': 0.0060, 'w_coke_meas': 0.0340},
    {'Q_gas_meas': 8500, 'T_gas_in': 480.0, 'T_sol_in': 460.0, 'y_O2_meas': 0.0065, 'w_coke_meas': 0.0360},
    {'Q_gas_meas': 7000, 'T_gas_in': 460.0, 'T_sol_in': 445.0, 'y_O2_meas': 0.0055, 'w_coke_meas': 0.0330},
    {'Q_gas_meas': 7200, 'T_gas_in': 485.0, 'T_sol_in': 465.0, 'y_O2_meas': 0.0058, 'w_coke_meas': 0.0370},
    {'Q_gas_meas': 8800, 'T_gas_in': 465.0, 'T_sol_in': 440.0, 'y_O2_meas': 0.0062, 'w_coke_meas': 0.0340},
    {'Q_gas_meas': 8000, 'T_gas_in': 475.0, 'T_sol_in': 450.0, 'y_O2_meas': 0.0059, 'w_coke_meas': 0.0350}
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
    """专门用于提取点计算节点(如pev1)的多点向量输出"""
    try:
        # computeResult() 返回 3D 数组: [实/虚部][求解步骤][数据点]
        # 取 [0] 获取实部，取 [-1] 获取最终求解步的结果
        raw_array = model.java.result().numerical(tag).computeResult()[0][-1]
        
        # 将 Java 的 double[] 遍历并转换为 Python 的 float 列表
        return [float(val) for val in raw_array]
        
    except Exception as e:
        print(f"[警告] 提取 {tag} 失败: {e}")
        return [np.nan] * 4

# =================================================================
# 3. 生成 6 组包含空间多点温度的虚拟靶点
# =================================================================
def generate_ground_truth(client):
    model = client.load(MODEL_NAME)
    print("\n" + "="*65)
    print(">>> 阶段一：生成 6 组靶点 (解耦 3 大系统误差 + 提取 4 测温点)...")
    
    model.parameter('alpha_reaction', f"{TRUE_ALPHAS['alpha_reac']}[m^3/(mol*s)]")
    model.parameter('alpha_h_gs', f"{TRUE_ALPHAS['alpha_h']}[W/m^3/K]")
    
    truth_data = []
    for i, case in enumerate(CASES_X):
        # 【应用解耦逻辑：实际入炉量 = DCS测量值 * 系统偏差因子】
        actual_Q = case['Q_gas_meas'] * TRUE_ALPHAS['Q_gas_factor']
        actual_yO2 = case['y_O2_meas'] * TRUE_ALPHAS['y_O2_factor']
        actual_wcoke = case['w_coke_meas'] * TRUE_ALPHAS['w_coke_factor']
        
        model.parameter('Q_gas_std', f"{actual_Q}[m^3/h]")
        model.parameter('y_O2_in1', f"{actual_yO2}")
        model.parameter('w_coke_in', f"{actual_wcoke}")
        
        # 无误差的环境温度变量
        model.parameter('T_gas_in1', f"{case['T_gas_in']}[degC]")
        model.parameter('T_solid_in', f"{case['T_sol_in']}[degC]")
        
        model.java.sol('sol1').clearSolution()
        model.solve()
        
        s_c_o2 = extract_single_val(model, 'av1') 
        s_t2 = extract_single_val(model, 'av3')
        true_y_o2 = s_c_o2 * (R_CONST * (s_t2 + 273.15)) / P_ABS
        
        # 提取 4 个空间测温点
        s_pev = extract_pev_vector(model, 'pev1')
        
        truth_data.append({
            'y_O2_out': true_y_o2,
            'T2_out': s_t2,
            'pev_points': s_pev
        })
        
        # 格式化打印内部测温点
        pev_str = ", ".join([f"{v:.1f}" for v in s_pev])
        print(f"  [Case {i+1}] 目标 -> y_O2:{true_y_o2:.5f} | 出口T2:{s_t2:.1f} | 内部4点:[{pev_str}]")
        
    model.save('Regenerator10_temp.mph')
    return truth_data

# =================================================================
# 4. 执行多点空间约束 TPE 寻优 (100 轮)
# =================================================================
def run_spatial_constrained_tpe():
    client = mph.start()
    truth_data = generate_ground_truth(client)
    
    model = client.load('Regenerator10_temp.mph')
    if os.path.exists(LOG_FILE): os.remove(LOG_FILE)
    
    print("\n" + "="*65)
    print(f">>> 阶段二：启动 5参数×6工况 空间约束 TPE (TOL_T={TOL_T}K)...")
    print("="*65)

    def objective(trial):
        # 探索 5 个参数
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
            # 将测得值乘以探索中的误差因子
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
                
                # 记录以备后查
                log_entry[f'c{i+1}_yO2'] = sim_y_o2
                log_entry[f'c{i+1}_T2'] = s_t2
                for j, pv in enumerate(s_pev):
                    log_entry[f'c{i+1}_pev{j}'] = pv
                
                # 【计算残差：空间多点全部纳入】
                err_o2 = ((sim_y_o2 - truth_data[i]['y_O2_out']) / TOL_Y_O2)**2
                err_t2 = ((s_t2 - truth_data[i]['T2_out']) / TOL_T)**2
                
                err_pev = 0.0
                # 如果 COMSOL 提取出的确是 4 个点，则一一计算惩罚
                if len(s_pev) == len(truth_data[i]['pev_points']):
                    for j in range(len(s_pev)):
                        err_pev += ((s_pev[j] - truth_data[i]['pev_points'][j]) / TOL_T)**2
                
                total_loss += (err_o2 + err_t2 + err_pev)
                
            except Exception as e:
                return 1e6 # 发散惩罚
                
        log_entry['Total_Std_Loss'] = total_loss
        
        # 计算核心动力学参数的误差百分比
        e_reac = abs(a_reac - TRUE_ALPHAS['alpha_reac']) / TRUE_ALPHAS['alpha_reac'] * 100
        e_h = abs(a_h - TRUE_ALPHAS['alpha_h']) / TRUE_ALPHAS['alpha_h'] * 100
        
        print(f"[Trial {trial.number:03d}] Loss: {total_loss:6.2f} | 误差: reac {e_reac:4.1f}%, h {e_h:4.1f}%")
        
        pd.DataFrame([log_entry]).to_csv(LOG_FILE, mode='a', header=not os.path.exists(LOG_FILE), index=False)
        return total_loss

    # 启用多变量 TPE
    sampler = optuna.samplers.TPESampler(seed=42, multivariate=True) 
    study = optuna.create_study(direction="minimize", sampler=sampler)
    study.optimize(objective, n_trials=100)
    
    client.disconnect()
    
    print("\n" + "="*65)
    print("🎯 100轮 空间多点约束 TPE 标定完毕！")
    print(f"最佳 Loss: {study.best_value:.4f}")
    print("日志已保存至 " + LOG_FILE)
    print("="*65)

if __name__ == "__main__":
    run_spatial_constrained_tpe()