import sys
sys.stdout.reconfigure(encoding='utf-8', errors='replace')

lines = open('_model_export/Regenerator14_mesh.java.txt', encoding='utf-8').read().splitlines()
print('total mesh statements:', len(lines))
print()
creates = [l.strip() for l in lines if '.create(' in l or 'duplicate(' in l or '.remove(' in l]
print('--- create/duplicate/remove (%d) ---' % len(creates))
for l in creates:
    print(l[:200])
print()
print('--- set lines (truncated 180 chars, first 120) ---')
n = 0
for l in lines:
    s = l.strip()
    if '.set(' in s and n < 120:
        print(s[:180])
        n += 1
