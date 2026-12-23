import scipy.io as sio
import numpy as np

m = sio.loadmat('C:/tmp/Regenerator14_yunnan_process_res.mat')
d_T = m['d_T']['d1'][0,0].flatten()
d_C = m['d_coke']['d1'][0,0].flatten()
p = m['d_coke']['p'][0,0]

r = p[0]
z = p[1]

print("=== Convergence Summary of Real Yunnan Process Conditions ===")
print(f"Total Nodes: {len(d_T)}")
print(f"Temperature Range (degC): min={d_T.min()-273.15:.2f}, max={d_T.max()-273.15:.2f}")
print(f"Coke Mass Frac Range: min={d_C.min():.5f}, max={d_C.max():.5f}")

# Filter stage 1 (z between 0 and 4.84m)
mask_s1 = z >= 0
z_s1 = z[mask_s1]
c_s1 = d_C[mask_s1]
T_s1 = d_T[mask_s1] - 273.15

print("\n--- Axial Profile along Bed Height (z: 4.84m inlet down to 0m bottom) ---")
for h_cut in np.linspace(4.84, 0, 11):
    near = np.abs(z_s1 - h_cut) < 0.25
    if np.any(near):
        c_mean = c_s1[near].mean()
        T_mean = T_s1[near].mean()
        T_max = T_s1[near].max()
        print(f"z = {h_cut:5.2f} m | Mean Coke = {c_mean:7.4f} ({c_mean*100:5.2f}%) | Mean T = {T_mean:6.2f} C | Max T = {T_max:6.2f} C")
