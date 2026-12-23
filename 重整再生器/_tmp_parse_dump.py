import sys, os, re, datetime
sys.stdout.reconfigure(encoding='utf-8', errors='replace')

SRC = os.path.join('_model_export', 'Regenerator14_java.java')
OUT = '_model_export'
text = open(SRC, encoding='utf-8', errors='replace').read()

def deesc(s):
    return re.sub(r'\\u([0-9a-fA-F]{4})', lambda m: chr(int(m.group(1), 16)), s)

lines = [deesc(l.rstrip()) for l in text.splitlines()]
print('total lines in java dump:', len(lines))

def w(name, header, rows):
    p = os.path.join(OUT, name)
    with open(p, 'w', encoding='utf-8') as f:
        f.write(header + '\n\n')
        f.write('\n'.join(rows))
    print(f'wrote {name}: {len(rows)} entries, {os.path.getsize(p):,} bytes')

# ---------- parameters ----------
pdict, pdescr = {}, {}
for l in lines:
    m = re.search(r'\.param\(\)\.set\("(.+?)",\s*"(.*)"\);\s*$', l)
    if m:
        pdict[m.group(1)] = m.group(2)
        continue
    m = re.search(r'\.param\(\)\.descr\("(.+?)",\s*"(.*)"\);\s*$', l)
    if m:
        pdescr[m.group(1)] = m.group(2)

rows = [f'- `{n}` = `{pdict[n]}`' + (f' — {pdescr[n]}' if n in pdescr else '')
        for n in sorted(pdict, key=str.lower)]
w('Regenerator14_parameters.md',
  f'# Regenerator14.mph — Parameters ({len(pdict)})\n\n_extracted from java dump {datetime.datetime.now().strftime("%F %T")}_',
  rows)
say_missing = [n for n in ['alpha_reaction', 'alpha_h_gs', 'w_coke_in', 'Q_gas_std', 'Ra1', 'Ra2', 'H1', 'H_bed', 'P_abs', 'z_velocity', 'Velocity_Inward'] if n not in pdict]
print('expected params missing from param():', say_missing or 'none')

# ---------- variables ----------
vdict, vdescr = {}, {}
for l in lines:
    m = re.search(r'variable\("var1"\)\.set\("(.+?)",\s*"(.*)"\);\s*$', l)
    if m:
        vdict[m.group(1)] = m.group(2)
        continue
    m = re.search(r'variable\("var1"\)\.descr\("(.+?)",\s*"(.*)"\);\s*$', l)
    if m:
        vdescr[m.group(1)] = m.group(2)
    m = re.search(r'variable\("var1"\)\.set\("(.+?)",\s*"(.*)",\s*"(.*)"\);\s*$', l)
    if m:
        vdict[m.group(1)] = m.group(2)
        vdescr[m.group(1)] = m.group(3)

rows = [f'- `{n}` = `{vdict[n]}`' + (f' — {vdescr[n]}' if n in vdescr else '')
        for n in sorted(vdict, key=str.lower)]
w('Regenerator14_variables.md',
  f'# Regenerator14.mph — Variables in var1 ({len(vdict)})',
  rows)

# ---------- geometry (geom1) ----------
geo = [l.strip() for l in lines if 'geom("geom1")' in l]
w('Regenerator14_geometry.java.txt',
  f'# Regenerator14.mph — geom1 raw java statements ({len(geo)})', geo)

# ---------- physics feature settings ----------
phys = [l.strip() for l in lines if re.search(r'physics\("[\w]+"\)\.feature\([\w"]', l)]
w('Regenerator14_physics.java.txt',
  f'# Regenerator14.mph — physics raw java statements ({len(phys)})', phys)

# ---------- mesh ----------
mesh = [l.strip() for l in lines if re.search(r'\.mesh\("mesh1"\)', l)]
w('Regenerator14_mesh.java.txt',
  f'# Regenerator14.mph — mesh1 raw java statements ({len(mesh)})', mesh)

# ---------- results: numerical + datasets ----------
num = [l.strip() for l in lines if re.search(r'\.numerical\("', l)]
w('Regenerator14_numerical.java.txt',
  f'# Regenerator14.mph — numerical features raw java ({len(num)})', num)

ds = [l.strip() for l in lines if re.search(r'\.dataset\("', l)]
w('Regenerator14_datasets.java.txt',
  f'# Regenerator14.mph — datasets raw java ({len(ds)})', ds)

# ---------- porous material ----------
pmat = [l.strip() for l in lines if re.search(r'\.material\("pmat2"\)|\.property\(|pmat2', l) and 'material("pmat2")' in l]
w('Regenerator14_pmat.java.txt',
  f'# Regenerator14.mph — porous material raw java ({len(pmat)})', pmat)

# ---------- keyword spot checks ----------
print()
for kw in ['flc2hs', 'maxop', 'alpha_reaction', 'alpha_h_gs', 'z_velocity',
           'Velocity_Inward', 'w_coke_in', 'T_bed2_Top_exp', 'Ra1', 'Ra2', 'H1',
           'mod1.cpt1', 'nitrogen', 'Nitrogen']:
    hits = [l.strip() for l in lines if kw in l]
    print(f'--- "{kw}": {len(hits)} hits')
    for h in hits[:2]:
        print('   ', h[:220])
