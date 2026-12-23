import scipy.io as sio

m = sio.loadmat('C:/tmp/Regenerator14_extracted.mat')
print("Keys in Regenerator14_extracted.mat:", m.keys())
d_T = m['d_T']
p = d_T['p'][0,0]
d1 = d_T['d1'][0,0].flatten()

print(f"Original Qilu nodes: {len(d1)}")
print(f"r: min={p[0].min():.4f}, max={p[0].max():.4f}")
print(f"z: min={p[1].min():.4f}, max={p[1].max():.4f}")
print(f"T (degC): min={d1.min()-273.15:.2f}, max={d1.max()-273.15:.2f}")
