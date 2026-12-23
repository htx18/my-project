import os
import time
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import mph
import itertools
import warnings

warnings.filterwarnings('ignore')

# 工作目录设置与图表字体全局配置
os.chdir(os.path.dirname(os.path.abspath(__file__)))
plt.rcParams['font.sans-serif'] = ['SimHei', 'Microsoft YaHei']
plt.rcParams['axes.unicode_minus'] = False 

def extract_val(m, tag):
    """提取 COMSOL Derived Values 中的标量计算结果 (如 av2, av3)"""
    try:
        v = m.java.result().numerical(tag).computeResult()[0][0]
        return float(v[0]) if hasattr(v, '__len__') else float(v)
    except:
        return np.nan

def extract_pev(m, tag):
    """提取 COMSOL Derived Values 中的探针数组结果 (如 pev1)"""
    try:
        raw = m.java.result().numerical(tag).computeResult()[0][-1]
        return [float(v) for v in raw]
    except:
        return []

def main():
    print(">>> 正在启动 COMSOL 后台客户端 (请耐心等待)...")
    client = mph.start()
    
    model_path = 'Regenerator14.mph'
    print(f">>> 正在加载模型: {model_path}")
    model = client.load(model_path)
    
    # 1. 定义 3 个核心几何参数的扫描范围 (圆柱床层)
    Ra1_list = [0.22, 0.25, 0.28]   # 内侧筛网半径
    Ra2_list = [0.50, 0.55, 0.60]   # 外侧筛网半径
    H1_list  = [1.35, 1.41, 1.47]   # 单段床层高度
    
    # 生成笛卡尔积，全空间扫描
    all_cases = list(itertools.product(Ra1_list, Ra2_list, H1_list))
    total_runs = len(all_cases)
    
    results_file = 'geometry_sweep_cylindrical.csv'
    
    # 初始化日志文件头
    if not os.path.exists(results_file):
        with open(results_file, 'w') as f:
            f.write("Run_ID,Ra1_m,Ra2_m,Bed_Thickness_m,H1_m,Tgas_out_C,Max_Probe_Temp_C,Decoke_Rate_wt,Solve_Time_s\n")
            
    print(f">>> 计划扫描 {total_runs} 组几何组合...")
    
    # 物理常数 (用于计算脱碳率，保持与前代码一致，采用化验单含碳量)
    RHO_B = 560.0
    M_C = 0.012
    W_COKE_IN = 0.03916 # LIMS 化验单数据 3.916 wt%
    c_coke_in = RHO_B * W_COKE_IN / M_C
    
    run_id = 1
    extracted_data = []
    
    for ra1, ra2, h1 in all_cases:
        bed_thickness = ra2 - ra1
        
        # 物理拦截机制：如果床层厚度过小（如 < 0.15m）或出现负数，直接跳过以防几何自相交报错
        if bed_thickness < 0.15:
            print(f"\n--- [Run {run_id}/{total_runs}] 跳过: Ra1={ra1}, Ra2={ra2} (床层过薄 {bed_thickness:.2f}m) ---")
            run_id += 1
            continue
            
        print(f"\n--- [Run {run_id}/{total_runs}] 求解几何: Ra1={ra1}, Ra2={ra2} (厚度={bed_thickness:.2f}m), H1={h1} ---")
        
        # 推送全局几何参数
        model.parameter('Ra1', f'{ra1} [m]')
        model.parameter('Ra2', f'{ra2} [m]')
        model.parameter('H1', f'{h1} [m]')
        
        start_time = time.time()
        
        try:
            print("    正在重构几何、划分网格...")
            model.build()
            model.mesh()
            
            print("    正在求解多物理场...")
            model.java.sol('sol1').clearSolution()
            model.solve()
            solve_time = time.time() - start_time
            
            Tgas_out = extract_val(model, 'av3')
            c_coke_out = extract_val(model, 'av2')
            
            # 提取探针阵列寻找最高温热点
            all_probes = extract_pev(model, 'pev1')
            max_probe_temp = max(all_probes) if len(all_probes) > 0 else np.nan
            
            # 转化脱碳率
            decoke_tot = (c_coke_in - c_coke_out) / c_coke_in if not np.isnan(c_coke_out) else np.nan
            
            print(f"    ✅ 求解成功，耗时 {solve_time:.1f}s | 总排气温: {Tgas_out:.1f}℃ | 最高热点: {max_probe_temp:.1f}℃ | 脱碳率: {decoke_tot*100:.2f}%")
            
            # 实时数据落盘
            with open(results_file, 'a') as f:
                f.write(f"{run_id},{ra1},{ra2},{bed_thickness:.2f},{h1},{Tgas_out:.2f},{max_probe_temp:.2f},{decoke_tot:.4f},{solve_time:.1f}\n")
            
            extracted_data.append({
                'Ra1': ra1, 'Ra2': ra2, 'Bed_Thickness': bed_thickness, 'H1': h1, 
                'Tgas_out': Tgas_out, 'Max_Probe_Temp': max_probe_temp, 'Decoke': decoke_tot
            })
            
        except Exception as e:
            # 捕获并记录失败，如几何奇异性或收敛发散
            print(f"    ❌ 求解失败: {str(e).splitlines()[0]}")
            with open(results_file, 'a') as f:
                f.write(f"{run_id},{ra1},{ra2},{bed_thickness:.2f},{h1},NaN,NaN,NaN,NaN\n")
        
        run_id += 1
            
    print("\n>>> 扫描完毕，正在生成汇总分析图...")
    df_res = pd.DataFrame(extracted_data).dropna()
    
    if not df_res.empty:
        # 工程化视图：将床层厚度 (Ra2 - Ra1) 作为 X 轴，考察对热点温度的影响
        # 聚合相同床层厚度与高度的数据（如果 Ra1, Ra2 组合有重复的厚度）
        grouped = df_res.groupby(['Bed_Thickness', 'H1'])['Max_Probe_Temp'].mean().unstack()
        
        plt.figure(figsize=(10, 6))
        
        # 绘制不同高度下，床层厚度对温度的影响
        colors = ['#1f77b4', '#ff7f0e', '#2ca02c', '#d62728', '#9467bd']
        for i, h_val in enumerate(grouped.columns):
            plt.plot(grouped.index, grouped[h_val], marker='o', linewidth=2.5, 
                     color=colors[i % len(colors)], label=f'Bed height = {h_val} m')
            
        # 图表美化与标题规范
        plt.title('Effect of bed thickness and height on maximum probe temperature', fontsize=15, fontweight='bold', pad=15)
        plt.xlabel('Bed thickness (Ra2 - Ra1) [m]', fontsize=13)
        plt.ylabel('Maximum probe temperature (℃)', fontsize=13)
        
        # 优化网格辅助线
        plt.grid(True, which='major', linestyle='-', alpha=0.6)
        plt.grid(True, which='minor', linestyle=':', alpha=0.3)
        plt.minorticks_on()
        
        plt.legend(title='Geometric height (H1)', fontsize=11, title_fontsize=12, loc='best')
        
        plt.tight_layout()
        plt.savefig('Bed_Thickness_Optimization.png', dpi=300, bbox_inches='tight')
        print("✅ 敏感性分析图表已生成：'Bed_Thickness_Optimization.png'")
    else:
        print("⚠️ 警告：所有算例均未成功提取数据，图表未生成。请检查 COMSOL 模型结构或参数限制。")
        
    client.disconnect()
    print(">>> COMSOL 客户端已断开，自动化任务结束。")

if __name__ == '__main__':
    main()