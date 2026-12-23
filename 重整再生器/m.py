import mph
import pandas as pd
import time
import itertools
import os

# ================= 配置区域 (请根据需要调整范围) =================
# 1. 进气速度 (Velocity_Inward) [m/s]
# 之前的优化结果暗示需要更大流速，建议范围：
v_range = [0.20, 0.22, 0.24] 

# 2. 积碳量 (w_coke_in) [小数]
# 之前的优化结果暗示需要更低积碳，建议范围：
c_range = [0.035, 0.040, 0.045]

# 3. 进气温度 (T_gas_in1) [degC]
# 围绕设计值 458 左右波动
t_range = [450, 460, 470]

# 文件保存名
RESULT_FILE = 'scan_3params_2targets.csv'
# ==============================================================

def run_scan():
    # 生成 3x3x3 = 27 组参数组合
    param_combinations = list(itertools.product(v_range, c_range, t_range))
    total_steps = len(param_combinations)
    
    print(f"Plan: 准备执行 {total_steps} 次计算 (3x3x3 Grid Scan)")
    print(f"Velocity: {v_range}")
    print(f"Coke:     {c_range}")
    print(f"Temp:     {t_range}")
    print("-" * 40)

    # 启动 Comsol
    core_count = 4
    client = mph.start(cores=core_count)
    print("Comsol Client Connected.")
    
    try:
        model = client.load('Regenerator7.5.mph')
        print("Model Loaded Successfully.")
        
        data_log = []
        
        for idx, (v, c, t) in enumerate(param_combinations):
            print(f"\n>>> [进度 {idx+1}/{total_steps}] 正在计算: V={v}, Coke={c}, T={t}")
            step_start = time.time()
            
            # 1. 设置参数
            model.parameter('Velocity_Inward', f"{v}[m/s]")
            model.parameter('w_coke_in', f"{c}")
            model.parameter('T_gas_in1', f"{t}[degC]")
            
            try:
                # 2. 求解
                model.solve()
                
                # 3. 提取结果 (双目标)
                # ---------------------------------------------------------
                # 请确保 Comsol "派生值" 中有 av1 (O2) 和 av2 (温度)
                # ---------------------------------------------------------
                
                # 提取 Target 1: O2 浓度
                # 如果 av1 不存在或计算失败，设为 None
                try:
                    val_o2 = model.java.result().numerical("av1").computeResult()[0][0]
                except Exception:
                    val_o2 = None
                    print("   [警告] 无法提取 av1 (O2)")

                # 提取 Target 2: 出口温度
                # 如果 av2 不存在，尝试提取 av1 (防止有些用户没设 av2)，或者报错
                try:
                    val_temp = model.java.result().numerical("av2").computeResult()[0][0]
                except Exception:
                    val_temp = None
                    print("   [警告] 无法提取 av2 (Temp)，请检查 Comsol 派生值节点")

                duration = time.time() - step_start
                print(f"   -> 结果: O2={val_o2}, Temp={val_temp} (耗时 {duration:.1f}s)")
                
                # 4. 记录数据
                data_log.append({
                    'id': idx + 1,
                    'Velocity_Inward': v,
                    'w_coke_in': c,
                    'T_gas_in1': t,
                    'Result_O2': val_o2,
                    'Result_Temp': val_temp,
                    'Duration': duration
                })
                
                # 每次计算完立即保存，防止中途崩溃丢失数据
                pd.DataFrame(data_log).to_csv(RESULT_FILE, index=False)
                
            except Exception as e:
                print(f"   [Error] 计算步骤 {idx+1} 失败: {e}")
                # 即使失败也记录一下，避免序号错乱
                data_log.append({
                    'id': idx + 1,
                    'Velocity_Inward': v,
                    'w_coke_in': c,
                    'T_gas_in1': t,
                    'Result_O2': None,
                    'Result_Temp': None,
                    'Duration': 0,
                    'Error': str(e)
                })
                pd.DataFrame(data_log).to_csv(RESULT_FILE, index=False)
                continue

        print(f"\n全部完成！数据已保存至 {RESULT_FILE}")

    finally:
        client.disconnect()
        print("Comsol Client Disconnected.")

if __name__ == "__main__":
    run_scan()