import scipy.io as sio

m_T = sio.loadmat('C:/tmp/Regenerator14_yunnan_T.mat')
d1_T = m_T['d_T_yunnan']['d1'][0,0].flatten()
p_T = m_T['d_T_yunnan']['p'][0,0]

m_C = sio.loadmat('C:/tmp/Regenerator14_yunnan_coke.mat')
d1_C = m_C['d_coke_yunnan']['d1'][0,0].flatten()

print(f"Total Nodes: {len(d1_T)}")
print(f"T range (degC): min={d1_T.min()-273.15:.2f}, max={d1_T.max()-273.15:.2f}")
print(f"Coke mass frac range: min={d1_C.min():.5f}, max={d1_C.max():.5f}")
print(f"Radial r range (m): min={p_T[0].min():.4f}, max={p_T[0].max():.4f}")
print(f"Axial z range (m): min={p_T[1].min():.4f}, max={p_T[1].max():.4f}")
