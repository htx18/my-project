import mph
import pandas as pd
import multiprocessing

velocities = ['0.15[m/s]', '0.2[m/s]', '0.25[m/s]']
radii = ['8e-4[m]', '1e-3[m]', '1.2e-3[m]']

data_collected = []

core_count = multiprocessing.cpu_count()
print(f"CPU核心数: {core_count}")

client = mph.start(cores=core_count)

model = client.load('Regenerator7.5.mph')
print("模型加载成功")

try:
	for v in velocities:
		for r in radii:
			print(f"正在计算: Velocity_Inward={v}, r_pe={r} ...")
            
			model.parameter('Velocity_Inward', str(v))
			model.parameter('r_pe', r)

			print("parameter")
            
			# 1. 强制求解
			model.solve()
			
			# 2. 检查是否有解
			if not model.solutions():
				print("   [错误] 没有生成解")
				continue 

			print("   -> 求解完成，开始提取数据")

			
			# 获取 av1 节点对象
			av_node = model.java.result().numerical("av1")
			
			# 计算并获取结果 (返回的是 Java 的 double[][])
			# 注意：如果 av1 尚未计算，这一步会自动计算
			java_result = av_node.computeResult()
			
			# 提取数值 (假设 av1 只是一个标量)
			val = java_result[0][0]

			print(f"   -> 提取成功: {val}")
		
			data_collected.append({
				'Velocity_Inward': v,
				'r_pe': r,
				'c_O2_in2': val
			})

			df = pd.DataFrame(data_collected)
			df.to_csv('experiment_results.csv', index=False)
			print("\n结果已保存为 'experiment_results.csv'")
			print(df)

finally:
	client.disconnect()
	input()