import mph
import numpy as np
import pandas as pd
import time
import os
from bayes_opt import BayesianOptimization

# 配置区
ALPHA_NAMES = ['rho_pe', 'alpha_h_gs']
ALPHA_TRUE_VALS = [0.68, 100.0]
ALPHA_UNITS = ['[g/cm^3]', '[W/m^3/K]']

# 定义搜索空间：贝叶斯优化会在这个范围内寻找最优解
# 建议范围包含真值，且避开已知的物理崩溃极值
PBOUNDS = {
    'rho_pe': (0.40, 0.70),      # 颗粒密度范围，下限必须大于堆积密度 0.56
    'alpha_h_gs': (50.0, 300.0)  # 气固换热系数范围
}

TEST_CASES = [
    {'Q_gas': '7000[m^3/h]', 'T_in': '460[degC]'},
    {'Q_gas': '7769[m^3/h]', 'T_in': '471.3[degC]'},
    # {'Q_gas': '8500[m^3/h]', 'T_in': '485[degC]'}
]

PARAM_MAP = {'Q_param': 'Q_gas_std', 'T_param': 'T_gas_in1'}
RESULT_MAP = {'O2': 'av1', 'T': 'av2'}
LOG_FILE = 'bayesian_twin_test_log.csv'

def extract_scalar(java_data):
    try:
        val = java_data[0][0]
        return float(val[0]) if hasattr(val, '__len__') else float(val)
    except:
        return float(np.array(java_data).flatten()[0])

def run_bayesian_optimization():
    total_start = time.time()
    client = mph.start()
    model = client.load('Regenerator7.5.mph')
    
    # 步骤 1: 生成标准答案
    print("\n" + "="*60)
    print(">>> 步骤 1: 生成标准答案")
    print("-" * 60)
    
    ground_truth_y = []
    for i, name in enumerate(ALPHA_NAMES):
        model.parameter(name, f"{ALPHA_TRUE_VALS[i]:.8e}{ALPHA_UNITS[i]}")
    
    for i, case in enumerate(TEST_CASES):
        model.parameter(PARAM_MAP['Q_param'], case['Q_gas'])
        model.parameter(PARAM_MAP['T_param'], case['T_in'])
        model.solve()
        o2 = extract_scalar(model.java.result().numerical(RESULT_MAP['O2']).computeResult())
        temp = extract_scalar(model.java.result().numerical(RESULT_MAP['T']).computeResult())
        ground_truth_y.append({'o2': o2, 'temp': temp})
        print(f"工况 {i+1} | 标准结果: O2={o2:.6f}, Temp={temp:.2f}")

    # 步骤 2: 定义目标函数
    # 贝叶斯优化默认执行最大化，因此我们需要返回负的误差值
    if os.path.exists(LOG_FILE): os.remove(LOG_FILE)
    iter_count = 0

    def target_function(rho_pe, alpha_h_gs):
        nonlocal iter_count
        iter_count += 1
        iter_start = time.time()
        
        # 实时打印尝试的参数
        print(f"\n[迭代 {iter_count}] 采样点: rho_pe={rho_pe:.4f}, alpha_h={alpha_h_gs:.2f}")
        
        # 参数映射
        current_params = {'rho_pe': rho_pe, 'alpha_h_gs': alpha_h_gs}
        for name, val in current_params.items():
            unit = ALPHA_UNITS[ALPHA_NAMES.index(name)]
            model.parameter(name, f"{val:.8e}{unit}")
        
        total_loss = 0
        
        for i, case in enumerate(TEST_CASES):
            print(f"  -> 工况 {i+1} 模拟中...", end="", flush=True)
            model.parameter(PARAM_MAP['Q_param'], case['Q_gas'])
            model.parameter(PARAM_MAP['T_param'], case['T_in'])
            
            try:
                model.java.sol('sol1').clearSolution()
                model.solve()
                
                s_o2 = extract_scalar(model.java.result().numerical(RESULT_MAP['O2']).computeResult())
                s_t = extract_scalar(model.java.result().numerical(RESULT_MAP['T']).computeResult())
                
                err = ((s_o2 - ground_truth_y[i]['o2'])/ground_truth_y[i]['o2'])**2 + \
                      ((s_t - ground_truth_y[i]['temp'])/ground_truth_y[i]['temp'])**2
                total_loss += err
                
                print(f" 完成. (单点Loss: {err:.4e})")
                
                # 实时存盘
                log_entry = {
                    'iter': iter_count, 'case': i+1,
                    'rho_pe': rho_pe, 'alpha_h': alpha_h_gs,
                    'sim_o2': s_o2, 'sim_t': s_t, 'total_loss': total_loss
                }
                pd.DataFrame([log_entry]).to_csv(LOG_FILE, mode='a', header=not os.path.exists(LOG_FILE), index=False)
                
            except:
                print(" 崩溃! 触发物理不稳定区.")
                return -1e10 # 返回一个极小的负值作为惩罚

        print(f"  汇总 | 总误差: {total_loss:.6e} | 耗时: {time.time()-iter_start:.1f}s")
        return -total_loss

    # 步骤 3: 运行贝叶斯优化
    print("\n" + "="*60)
    print(">>> 步骤 2: 开始贝叶斯优化标定")
    print("-" * 60)
    
    optimizer = BayesianOptimization(
        f=target_function,
        pbounds=PBOUNDS,
        random_state=1,
    )

    # 先进行 5 次随机探索，再进行 20 次引导性优化
    optimizer.maximize(
        init_points=5,
        n_iter=20,
    )

    print("\n" + "!"*60)
    print("标定回收测试终了")
    print(f"真值: {ALPHA_TRUE_VALS}")
    print(f"最佳找回值: {optimizer.max['params']}")
    print(f"总耗时: {(time.time()-total_start)/60:.2f} 分钟")
    
    client.disconnect()

if __name__ == "__main__":
    run_bayesian_optimization()