import sys
sys.stdout.reconfigure(encoding='utf-8', errors='replace')

lines = open('_model_export/Regenerator14_mesh.java.txt', encoding='utf-8').read().splitlines()
clean = [l.strip() for l in lines if 'stat()' not in l and '.selection().geom(' not in l]
print('non-stat lines:', len(clean))
print()
for l in clean:
    print(l[:220])
