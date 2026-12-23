import scipy.io as sio
import numpy as np

m = sio.loadmat('C:/tmp/Regenerator14_yunnan_cone_res.mat')
d_T = m['d_T']['d1'][0,0].flatten()
d_C = m['d_coke']['d1'][0,0].flatten()
d_uz = m['d_uz']['d1'][0,0].flatten()
p = m['d_coke']['p'][0,0]

r = p[0]
z = p[1]

print("=== Verification of Realistic Yunnan Conical Bed Model ===")
print(f"Total Finite Element Nodes: {len(d_T)}")
print(f"Radial Span (r): min={r.min():.4f} m, max={r.max():.4f} m")
print(f"Axial Span (z): min={z.min():.4f} m, max={z.max():.4f} m")
print(f"Temperature Range (degC): min={d_T.min()-273.15:.2f}, max={d_T.max()-273.15:.2f}")
print(f"Coke Mass Fraction Range: min={d_C.min():.5f}, max={d_C.max():.5f}")

# Convert solid velocity to mm/s (downward)
uz_mms = np.abs(d_uz) * 1000

print("\n--- Height-Dependent Physical Distribution (Inlet z=4.84m -> Outlet z=0m) ---")
print(f"{'z (m)':>6} | {'Bed Thickness':>13} | {'Solid Speed (mm/s)':>18} | {'Mean Coke (%)':>13} | {'Mean T (C)':>10} | {'Max T (C)':>10}")
print("-" * 85)

for h_cut in np.linspace(4.84, 0, 11):
    near = np.abs(z - h_cut) < 0.25
    if np.any(near):
        r_in_local = 0.75 + (1.00 - 0.75) * (h_cut / 4.84)
        thickness = 1.25 - r_in_local
        uz_val = uz_mms[near].mean()
        c_mean = d_C[near].mean() * 100
        T_mean = (d_T[near] - 273.15).mean()
        T_max = (d_T[near] - 273.15).max()
        print(f"{h_cut:6.2f} | {thickness*100:10.1f} cm | {uz_val:15.3f} mm/s | {c_mean:12.3f} % | {T_mean:9.2f} C | {T_max:9.2f} C")
