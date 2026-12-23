import mph
import numpy as np
import pandas as pd
import time
import os

# =================================================================
# 1. 实验参数配置
# =================================================================
MODEL_NAME = 'Regenerator8.mph'
LOG_FILE = 'sensitivity_scan.csv'

# 基准工况 (根据你提供的 Untitled2.txt 整理)
BASELINE = {
    'Q_gas_std': 7769.0,   # m^3/h
    'w_coke_in': 0.0368,   # 3.68%
    'T_gas_in1': 471.3     # degC
}

# 实验设计：每个参数变动两个水平，总共 1(基准) + 3*2 = 7 次模拟
# 变动幅度控制在 10%-20%，确保模型收敛
SCAN_PLAN = [
    # 基准点
    {'tag': 'Baseline', 'Q': 7769.0, 'W': 0.0368, 'T': 471.3},
    
    # 流量扫描 (Q_gas_std)
    {'tag': 'Q_Low',    'Q': 7000.0, 'W': 0.0368, 'T': 471.3},
    {'tag': 'Q_High',   'Q': 8500.0, 'W': 0.0368, 'T': 471.3},
    
    # 积碳量扫描 (w_coke_in)
    {'tag': 'Coke_Low', 'Q': 7769.0, 'W': 0.0300, 'T': 471.3},
    {'tag': 'Coke_High','Q': 7769.0, 'W': 0.0450, 'T': 471.3},
    
    # 进气温度扫描 (T_gas_in1)
    {'tag': 'Temp_Low', 'Q': 7769.0, 'W': 0.0368, 'T': 455.0},
    {'tag': 'Temp_High','Q': 7769.0, 'W': 0.0368, 'T': 485.0}
]

# 结果提取节点映射 (!!! 请在 COMSOL 派生值中核对 av1-av4 的对应关系 !!!)
RESULT_MAP = {
    'gas_o2': 'av1',    # 出口气体浓度 (O2)
    'coke':   'av3',    # 出口焦炭浓度
    't_gas':  'av2',    # 出口气体温度
    't_sol':  'av4'     # 出口固体温度
}

# =================================================================
# 2. 辅助工具
# =================================================================
def extract_val(model, tag):
    try:
        data = model.java.result().numerical(tag).computeResult()
        val = data[0][0]
        return float(val[0]) if hasattr(val, '__len__') else float(val)
    except:
        return np.nan

# =================================================================
# 3. 执行实验
# =================================================================
def run_sensitivity_experiment():
    client = mph.start()
    model = client.load(MODEL_NAME)
    
    if os.path.exists(LOG_FILE): os.remove(LOG_FILE)
    
    print(f"{'Experiment':<12} | {'Status':<10} | {'Time':<6}")
    print("-" * 35)

    for run in SCAN_PLAN:
        start_time = time.time()
        
        # 更新参数 (带单位字符串)
        model.parameter('Q_gas_std', f"{run['Q']}[m^3/h]")
        model.parameter('w_coke_in', f"{run['W']}")
        model.parameter('T_gas_in1', f"{run['T']}[degC]")
        
        try:
            # 清除解以确保从头计算，防止非线性发散
            model.java.sol('sol1').clearSolution()
            model.solve()
            
            # 提取 4 个目标结果
            res = {
                'Experiment': run['tag'],
                'Q_gas_std': run['Q'],
                'w_coke_in': run['W'],
                'T_gas_in1': run['T'],
                'Out_O2':    extract_val(model, RESULT_MAP['gas_o2']),
                'Out_Coke':  extract_val(model, RESULT_MAP['coke']),
                'Out_T_gas': extract_val(model, RESULT_MAP['t_gas']),
                'Out_T_sol': extract_val(model, RESULT_MAP['t_sol']),
                'Solve_Time': round(time.time() - start_time, 1)
            }
            
            # 实时保存到表格
            pd.DataFrame([res]).to_csv(LOG_FILE, mode='a', header=not os.path.exists(LOG_FILE), index=False)
            print(f"{run['tag']:<12} | Success    | {res['Solve_Time']}s")
            
        except Exception as e:
            print(f"{run['tag']:<12} | Failed     | Error")

    client.disconnect()
    print("-" * 35)
    print(f"所有实验完成，结果已存入 {LOG_FILE}")

if __name__ == "__main__":
    run_sensitivity_experiment()