import mph
import numpy as np
import pandas as pd
import time
import os
from bayes_opt import BayesianOptimization

# =================================================================
# 1. 实验配置区
# =================================================================
MODEL_NAME = 'Regenerator9.mph'
LOG_FILE = 'bayesian_finetune_log.csv'

# 目标实验值 (工厂数据)
TARGETS = {
    'O2_out': 0.302,    # av1: 二段出口氧浓度 (M)
    'T1_out': 476.8,    # av7: 一段出口气体温度 (degC)
    'T2_out': 477.3     # av3: 二段出口气体温度 (degC)
}
RESULT_TAGS = {'O2_out': 'av1', 'T1_out': 'av7', 'T2_out': 'av3'}

# 安全参数搜索边界 (避免模型崩溃的微调范围)
PBOUNDS = {
    'alpha_reac': (2.0e-3, 7.5e-3), # 反应速率 (只允许变慢，压低一段峰值温度)
    'alpha_h': (200.0, 1000.0),     # 换热系数
    'w_coke': (0.0300, 0.0370)      # 焦炭质量分数 (适度压低，减少总放热和总耗氧)
}

# =================================================================
# 2. 辅助函数
# =================================================================
def extract_val(model, tag):
    try:
        data = model.java.result().numerical(tag).computeResult()
        val = data[0][0]
        return float(val[0]) if hasattr(val, '__len__') else float(val)
    except:
        return np.nan

# =================================================================
# 3. 目标函数 (Black-box function for BO)
# =================================================================
def run_fast_calibration():
    print("\n" + "="*60)
    print(">>> 启动贝叶斯极速微调 (Single-Objective Fine-tuning)")
    print("="*60)
    
    client = mph.start()
    model = client.load(MODEL_NAME)
    
    if os.path.exists(LOG_FILE): os.remove(LOG_FILE)
    iter_count = 0

    def target_function(alpha_reac, alpha_h, w_coke):
        nonlocal iter_count
        iter_count += 1
        start_time = time.time()
        
        print(f"\n[Iter {iter_count}] 测试参数: reac={alpha_reac:.2e}, h={alpha_h:.0f}, coke={w_coke:.4f}")
        
        # 1. 更新 COMSOL 参数
        model.parameter('alpha_reaction', f"{alpha_reac}[m^3/(mol*s)]")
        model.parameter('alpha_h_gs', f"{alpha_h}[W/m^3/K]")
        model.parameter('w_coke_in', f"{w_coke}")
        
        try:
            # 清除旧解，防止非线性发散
            model.java.sol('sol1').clearSolution()
            model.solve()
            
            # 2. 提取结果
            s_o2 = extract_val(model, RESULT_TAGS['O2_out'])
            s_t1 = extract_val(model, RESULT_TAGS['T1_out'])
            s_t2 = extract_val(model, RESULT_TAGS['T2_out'])
            
            # 3. 计算相对误差平方和 (Loss)
            err_o2 = ((s_o2 - TARGETS['O2_out']) / TARGETS['O2_out'])**2
            err_t1 = ((s_t1 - TARGETS['T1_out']) / TARGETS['T1_out'])**2
            err_t2 = ((s_t2 - TARGETS['T2_out']) / TARGETS['T2_out'])**2
            
            # 为了平衡浓度和温度的权重，直接使用相对误差相加
            total_loss = err_o2 + err_t1 + err_t2
            
            print(f" -> 结果: O2={s_o2:.3f}M, T1={s_t1:.1f}℃, T2={s_t2:.1f}℃ | Loss: {total_loss:.2e}")
            
            # 4. 实时存盘
            log_entry = {
                'iter': iter_count, 'alpha_reac': alpha_reac, 'alpha_h': alpha_h, 'w_coke': w_coke,
                'sim_o2': s_o2, 'sim_t1': s_t1, 'sim_t2': s_t2, 'total_loss': total_loss
            }
            pd.DataFrame([log_entry]).to_csv(LOG_FILE, mode='a', header=not os.path.exists(LOG_FILE), index=False)
            
            # 返回负 Loss（因为 BO 是寻找最大值）
            return -total_loss
            
        except Exception as e:
            print(" -> 求解崩溃! 已惩罚该参数区.")
            return -1e6

    # =================================================================
    # 4. 执行贝叶斯优化
    # =================================================================
    optimizer = BayesianOptimization(
        f=target_function,
        pbounds=PBOUNDS,
        random_state=42 # 固定随机种子，方便复现
    )
    
    # 手动注入目前的基准点作为第 1 个测试点，让算法知道目前的“最佳底线”在哪里
    optimizer.probe(
        params={'alpha_reac': 7.5e-3, 'alpha_h': 1000.0, 'w_coke': 0.0368},
        lazy=True
    )

    print(">>> 正在优化...")
    # init_points=2 意味着除了上面 probe 的 1 个点，算法自己再随机找 2 个点摸底
    # n_iter=7 意味着利用高斯过程去寻找最优解 7 次。总共刚好 10 次模拟！
    optimizer.maximize(init_points=2, n_iter=17)

    print("\n" + "="*60)
    print("标定完成！最佳参数组合：")
    print(optimizer.max['params'])
    print(f"最小 Loss: {-optimizer.max['target']:.4e}")
    print("="*60)
    
    client.disconnect()

if __name__ == "__main__":
    run_fast_calibration()