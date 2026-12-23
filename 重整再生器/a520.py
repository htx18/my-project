import mph
import numpy as np
import pandas as pd
import os
import time
from datetime import datetime
from scipy.stats import qmc

os.chdir(os.path.dirname(os.path.abspath(__file__)))

# =================================================================
# 1. 基础参数与常数配置
# =================================================================
MODEL_NAME = 'Regenerator13.mph'
OUTPUT_FILE = 'padsim_dataset_10params_10000.csv'
N_SAMPLES = 10000

P_ABS = 300000.0   
R_CONST = 8.314
RHO_B = 560.0        # 催化剂堆积密度 kg/m^3
M_C = 0.012          # 碳的摩尔质量 kg/mol

# =================================================================
# 2. LHS 采样边界定义 (共 10 个参数)
# =================================================================
BOUNDS = {
    # --- 本征物理参数 ---
    'alpha_reac':  [8.94e-3, 13.4e-3],        # 基准值 11.18e-3, 浮动 ±20%
    'alpha_h_gs':  [3080.0, 4620.0],          # 基准值 3850, 浮动 ±20%
    'E_a':         [-143000.0, -117000.0],    # 基准值 -130000, 浮动 ±10%

    # --- 操作条件参数 ---
    'Q_gas_meas':  [6800.0, 11300.0],         # 基准值 9073.1, 浮动 ±25%
    'T_gas_in':    [451.0, 491.0],            # 基准值 471.0, 绝对波动 ±20℃
    'T_sol_in':    [430.7, 470.7],            # 基准值 450.7, 绝对波动 ±20℃
    'T_bed2_in':   [448.3, 488.3],            # 基准值 468.3, 绝对波动 ±20℃ (二段入口设定气温)
    'y_O2_meas':   [0.0042, 0.0080],          # 基准值 0.0061, 浮动 ±30%
    'w_coke_meas': [0.0260, 0.0485],          # 基准值 0.0373, 浮动 ±30%
    'M_cat':       [370.0, 620.0]             # 基准值 495.4, 浮动 ±25%
}

# =================================================================
# 3. 辅助函数定义
# =================================================================
def generate_lhs_samples(n_samples, bounds):
    dim = len(bounds)
    sampler = qmc.LatinHypercube(d=dim, seed=42)
    sample_unit = sampler.random(n=n_samples)
    l_bounds = [bounds[k][0] for k in bounds.keys()]
    u_bounds = [bounds[k][1] for k in bounds.keys()]
    samples_scaled = qmc.scale(sample_unit, l_bounds, u_bounds)
    return pd.DataFrame(samples_scaled, columns=bounds.keys())

def extract_single_val(model, tag):
    try:
        val = model.java.result().numerical(tag).computeResult()[0][0]
        return float(val[0]) if hasattr(val, '__len__') else float(val)
    except Exception:
        return np.nan

def extract_max_node(model, tag):
    """提取 max 节点的 1*3 向量，返回 (温度值, 原始Z坐标)"""
    try:
        raw = model.java.result().numerical(tag).computeResult()[0]
        val_array = raw[-1] if hasattr(raw[0], '__len__') else raw
        return float(val_array[0]), float(val_array[2])
    except Exception:
        return np.nan, np.nan

def calc_o2_fraction(c_o2, t_celsius):
    if pd.isna(c_o2) or pd.isna(t_celsius): return np.nan
    return float(c_o2 * (R_CONST * (t_celsius + 273.15)) / P_ABS)

def save_to_csv_discard_on_lock(record, filepath):
    try:
        pd.DataFrame([record]).to_csv(filepath, mode='a', header=not os.path.exists(filepath), index=False)
        return True
    except PermissionError:
        return False

# =================================================================
# 4. 主循环计算流
# =================================================================
def run_batch_generation():
    print(f"--- Padsim 代理模型数据集生成任务启动 ---")
    print(f"目标总样本量: {N_SAMPLES}")
    print(f"数据集存储路径: {OUTPUT_FILE}")
    
    # 初始化文件保护逻辑
    if os.path.exists(OUTPUT_FILE):
        while True:
            try:
                os.remove(OUTPUT_FILE)
                break
            except PermissionError:
                current_time = datetime.now().strftime("%H:%M:%S")
                print(f"[{current_time}] 初始清理受阻: 文件 {OUTPUT_FILE} 被 Excel 打开。请关闭该文件以正式启动程序。")
                time.sleep(5)
    
    df_X = generate_lhs_samples(N_SAMPLES, BOUNDS)
    
    client = mph.start()
    model = client.load(MODEL_NAME)
    
    print("\n开始执行 COMSOL 批量计算...")
    print("=" * 110)
    
    success_count = 0
    fail_count = 0
    discard_count = 0 
    
    for i in range(N_SAMPLES):
        row_start_time = time.time()
        row = df_X.iloc[i]
        
        # 构建当前操作条件下的输入特征字典
        record = {
            'sample_id': int(i + 1),
            'X_alpha_reac': float(row['alpha_reac']),
            'X_alpha_h_gs': float(row['alpha_h_gs']),
            'X_E_a': float(row['E_a']),
            'X_Q_gas_in': float(row['Q_gas_meas']),
            'X_T_gas_in': float(row['T_gas_in']),
            'X_T_sol_in': float(row['T_sol_in']),
            'X_T_bed2_in': float(row['T_bed2_in']),   
            'X_y_O2_in': float(row['y_O2_meas']),
            'X_w_coke_in': float(row['w_coke_meas']),
            'X_M_cat': float(row['M_cat'])
        }
        
        # 将参数同步传递给 COMSOL 内部变量
        model.parameter('alpha_reaction', f"{record['X_alpha_reac']}[m^3/(mol*s)]")
        model.parameter('alpha_h_gs', f"{record['X_alpha_h_gs']}[W/m^3/K]")
        model.parameter('E_a', f"{record['X_E_a']}[J/mol]")
        model.parameter('Q_gas_std', f"{record['X_Q_gas_in']}[m^3/h]")
        model.parameter('T_gas_in1', f"{record['X_T_gas_in']}[degC]")
        model.parameter('T_solid_in', f"{record['X_T_sol_in']}[degC]")
        model.parameter('T_bed2_Top_exp', f"{record['X_T_bed2_in']}[degC]") 
        model.parameter('y_O2_in1', f"{record['X_y_O2_in']}")
        model.parameter('w_coke_in', f"{record['X_w_coke_in']}")
        model.parameter('M_cat', f"{record['X_M_cat']}[kg/h]")
        
        try:
            model.java.sol('sol1').clearSolution()
            model.solve()
            solve_duration = time.time() - row_start_time
            current_time_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            
            # 1. 积分均值节点提取
            t_gas_out = extract_single_val(model, 'av3')      
            t_sol_out = extract_single_val(model, 'av4')      
            t_gas_s1  = extract_single_val(model, 'av6')      
            t_sol_s1  = extract_single_val(model, 'av7')      
            
            c_coke_out = extract_single_val(model, 'av2')     
            c_coke_s1  = extract_single_val(model, 'av9')     
            
            c_o2_out   = extract_single_val(model, 'av1')     
            c_o2_s1    = extract_single_val(model, 'av10')    
            c_o2_s2_in = extract_single_val(model, 'av11')    
            
            # 2. 四通道热点温度与原始坐标提取
            t_hot_sol_s1, z_hot_sol_s1 = extract_max_node(model, 'max1') 
            t_hot_gas_s1, z_hot_gas_s1 = extract_max_node(model, 'max2') 
            t_hot_sol_s2, z_hot_sol_s2_raw = extract_max_node(model, 'max3') 
            t_hot_gas_s2, z_hot_gas_s2_raw = extract_max_node(model, 'max4') 
            
            # 3. 对二段热点坐标实施 +0.8m 物理间距修正
            z_hot_sol_s2 = z_hot_sol_s2_raw + 0.8 if not pd.isna(z_hot_sol_s2_raw) else np.nan
            z_hot_gas_s2 = z_hot_gas_s2_raw + 0.8 if not pd.isna(z_hot_gas_s2_raw) else np.nan
            
            # 4. 动力学转化率与体积分数二级计算
            c_coke_in = float(RHO_B * record['X_w_coke_in'] / M_C)
            decoke_rate_s1 = float((c_coke_in - c_coke_s1) / c_coke_in) if c_coke_in > 0 else np.nan
            decoke_rate_total = float((c_coke_in - c_coke_out) / c_coke_in) if c_coke_in > 0 else np.nan

            yO2_out = calc_o2_fraction(c_o2_out, t_gas_out)
            yO2_s1 = calc_o2_fraction(c_o2_s1, t_gas_s1)
            yO2_s2_in = calc_o2_fraction(c_o2_s2_in, record['X_T_bed2_in'])

            # 5. 全量状态写入字典
            record.update({
                'Y_Tgas_out': t_gas_out, 'Y_Tsol_out': t_sol_out,
                'Y_Tgas_stage1': t_gas_s1, 'Y_Tsol_stage1': t_sol_s1,
                'Y_coke_out': c_coke_out, 'Y_coke_stage1': c_coke_s1,
                'Y_yO2_out': yO2_out, 'Y_yO2_stage1': yO2_s1, 'Y_yO2_stage2_in': yO2_s2_in,
                'Y_HotSpot_Sol_S1_T': t_hot_sol_s1, 'Y_HotSpot_Sol_S1_Z': z_hot_sol_s1,
                'Y_HotSpot_Gas_S1_T': t_hot_gas_s1, 'Y_HotSpot_Gas_S1_Z': z_hot_gas_s1,
                'Y_HotSpot_Sol_S2_T': t_hot_sol_s2, 'Y_HotSpot_Sol_S2_Z': z_hot_sol_s2,  # 修正后坐标
                'Y_HotSpot_Gas_S2_T': t_hot_gas_s2, 'Y_HotSpot_Gas_S2_Z': z_hot_gas_s2,  # 修正后坐标
                'Decoke_Rate_Stage1': decoke_rate_s1, 'Decoke_Rate_Total': decoke_rate_total,
                'Status': 'Success'
            })
            
            # 数据截断机制：统一限定为6位小数，避免产生数值格式引发的单引号问题
            record = {k: (round(v, 6) if isinstance(v, (int, float)) and not pd.isna(v) else v) for k, v in record.items()}
            
            # 6. CMD 控制台全量无保留日志打印
            print(f"[{i+1:05d}/{N_SAMPLES}] {current_time_str} | 耗时: {solve_duration:5.1f}s")
            print("【输入参数矩阵 (10维)】")
            print(f"  > 本征参数: alpha_reac={record['X_alpha_reac']:.5e} | alpha_h={record['X_alpha_h_gs']:.1f} | E_a={record['X_E_a']:.1f}")
            print(f"  > 气相条件: Q_gas={record['X_Q_gas_in']:.1f} | T_gas_in={record['X_T_gas_in']:.1f} | T_bed2_in={record['X_T_bed2_in']:.1f} | yO2_in={record['X_y_O2_in']:.5f}")
            print(f"  > 固相条件: T_sol_in={record['X_T_sol_in']:.1f} | w_coke_in={record['X_w_coke_in']:.5f} | M_cat={record['X_M_cat']:.1f}")
            print("【全量计算结果】")
            print(f"  > 一段出口: Tgas={t_gas_s1:.2f}℃ | Tsol={t_sol_s1:.2f}℃ | 碳残留={c_coke_s1:.2f} | 氧摩尔={yO2_s1*100:.3f}% | 一段脱碳率={decoke_rate_s1*100:.2f}%")
            print(f"  > 二段入口: 设定气温={record['X_T_bed2_in']:.2f}℃ | 入口氧摩尔={yO2_s2_in*100:.3f}%")
            print(f"  > 总 出 口: Tgas={t_gas_out:.2f}℃ | Tsol={t_sol_out:.2f}℃ | 碳残留={c_coke_out:.2f} | 氧摩尔={yO2_out*100:.3f}% | 全流程脱碳率={decoke_rate_total*100:.2f}%")
            print(f"  > 一段热点: 固相={t_hot_sol_s1:.1f}℃ (Z={z_hot_sol_s1:.2f}m) | 气相={t_hot_gas_s1:.1f}℃ (Z={z_hot_gas_s1:.2f}m)")
            print(f"  > 二段热点: 固相={t_hot_sol_s2:.1f}℃ (修正Z={z_hot_sol_s2:.2f}m) | 气相={t_hot_gas_s2:.1f}℃ (修正Z={z_hot_gas_s2:.2f}m)")
            
            # 7. 写入尝试（非阻塞式容错）
            write_success = save_to_csv_discard_on_lock(record, OUTPUT_FILE)
            if write_success:
                success_count += 1
                print(f"【存储状态】✅ 数据已成功落盘")
            else:
                discard_count += 1
                print(f"【存储状态】⚠️ 写入失败 (文件被占用，已执行数据丢弃，程序继续运行)")
            print("=" * 110)
            
        except Exception as e:
            solve_duration = time.time() - row_start_time
            current_time_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            
            record['Status'] = 'Failed'
            save_to_csv_discard_on_lock(record, OUTPUT_FILE)
            fail_count += 1
            
            print(f"[{i+1:05d}/{N_SAMPLES}] {current_time_str} | 耗时: {solve_duration:5.1f}s | ❌ 模拟发散")
            print("【输入参数 (导致发散的组合)】")
            print(f"  > 本征参数: alpha_reac={record['X_alpha_reac']:.5e} | alpha_h={record['X_alpha_h_gs']:.1f} | E_a={record['X_E_a']:.1f}")
            print(f"  > 气相条件: Q_gas={record['X_Q_gas_in']:.1f} | T_gas_in={record['X_T_gas_in']:.1f} | T_bed2_in={record['X_T_bed2_in']:.1f} | yO2_in={record['X_y_O2_in']:.5f}")
            print(f"  > 固相条件: T_sol_in={record['X_T_sol_in']:.1f} | w_coke_in={record['X_w_coke_in']:.5f} | M_cat={record['X_M_cat']:.1f}")
            print(f"【报错原因】 {e}")
            print("-" * 110)

    client.disconnect()
    
    print(f"\n批量计算任务结束。")
    print(f"总计成功落盘: {success_count} 组 | 占用丢弃量: {discard_count} 组 | 物理发散跳过: {fail_count} 组")
    print(f"最终有效数据存放于: {OUTPUT_FILE}")

if __name__ == "__main__":
    run_batch_generation()
    input()