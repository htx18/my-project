import scipy.io as sio
import numpy as np

m_C = sio.loadmat('C:/tmp/Regenerator14_yunnan_coke.mat')
d1_C = m_C['d_coke_yunnan']['d1'][0,0].flatten()
p_C = m_C['d_coke_yunnan']['p'][0,0]

r = p_C[0]
z = p_C[1]

# Sort by axial height descending (from inlet z=4.84 downwards)
# Filter section 1 (z between 0 and 4.84)
mask_stage1 = z >= 0
z_s1 = z[mask_stage1]
c_s1 = d1_C[mask_stage1]

print("=== Axial coke profile along stage 1 (z: 4.84m down to 0m) ===")
for h_cut in np.linspace(4.84, 0, 11):
    near = np.abs(z_s1 - h_cut) < 0.25
    if np.any(near):
        print(f"z = {h_cut:5.2f} m | mean coke = {c_s1[near].mean():.5f} | min = {c_s1[near].min():.5f} | max = {c_s1[near].max():.5f}")
