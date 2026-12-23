import mph
import numpy as np
import pandas as pd
import time
import os
from scipy.optimize import minimize

TARGETS = {
    'c_O2_out2': 0.3026,
    'T_out2': 80
}

# 待优化参数的初始猜测值: [Velocity, Coke, Param3]
x0 = [0.22, 0.035, 450.0] 

# 参数名称
PARAM_NAMES = ['Velocity_Inward', 'w_coke_in', 'T_gas_in1'] 

# 参数单位
PARAM_UNITS = ['[m/s]', '', '[degC]']

# 结果保存文件
RESULT_FILE = 'calibration_optimization_log.csv'

# 全局变量
history = []

def get_unique_filename(base_name):
    if not os.path.exists(base_name): return base_name
    name, ext = os.path.splitext(base_name)
    c = 1
    while True:
        new = f"{name}_{c}{ext}"
        if not os.path.exists(new): return new
        c += 1

def extract_scalar(data):
    val = data
    for _ in range(5):
        if hasattr(val, '__getitem__') and not isinstance(val, (str, bytes)):
            if len(val) > 0:
                val = val[0]
            else:
                return None
        else:
            break
    
    try:
        return float(val)
    except:
        return None

def get_unique_filename(base_name):
    if not os.path.exists(base_name): return base_name
    name, ext = os.path.splitext(base_name)
    c = 1
    while True:
        new = f"{name}_{c}{ext}"
        if not os.path.exists(new): return new
        c += 1

# 初始化
core_count = 4
client = mph.start(cores=core_count)
model = client.load('Regenerator7.5.mph')
print("模型加载成功")

def comsol_objective_function(x):
    iter_start = time.time()
    
    # 设置参数
    current_params = {}
    for i, name in enumerate(PARAM_NAMES):
        val_str = f"{x[i]}{PARAM_UNITS[i]}"
        model.parameter(name, val_str)
        current_params[name] = x[i]
        
    print(f"\n>>> 迭代开始: {current_params}")
    
    try:
        # 求解
        model.solve()
        
        # 提取结果
        raw_av1 = model.java.result().numerical("av1").computeResult()
        val_o2 = extract_scalar(raw_av1)
        raw_av2 = model.java.result().numerical("av2").computeResult()
        val_temp = extract_scalar(raw_av2)
        
        # 计算误差: Loss = ((Sim - Target)/Target)^2
        error_o2 = ((val_o2 - TARGETS['c_O2_out2']) / TARGETS['c_O2_out2']) ** 2
        error_temp = ((val_temp - TARGETS['T_out2']) / TARGETS['T_out2']) ** 2
        total_error = error_o2 + error_temp
        
        print(f"   -> 模拟结果: O2={val_o2:.5f} C={val_temp:.5f}")
        print(f"   -> 当前误差: {total_error:.6f}")
        
        # 记录数据
        record = current_params.copy()
        record.update({
            'Sim_O2': val_o2,
            'Sim_T': val_temp,
            'Error': total_error,
            'Duration': time.time() - iter_start
        })
        history.append(record)
        
        # 保存
        pd.DataFrame(history).to_csv(RESULT_FILE, index=False)
        
        return total_error

    except Exception as e:
        print(f"   计算失败: {e}")
        return 1e9

try:
    # 使用 Nelder-Mead 算法
    res = minimize(
        comsol_objective_function, 
        x0, 
        method='Nelder-Mead', 
        options={'disp': True, 'xatol': 1e-2}
    )
except OptimizationSuccess:
    print(f"最优参数: {res.x}")
    print(f"最小误差: {res.fun}")
except RunLimitReached:
    print("达到计算次数上限")
except KeyboardInterrupt:
    print("手动停止")
    
finally:
    client.disconnect()
    # 保存结果
    final_name = get_unique_filename('calibration_final_optimized.csv')
    pd.DataFrame(history).to_csv(final_name, index=False)
    print(f"数据已保存至 {final_name}")