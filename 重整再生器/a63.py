import mph
import numpy as np
import pandas as pd
import os
import time
from datetime import datetime
from scipy.stats import qmc

# =================================================================
# 0. 环境初始化配置
# =================================================================
# 将工作目录切换到当前脚本所在文件夹
os.chdir(os.path.dirname(os.path.abspath(__file__)))

# =================================================================
# 1. 基础参数与常数配置
# =================================================================
MODEL_NAME = 'Regenerator14.mph'
OUTPUT_FILE = 'padsim_dataset_10params_2D_10000.csv'
N_SAMPLES = 10000

P_ABS = 300000.0   
R_CONST = 8.314
RHO_B = 560.0        
M_C = 0.012          

# =================================================================
# 2. LHS 采样边界定义
# =================================================================
BOUNDS = {
    'alpha_reac':  [8.94e-3, 13.4e-3],        
    'alpha_h_gs':  [3080.0, 4620.0],          
    'E_a':         [-143000.0, -117000.0],    
    'Q_gas_meas':  [6800.0, 11300.0],         
    'T_gas_in':    [451.0, 491.0],            
    'T_sol_in':    [430.7, 470.7],            
    'T_bed2_in':   [448.3, 488.3],            
    'y_O2_meas':   [0.0042, 0.0080],          
    'w_coke_meas': [0.0260, 0.0485],          
    'M_cat':       [370.0, 620.0]             
}

# =================================================================
# 3. 2D阵列坐标映射生成 (排除 NaN 区域)
# =================================================================
X_COORDS = [0.28, 0.34, 0.4, 0.46, 0.52]
# 抛弃了 -0.581 和 -0.219 这两个无效区域
Y_COORDS = [-2.029, -1.667, -1.305, -0.943, 0.143, 0.505, 0.867, 1.229]

PROBE_NAMES = []
for y in Y_COORDS:
    for x in X_COORDS:
        PROBE_NAMES.append(f"Y_Probe_X{x}_Y{y}")

# =================================================================
# 4. 辅助函数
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
        result = float(val[0]) if hasattr(val, '__len__') else float(val)
        return float(result)
    except Exception:
        return np.nan

def extract_max_node(model, tag):
    try:
        raw = model.java.result().numerical(tag).computeResult()[0]
        val_array = raw[-1] if hasattr(raw[0], '__len__') else raw
        return float(val_array[0]), float(val_array[2])
    except Exception:
        return np.nan, np.nan

def extract_pev_vector(model, tag):
    try:
        raw_array = model.java.result().numerical(tag).computeResult()[0][-1]
        return [float(val) for val in raw_array]
    except Exception:
        return []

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
# 5. 主执行流程
# =================================================================
def run_batch_generation():
    print(f"--- 代理模型数据集生成任务启动 (带 2D 阵列探针) ---")
    print(f"目标样本量: {N_SAMPLES}")
    print(f"输出文件: {OUTPUT_FILE}")
    
    if os.path.exists(OUTPUT_FILE):
        while True:
            try:
                os.remove(OUTPUT_FILE)
                break
            except PermissionError:
                current_time = datetime.now().strftime("%H:%M:%S")
                print(f"[{current_time}] 阻塞: 文件被占用。请关闭正在查看的 Excel，程序会自动继续...")
                time.sleep(5)
    
    df_X = generate_lhs_samples(N_SAMPLES, BOUNDS)
    
    client = mph.start()
    model = client.load(MODEL_NAME)
    
    print("\n进入 COMSOL 批量解算循环...")
    print("=" * 110)
    
    success_count = 0
    fail_count = 0
    discard_count = 0 
    
    for i in range(N_SAMPLES):
        row_start_time = time.time()
        row = df_X.iloc[i]
        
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
            
            t_gas_out = extract_single_val(model, 'av3')      
            t_sol_out = extract_single_val(model, 'av4')      
            t_gas_s1  = extract_single_val(model, 'av6')      
            t_sol_s1  = extract_single_val(model, 'av7')      
            
            c_coke_out = extract_single_val(model, 'av2')     
            c_coke_s1  = extract_single_val(model, 'av9')     
            
            c_o2_out   = extract_single_val(model, 'av1')     
            c_o2_s1    = extract_single_val(model, 'av10')    
            c_o2_s2_in = extract_single_val(model, 'av11')    
            
            t_hot_sol_s1, z_hot_sol_s1 = extract_max_node(model, 'max1') 
            t_hot_gas_s1, z_hot_gas_s1 = extract_max_node(model, 'max2') 
            t_hot_sol_s2, z_hot_sol_s2_raw = extract_max_node(model, 'max3') 
            t_hot_gas_s2, z_hot_gas_s2_raw = extract_max_node(model, 'max4') 
            
            z_hot_sol_s2 = z_hot_sol_s2_raw + 0.8 if not pd.isna(z_hot_sol_s2_raw) else np.nan
            z_hot_gas_s2 = z_hot_gas_s2_raw + 0.8 if not pd.isna(z_hot_gas_s2_raw) else np.nan
            
            c_coke_in = float(RHO_B * record['X_w_coke_in'] / M_C)
            decoke_rate_s1 = float((c_coke_in - c_coke_s1) / c_coke_in) if c_coke_in > 0 else np.nan
            decoke_rate_total = float((c_coke_in - c_coke_out) / c_coke_in) if c_coke_in > 0 else np.nan

            yO2_out = calc_o2_fraction(c_o2_out, t_gas_out)
            yO2_s1 = calc_o2_fraction(c_o2_s1, t_gas_s1)
            yO2_s2_in = calc_o2_fraction(c_o2_s2_in, record['X_T_bed2_in'])
            
            # 首先更新所有的基础结果（写入字典左侧部分）
            record.update({
                'Y_Tgas_out': t_gas_out, 'Y_Tsol_out': t_sol_out,
                'Y_Tgas_stage1': t_gas_s1, 'Y_Tsol_stage1': t_sol_s1,
                'Y_coke_out': c_coke_out, 'Y_coke_stage1': c_coke_s1,
                'Y_yO2_out': yO2_out, 'Y_yO2_stage1': yO2_s1, 'Y_yO2_stage2_in': yO2_s2_in,
                'Y_HotSpot_Sol_S1_T': t_hot_sol_s1, 'Y_HotSpot_Sol_S1_Z': z_hot_sol_s1,
                'Y_HotSpot_Gas_S1_T': t_hot_gas_s1, 'Y_HotSpot_Gas_S1_Z': z_hot_gas_s1,
                'Y_HotSpot_Sol_S2_T': t_hot_sol_s2, 'Y_HotSpot_Sol_S2_Z': z_hot_sol_s2,
                'Y_HotSpot_Gas_S2_T': t_hot_gas_s2, 'Y_HotSpot_Gas_S2_Z': z_hot_gas_s2,
                'Decoke_Rate_Stage1': decoke_rate_s1, 'Decoke_Rate_Total': decoke_rate_total
            })

            # 其次提取 2D 阵列，并按照坐标名加入字典（由于是有序字典，这些列会被排在右侧）
            s_pev_array = extract_pev_vector(model, 'pev1')
            valid_probes = [v for v in s_pev_array if not pd.isna(v)]
            
            for j, col_name in enumerate(PROBE_NAMES):
                probe_val = valid_probes[j] if j < len(valid_probes) else np.nan
                record[col_name] = probe_val

            # 最后再把 Status 加进来，让它待在表格最右侧
            record['Status'] = 'Success'

            # 数据截断机制，保留 6 位小数
            record = {k: (round(v, 6) if isinstance(v, (int, float)) and not pd.isna(v) else v) for k, v in record.items()}
            
            # 控制台输出逻辑保持不变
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
            
            write_success = save_to_csv_discard_on_lock(record, OUTPUT_FILE)
            if write_success:
                success_count += 1
                print(f"【存储状态】✅ 数据已成功落盘 (包含带坐标的 40 个2D阵列点)")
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
    print(f"成功写入: {success_count} 组 | 占用丢弃: {discard_count} 组 | 发散跳过: {fail_count} 组")
    print(f"数据文件: {OUTPUT_FILE}")

if __name__ == "__main__":
    run_batch_generation()
    # 防止脚本执行完毕后命令行窗口直接闪退关闭
    input("\n按下回车键退出程序...")