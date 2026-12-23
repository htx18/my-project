import sys, re
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
text = open('_model_export/Regenerator14_java.java', encoding='utf-8', errors='replace').read()
def deesc(s):
    return re.sub(r'\\u([0-9a-fA-F]{4})', lambda m: chr(int(m.group(1), 16)), s)
lines = [deesc(l.rstrip()) for l in text.splitlines()]

print('===== 1. all variable-group statements (create/active) =====')
for i, l in enumerate(lines):
    if re.search(r'\.variable\("?[\w-]+"?\)\.(create|active|label)', l):
        print(f'{i}: {l.strip()[:200]}')

print()
print('===== 2. every .set("rA", ...) with its previous line for context =====')
for i, l in enumerate(lines):
    if '.set("rA"' in l or '.setIndex("rA"' in l:
        prev = lines[i-1].strip()[:160]
        print(f'--- line {i}')
        print(f'  prev: {prev}')
        print(f'  cur : {l.strip()[:400]}')

print()
print('===== 3. E_a / kA usage =====')
for i, l in enumerate(lines):
    if 'E_a' in l or ('kA' in l and 'kappa' not in l):
        print(f'{i}: {l.strip()[:260]}')

print()
print('===== 4. var1 active state =====')
for i, l in enumerate(lines):
    if 'variable("var1")' in l:
        print(f'{i}: {l.strip()[:220]}')

print()
print('===== 5. last occurrence of key physics properties (current state) =====')
keys = ['q_sf', 'coeffType', 'PorousMediumType', 'U0', 'p0", "P_abs', 'Tustr',
        'R_c_O2', 'R_c_C', 'Q0', 'Tinit', '"u"', 'c0', 'DeltaT']
for prop in keys:
    last = None
    for l in lines:
        if f'.set({prop}' in l or f', {prop}' in l:
            last = l.strip()
    if last:
        print(f'[{prop}] -> {last[:230]}')
