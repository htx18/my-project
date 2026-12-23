import mph
import numpy as np
import pandas as pd
import os
from scipy.stats import qmc

# =================================================================
# 1. 核心配置区
# =================================================================
MODEL_NAME = 'Regenerator12.mph'
OUTPUT_FILE = 'padsim_dataset_omniscient_1000.csv'
N_SAMPLES = 1000

P_ABS = 300000.0   
R_CONST = 8.314    

# 【务必填入您刚刚标定出来的、最符合现场逻辑的 Alpha】
ALPHA_REAC_CALIBRATED = 11.18e-3  
ALPHA_H_CALIBRATED = 3850     

# 【操作条件 X 的 LHS 探索边界】 (基于基准值浮动)
BOUNDS = {
    'Q_gas_meas': [7500.0, 10500.0],  # 风量
    'T_gas_in':   [455.0, 485.0],     # 进气温
    'T_sol_in':   [435.0, 465.0],     # 进固温
    'y_O2_meas':  [0.0048, 0.0075],   # 氧浓度
    'w_coke_meas':[0.0298, 0.0450]    # 碳含量
}

# =================================================================
# 2. LHS 拉丁超立方抽样
# =================================================================
def generate_lhs_samples(n_samples, bounds):
    dim = len(bounds)
    sampler = qmc.LatinHypercube(d=dim, seed=2026)
    sample_unit = sampler.random(n=n_samples)
    l_bounds = [bounds[k][0] for k in bounds.keys()]
    u_bounds = [bounds[k][1] for k in bounds.keys()]
    samples_scaled = qmc.scale(sample_unit, l_bounds, u_bounds)
    return pd.DataFrame(samples_scaled, columns=bounds.keys())

# =================================================================
# 3. 专属数据提取辅助函数
# =================================================================
def extract_single_val(model, tag):
    """提取常规 av 节点的单个标量值"""
    try:
        val = model.java.result().numerical(tag).computeResult()[0][0]
        return float(val[0]) if hasattr(val, '__len__') else float(val)
    except Exception as e:
        print(f"[警告] 提取 {tag} 失败: {e}")
        return np.nan

def extract_max_node(model, tag):
    """专门提取 max1/max2 节点的 1*3 向量，返回 (温度值, Z坐标)"""
    try:
        # COMSOL 返回的是类似 [[Temp, r, z]] 的结构
        raw = model.java.result().numerical(tag).computeResult()[0]
        val_array = raw[-1] if hasattr(raw[0], '__len__') else raw
        # 第 0 个是温度，第 2 个是纵坐标 z
        return float(val_array[0]), float(val_array[2])
    except Exception as e:
        print(f"[警告] 提取 {tag} 失败: {e}")
        return np.nan, np.nan

def calc_o2_fraction(c_o2, t_celsius):
    """根据局部浓度(mol/m3)和局部温度，通过理想气体状态方程折算回 vol%"""
    if pd.isna(c_o2) or pd.isna(t_celsius): return np.nan
    return c_o2 * (R_CONST * (t_celsius + 273.15)) / P_ABS

# =================================================================
# 4. 主循环：上帝造物模式
# =================================================================
def run_omniscient_mass_generation():
    print(f"\n>>> 启动 [全知视角] 代理模型数据集生成引擎 ({N_SAMPLES}组) <<<")
    df_X = generate_lhs_samples(N_SAMPLES, BOUNDS)
    
    client = mph.start()
    model = client.load(MODEL_NAME)
    
    # 锁定物理宇宙本征参数
    model.parameter('alpha_reaction', f"{ALPHA_REAC_CALIBRATED}[m^3/(mol*s)]")
    model.parameter('alpha_h_gs', f"{ALPHA_H_CALIBRATED}[W/m^3/K]")
    
    if os.path.exists(OUTPUT_FILE): os.remove(OUTPUT_FILE)
    
    success_count, fail_count = 0, 0
    
    print("-" * 75)
    for i in range(N_SAMPLES):
        row = df_X.iloc[i]
        
        # --- 记录 X 输入 ---
        record = {
            'sample_id': i + 1,
            'X_Q_gas_in': row['Q_gas_meas'],
            'X_T_gas_in': row['T_gas_in'],
            'X_T_sol_in': row['T_sol_in'],
            'X_y_O2_in': row['y_O2_meas'],
            'X_w_coke_in': row['w_coke_meas']
        }
        
        # 喂入 COMSOL
        model.parameter('Q_gas_std', f"{row['Q_gas_meas']}[m^3/h]")
        model.parameter('T_gas_in1', f"{row['T_gas_in']}[degC]")
        model.parameter('T_solid_in', f"{row['T_sol_in']}[degC]")
        model.parameter('y_O2_in1', f"{row['y_O2_meas']}")
        model.parameter('w_coke_in', f"{row['w_coke_meas']}")
        
        try:
            model.java.sol('sol1').clearSolution()
            model.solve()
            
            # --- 提取 Y 纯温度与碳浓度 (无需二次计算的标量) ---
            t_gas_out = extract_single_val(model, 'av3')      # 出口气温
            t_sol_out = extract_single_val(model, 'av4')      # 出口固温
            t_gas_s1  = extract_single_val(model, 'av6')      # 一段出口气温
            t_sol_s1  = extract_single_val(model, 'av7')      # 一段出口固温
            t_gas_s2_in = extract_single_val(model, 'av8')    # 二段入口气温
            
            w_coke_out = extract_single_val(model, 'av2')     # 出口碳浓度
            w_coke_s1  = extract_single_val(model, 'av9')     # 一段出口碳浓度
            
            # --- 提取 Y 氧气浓度 (提取原始标量并带入对应温度计算组分占比) ---
            c_o2_out   = extract_single_val(model, 'av1')     # 出口氧浓度
            c_o2_s1    = extract_single_val(model, 'av10')    # 一段出口氧浓度
            c_o2_s2_in = extract_single_val(model, 'av11')    # 二段入口氧浓度
            
            # --- 提取 Y 热点与坐标 (1x3 特殊解析) ---
            t_hot_sol, z_hot_sol = extract_max_node(model, 'max1') # 固相热点
            t_hot_gas, z_hot_gas = extract_max_node(model, 'max2') # 气相热点
            
            # 存入记录字典
            record.update({
                'Y_Tgas_out': t_gas_out,
                'Y_Tsol_out': t_sol_out,
                'Y_Tgas_stage1': t_gas_s1,
                'Y_Tsol_stage1': t_sol_s1,
                'Y_Tgas_stage2_in': t_gas_s2_in,
                
                'Y_coke_out': w_coke_out,
                'Y_coke_stage1': w_coke_s1,
                
                # 氧气记录转化为真实的摩尔分率 (vol%)
                'Y_yO2_out': calc_o2_fraction(c_o2_out, t_gas_out),
                'Y_yO2_stage1': calc_o2_fraction(c_o2_s1, t_gas_s1),
                'Y_yO2_stage2_in': calc_o2_fraction(c_o2_s2_in, t_gas_s2_in),
                
                'Y_HotSpot_Sol_T': t_hot_sol,
                'Y_HotSpot_Sol_Z': z_hot_sol,
                'Y_HotSpot_Gas_T': t_hot_gas,
                'Y_HotSpot_Gas_Z': z_hot_gas,
                
                'Status': 'Success'
            })
            
            success_count += 1
            print(f"[{i+1:04d}/{N_SAMPLES}] ✅ Sol_HotSpot: {t_hot_sol:.1f}℃ @Z={z_hot_sol:.2f}m | Coke_out: {w_coke_out:.4f}")
            
        except Exception as e:
            record['Status'] = 'Failed'
            fail_count += 1
            print(f"[{i+1:04d}/{N_SAMPLES}] 💥 发散跳过")
            
        # 追加写入 CSV
        pd.DataFrame([record]).to_csv(OUTPUT_FILE, mode='a', header=not os.path.exists(OUTPUT_FILE), index=False)

    client.disconnect()
    
    print("-" * 75)
    print(f"🎉 '上帝造物'执行完毕！总计生成 {success_count} 组有效物理快照！")
    print(f"数据集位于: {OUTPUT_FILE}")
    print("包含了极高密度的段间耦合态、Z轴热点漂移特性，是训练机器学习模型的完美素材！")

if __name__ == "__main__":
    run_omniscient_mass_generation()