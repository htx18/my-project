import mph
import pandas as pd
import multiprocessing
import time
import sys

# ================= 配置区域 =================
# 1. 进气速度：根据 source 40 和 source 1 的差异，覆盖 0.15 到 0.25 范围
velocities = ['0.18[m/s]', '0.20[m/s]', '0.22[m/s]']

# 2. 积碳量：覆盖 3.68% (设计值) 到 4.7% (DCS值) 的范围
coke_contents = ['0.037', '0.042', '0.047']

# 固定的颗粒半径 (根据 source 41, 平均 1.7mm -> r=0.85mm)
fixed_r_pe = '0.85e-3[m]'

data_collected = []
# ===========================================

core_count = multiprocessing.cpu_count()
print(f"CPU核心数: {core_count}")

# 记录总开始时间
total_start = time.time()

client = mph.start(cores=core_count)
print("Comsol 客户端启动成功")

try:
    model = client.load('Regenerator7.5.mph')
    print("模型加载成功")
    
    # 预先设置好不动的参数
    model.parameter('r_pe', fixed_r_pe)

    for v in velocities:
        for coke in coke_contents:
            iter_start = time.time()
            
            print(f"\n>>> 正在计算: Velocity={v}, Coke_in={coke} ...")
            
            # 修改参数
            model.parameter('Velocity_Inward', str(v))
            model.parameter('w_coke_in', str(coke))
            
            try:
                # 求解
                model.solve()
                
                # 检查是否生成了解 (这是 mph 库的一个特性，防止假死)
                if not model.solutions():
                    print("   [错误] 求解未生成 Solution，跳过。")
                    continue
                
                print("   -> 求解完成，正在通过 Java 接口提取数据...")
                
                # =======================================================
                # 【核心修复】：使用 Java 层提取派生值 (Derived Values)
                # =======================================================
                # 1. 获取 Results -> Numerical 中的 av1 节点
                # 确保你在 COMSOL GUI 里已经建立了一个叫 "av1" 的派生值节点
                # (例如：派生值 -> 平均值 -> 选择二段出口边界 -> 表达式 c_O2)
                node_av1 = model.java.result().numerical("av1")
                
                # 2. 强制计算该节点结果
                # computeResult() 返回一个 double[][] 二维数组
                result_matrix = node_av1.computeResult()
                
                # 3. 提取标量值 (取第一行第一列)
                if len(result_matrix) > 0 and len(result_matrix[0]) > 0:
                    val_o2 = result_matrix[0][0]
                else:
                    val_o2 = None
                    print("   [警告] av1 返回了空数据")

                # =======================================================

                iter_end = time.time()
                duration = iter_end - iter_start
                
                print(f"   -> 提取结果: c_O2_out2 = {val_o2}")
                print(f"   -> 本次耗时: {duration:.2f} 秒")
                
                data_collected.append({
                    'Velocity_Inward': v,
                    'w_coke_in': coke,
                    'c_O2_out2_sim': val_o2, # 模拟值
                    'duration': duration
                })

                # 实时保存，防止跑了一半崩了数据全丢
                df_temp = pd.DataFrame(data_collected)
                df_temp.to_csv('calibration_results_temp.csv', index=False)

            except Exception as e:
                print(f"   [异常中断] 本组参数计算失败: {e}")
                # 打印详细报错以便调试，但不中断整个循环
                import traceback
                traceback.print_exc()
                continue

    # 循环结束，保存最终结果
    df = pd.DataFrame(data_collected)
    df.to_csv('calibration_results_final.csv', index=False)
    
    total_end = time.time()
    print(f"\n全部任务完成。总耗时: {(total_end - total_start)/60:.2f} 分钟")
    print(df)

finally:
    # 确保断开连接，释放 License
    if 'client' in locals():
        client.disconnect()
    input("按回车键退出...")