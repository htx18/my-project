import mph
import numpy as np
import pandas as pd
import time
import os
from bayes_opt import BayesianOptimization

# =================================================================
# 1. 核心配置区
# =================================================================
MODEL_NAME = 'Regenerator9.5.mph'
LOG_FILE = 'multi_case_calibration_log.csv'

# 假定的物理真值 (Ground Truth Alphas) - 算法需要蒙着眼睛找回这组数字
TRUE_ALPHAS = {
    'alpha_reac': 6.0e-3,
    'alpha_h': 1000.0,
    'w_coke': 0.0350
}

# 贝叶斯搜索的宽泛边界 (盲搜区域)
PBOUNDS = {
    'alpha_reac': (4.0e-3, 8.0e-3),
    'alpha_h': (500.0, 1500.0),
    'w_coke': (0.0300, 0.0400)
}

# 4 个精心设计的复合操作工况 (X variables)
CASES_X = [
    # Case 1: 基准工况 (Baseline)
    {'Q_gas': '7769[m^3/h]', 'T_gas_in': '471.3[degC]', 'T_sol_in': '452.6[degC]', 'y_O2': '0.0060'},
    # Case 2: 高负荷工况 (High Load & Temp)
    {'Q_gas': '8500[m^3/h]', 'T_gas_in': '480.0[degC]', 'T_sol_in': '460.0[degC]', 'y_O2': '0.0065'},
    # Case 3: 低负荷工况 (Low Load & Temp)
    {'Q_gas': '7000[m^3/h]', 'T_gas_in': '460.0[degC]', 'T_sol_in': '445.0[degC]', 'y_O2': '0.0055'},
    # Case 4: 错位工况 (High Q, Low Temp, Low O2)
    {'Q_gas': '8000[m^3/h]', 'T_gas_in': '465.0[degC]', 'T_sol_in': '455.0[degC]', 'y_O2': '0.0058'}
]

RESULT_TAGS = {'O2_out': 'av1', 'T2_out': 'av3', 'T1_peak': 'max1'}

def extract_val(model, tag):
    try:
        data = model.java.result().numerical(tag).computeResult()
        val = data[0][0]
        return float(val[0]) if hasattr(val, '__len__') else float(val)
    except:
        return np.nan

# =================================================================
# 2. 阶段一：生成多工况“虚拟现场数据” (Ground Truth)
# =================================================================
def generate_ground_truth(client):
    model = client.load(MODEL_NAME)
    print("\n" + "="*60)
    print(">>> 阶段一：正在生成 4 组工况的虚拟现场数据 (Ground Truth)...")
    
    # 植入真值
    model.parameter('alpha_reaction', f"{TRUE_ALPHAS['alpha_reac']}[m^3/(mol*s)]")
    model.parameter('alpha_h_gs', f"{TRUE_ALPHAS['alpha_h']}[W/m^3/K]")
    model.parameter('w_coke_in', f"{TRUE_ALPHAS['w_coke']}")
    
    truth_data = []
    for i, case in enumerate(CASES_X):
        # 设置 X 条件
        model.parameter('Q_gas_std', case['Q_gas'])
        model.parameter('T_gas_in1', case['T_gas_in'])
        model.parameter('T_solid_in', case['T_sol_in'])
        model.parameter('y_O2_in1', case['y_O2'])
        
        # 求解模型
        model.java.sol('sol1').clearSolution()
        model.solve()
        
        # 提取目标 Y
        res = {
            'O2_out': extract_val(model, RESULT_TAGS['O2_out']),
            'T2_out': extract_val(model, RESULT_TAGS['T2_out']),
            'T1_peak': extract_val(model, RESULT_TAGS['T1_peak'])
        }
        truth_data.append(res)
        print(f"  [Case {i+1}] O2: {res['O2_out']:.4f}M | T2_out: {res['T2_out']:.1f}℃ | T1_peak: {res['T1_peak']:.1f}℃")
    
    model.save('Regenerator9.5_temp.mph') # 保存一个临时副本供后续优化调用
    return truth_data

# =================================================================
# 3. 阶段二：执行多工况贝叶斯标定 (Multi-Case BO)
# =================================================================
def run_multi_case_calibration():
    client = mph.start()
    
    # 1. 获取目标答案
    truth_data = generate_ground_truth(client)
    
    # 2. 加载模型准备优化
    model = client.load('Regenerator9.5_temp.mph')
    if os.path.exists(LOG_FILE): os.remove(LOG_FILE)
    iter_count = 0
    
    print("\n" + "="*60)
    print(">>> 阶段二：开始盲搜！要求算法同时拟合 4 个工况的 12 个指标...")
    print("="*60)

    def objective_function(alpha_reac, alpha_h, w_coke):
        nonlocal iter_count
        iter_count += 1
        print(f"\n[Iter {iter_count}] 尝试参数 -> reac:{alpha_reac:.2e}, h:{alpha_h:.0f}, coke:{w_coke:.4f}")
        
        # 更新猜测的 alpha
        model.parameter('alpha_reaction', f"{alpha_reac}[m^3/(mol*s)]")
        model.parameter('alpha_h_gs', f"{alpha_h}[W/m^3/K]")
        model.parameter('w_coke_in', f"{w_coke}")
        
        total_loss = 0
        case_results = []
        
        # 循环遍历 4 个 X 工况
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
                
                # 计算相对误差的平方
                err_o2 = ((s_o2 - truth_data[i]['O2_out']) / truth_data[i]['O2_out'])**2
                err_t2 = ((s_t2 - truth_data[i]['T2_out']) / truth_data[i]['T2_out'])**2
                err_t1p = ((s_t1p - truth_data[i]['T1_peak']) / truth_data[i]['T1_peak'])**2
                
                case_loss = err_o2 + err_t2 + err_t1p
                total_loss += case_loss
                
                case_results.extend([s_o2, s_t2, s_t1p, case_loss])
            except Exception as e:
                print(f"  -> Case {i+1} 物理发散!")
                return -1e6 # 严重惩罚
                
        print(f"  -> 4 工况累计 Loss: {total_loss:.4e}")
        
        # 记录日志
        log_entry = [iter_count, alpha_reac, alpha_h, w_coke, total_loss] + case_results
        # 动态生成列名
        cols = ['iter', 'alpha_reac', 'alpha_h', 'w_coke', 'total_loss']
        for i in range(1, 5): cols.extend([f'c{i}_O2', f'c{i}_T2', f'c{i}_T1p', f'c{i}_loss'])
        pd.DataFrame([log_entry], columns=cols).to_csv(LOG_FILE, mode='a', header=not os.path.exists(LOG_FILE), index=False)
        
        return -total_loss

    # 设置贝叶斯优化器
    optimizer = BayesianOptimization(
        f=objective_function,
        pbounds=PBOUNDS,
        random_state=1024
    )
    
    # 开始寻优 (5个随机摸底点，15个高斯过程定向寻找，共20轮)
    optimizer.maximize(init_points=5, n_iter=15)
    
    print("\n" + "="*60)
    print("🎯 多工况标定测试完成！")
    print("【设定的真理参数】: reac=6.00e-3, h=1000, coke=0.0350")
    print(f"【算法找回的参数】: reac={optimizer.max['params']['alpha_reac']:.2e}, " 
          f"h={optimizer.max['params']['alpha_h']:.0f}, "
          f"coke={optimizer.max['params']['w_coke']:.4f}")
    print("="*60)
    
    client.disconnect()

if __name__ == "__main__":
    run_multi_case_calibration()