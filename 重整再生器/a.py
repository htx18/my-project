import mph
import numpy as np
import pandas as pd
import time
import os
from scipy.optimize import minimize


ALPHA_NAMES = ['rho_pe', 'alpha_h_gs']
ALPHA_TRUE_VALS = [0.68, 100.0]
ALPHA_UNITS = ['[g/cm^3]', '[W/m^3/K]']

# [需核对] 手动调整后的安全初值 (避开 rho_pe <= 0.56 的崩溃区)
ALPHA_GUESS = [0.80, 150.0] 

# [需核对] 定义工况 X 的选取 (改变流量 Q_gas_std 和 温度 T_gas_in1)
TEST_CASES = [
    {'Q_gas': '7000[m^3/h]', 'T_in': '460[degC]'},
    {'Q_gas': '7769[m^3/h]', 'T_in': '471.3[degC]'}, # 您的基准工况
    {'Q_gas': '8500[m^3/h]', 'T_in': '485[degC]'}
]

# 参数名映射 (基于您提供的参数表)
PARAM_MAP = {
    'Q_param': 'Q_gas_std',   # 流量参数名
    'T_param': 'T_gas_in1',   # 进口温度参数名
    'rho_b': 560              # 堆积密度常量，用于边界检查
}

# 结果提取节点 (派生值 Tag)
RESULT_MAP = {
    'O2': 'av1',   # 二段出口氧浓度
    'T': 'av2'     # 二段出口温度
}

LOG_FILE = 'twin_test_rho_pe_log.csv'

# =================================================================
# 2. 辅助工具
# =================================================================
def extract_scalar(java_data):
    try:
        val = java_data[0][0]
        return float(val[0]) if hasattr(val, '__len__') else float(val)
    except:
        return float(np.array(java_data).flatten()[0])

# =================================================================
# 3. 主程序逻辑
# =================================================================
def run_twin_test():
    total_start = time.time()
    client = mph.start()
    model = client.load('Regenerator7.5.mph') 
    
    # --- 步骤 1: 生成标准答案 (详细日志模式) ---
    print("\n" + "="*70)
    print(">>> 步骤 1: 生成标准答案 (Standard Data Generation)")
    print("="*70)
    print(f"设定 Alpha 真值: {dict(zip(ALPHA_NAMES, ALPHA_TRUE_VALS))}")
    print("-" * 70)
    
    ground_truth_y = []
    # 设置真值
    for i, name in enumerate(ALPHA_NAMES):
        model.parameter(name, f"{ALPHA_TRUE_VALS[i]:.8e}{ALPHA_UNITS[i]}")
    
    for i, case in enumerate(TEST_CASES):
        step_start = time.time()
        print(f"工况 {i+1} | 输入(X): Q={case['Q_gas']}, T={case['T_in']}")
        model.parameter(PARAM_MAP['Q_param'], case['Q_gas'])
        model.parameter(PARAM_MAP['T_param'], case['T_in'])
        
        model.solve()
        
        o2 = extract_scalar(model.java.result().numerical(RESULT_MAP['O2']).computeResult())
        temp = extract_scalar(model.java.result().numerical(RESULT_MAP['T']).computeResult())
        ground_truth_y.append({'o2': o2, 'temp': temp})
        
        print(f"       | 结果(Y): O2={o2:.6f}, Temp={temp:.2f} | 耗时: {time.time()-step_start:.2f}s")

    # --- 步骤 2: 标定回收测试 ---
    print("\n" + "="*70)
    print(">>> 步骤 2: 开始标定回收测试 (rho_pe 模式)")
    print("="*70)
    
    if os.path.exists(LOG_FILE): os.remove(LOG_FILE)
    iter_count = 0
    best_loss = 1e12

    def objective_function(x):
        nonlocal iter_count, best_loss
        iter_count += 1
        iter_start = time.time()
        
        # 1. 实时打印当前尝试的参数
        print(f"\n[迭代 {iter_count}] 尝试参数: {x.tolist()}")
        
        # 2. 物理边界保护
        # 颗粒密度 rho_pe 必须大于堆积密度 rho_b (0.56 g/cm^3)，否则孔隙率为负，必崩
        if x[0] <= 0.58: 
            print("  [拦截] rho_pe 过低会导致孔隙率为负，已惩罚优化器调头")
            return 1e12
        if x[1] <= 0: 
            return 1e12

        # 3. 更新模型
        for i, name in enumerate(ALPHA_NAMES):
            model.parameter(name, f"{x[i]:.8e}{ALPHA_UNITS[i]}")
        
        total_loss = 0
        
        for i, case in enumerate(TEST_CASES):
            # 立即反馈当前工况，解决静默感
            print(f"  -> 工况 {i+1} 求解中...", end="", flush=True)
            
            model.parameter(PARAM_MAP['Q_param'], case['Q_gas'])
            model.parameter(PARAM_MAP['T_param'], case['T_in'])
            
            try:
                model.java.sol('sol1').clearSolution()
                model.solve()
                
                s_o2 = extract_scalar(model.java.result().numerical(RESULT_MAP['O2']).computeResult())
                s_t = extract_scalar(model.java.result().numerical(RESULT_MAP['T']).computeResult())
                
                # 计算相对误差
                err = ((s_o2 - ground_truth_y[i]['o2'])/ground_truth_y[i]['o2'])**2 + \
                      ((s_t - ground_truth_y[i]['temp'])/ground_truth_y[i]['temp'])**2
                total_loss += err
                
                # 实时输出该工况偏差
                print(f" 完成. (O2误差: {s_o2 - ground_truth_y[i]['o2']:.2e})")
                
                # 实时存盘：即便只算完一个工况也记录，防止中途崩溃
                log_entry = {
                    'iter': iter_count, 'case': i+1,
                    'rho_pe': x[0], 'alpha_h': x[1],
                    'sim_o2': s_o2, 'sim_t': s_t, 'loss_so_far': total_loss
                }
                pd.DataFrame([log_entry]).to_csv(LOG_FILE, mode='a', header=not os.path.exists(LOG_FILE), index=False)
                
            except Exception as e:
                print(f" 崩溃! 可能是物理失稳. 已标记极大误差.")
                return 1e10

        # 判断优化方向
        status = "【改善】" if total_loss < best_loss else "【恶化】"
        if total_loss < best_loss: best_loss = total_loss
        
        print(f"  汇总 | 总 Loss: {total_loss:.6e} | {status} | 耗时: {time.time()-iter_start:.1f}s")
        return total_loss

    # 4. 启动优化
    # 使用 Nelder-Mead 直接对物理量搜索，调大容差以应对计算慢的问题
    res = minimize(
        objective_function, 
        ALPHA_GUESS, 
        method='Nelder-Mead', 
        options={'xatol': 1e-4, 'fatol': 1e-6, 'adaptive': True}
    )

    print("\n" + "!"*70)
    print("标定回收测试终了")
    print(f"真值: {ALPHA_TRUE_VALS}")
    print(f"回收: {res.x.tolist()}")
    print("!"*70)
    
    client.disconnect()

if __name__ == "__main__":
    run_twin_test()