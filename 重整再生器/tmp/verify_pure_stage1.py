import scipy.io as sio
import numpy as np

m = sio.loadmat('C:/tmp/Regenerator14_yunnan_pure_stage1_res.mat')
d_T = m['d_T']['d1'][0,0].flatten()
d_C = m['d_coke']['d1'][0,0].flatten()
p = m['d_coke']['p'][0,0]

r = p[0]
z = p[1]

print("=== Verification of Pure Single-Stage Decoupled Model (Domain 4) ===")
print(f"Active Nodes in Domain 4: {len(d_T)}")
print(f"Radial Coordinate Range (r): min={r.min():.4f} m, max={r.max():.4f} m")
print(f"Axial Coordinate Range (z): min={z.min():.4f} m, max={z.max():.4f} m")
print(f"Temperature Range (degC): min={d_T.min()-273.15:.2f}, max={d_T.max()-273.15:.2f}")
print(f"Coke Mass Fraction Range: min={d_C.min():.5f}, max={d_C.max():.5f}")

print("\n--- Axial Profile in Pure Single Stage Bed (Domain 4) ---")
for h_cut in np.linspace(4.84, 0, 11):
    near = np.abs(z - h_cut) < 0.25
    if np.any(near):
        c_mean = d_C[near].mean()
        T_mean = (d_T[near] - 273.15).mean()
        T_max = (d_T[near] - 273.15).max()
        print(f"z = {h_cut:5.2f} m | Mean Coke = {c_mean:7.4f} ({c_mean*100:5.2f}%) | Mean T = {T_mean:6.2f} C | Max T = {T_max:6.2f} C")
