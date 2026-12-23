import sys, os, datetime
sys.stdout.reconfigure(encoding='utf-8', errors='replace')

import mph

OUT = '_model_export'
os.makedirs(OUT, exist_ok=True)
LOG = open(os.path.join(OUT, 'export_log.txt'), 'w', encoding='utf-8')

def say(*a):
    s = ' '.join(str(x) for x in a)
    print(s, flush=True)
    LOG.write(s + '\n'); LOG.flush()

def jl(x):
    try:
        return [str(i) for i in list(x)]
    except Exception:
        return []

def safe(fn, default=None):
    try:
        return fn()
    except Exception:
        return default

def ent(e):
    tag = safe(lambda: str(e.getTag()), '?')
    label = safe(lambda: str(e.label()), '')
    typ = safe(lambda: str(e.getType()), '')
    return tag, label, typ

say('== Plan C export start', datetime.datetime.now().strftime('%F %T'))

client = None
try:
    client = mph.start(version='6.0')
except Exception as e:
    say('mph.start(version=6.0) failed:', repr(e), '-> trying default')
    client = mph.start()
say('client ready, COMSOL version:', safe(lambda: client.version, 'unknown'))

model = client.load('Regenerator14.mph')
say('model loaded:', model.name())
mj = model.java

# ---------- 1. parameters ----------
lines = ['# Regenerator14.mph — Parameters', '',
         f'_exported {datetime.datetime.now().strftime("%F %T")}_', '']
pn = safe(lambda: jl(mj.param().varNames()), [])
for n in pn:
    v = safe(lambda: str(mj.param().get(n)), '?')
    d = safe(lambda: str(mj.param().descr(n)), '')
    lines.append(f'- `{n}` = `{v}` — {d}')
open(os.path.join(OUT, 'Regenerator14_parameters.md'), 'w', encoding='utf-8').write('\n'.join(lines))
say('parameters dumped:', len(pn))

# ---------- 2. java dump (full build recipe) ----------
jpath = os.path.join(OUT, 'Regenerator14_java.java')
try:
    model.save(jpath)
except Exception as e:
    say('model.save(java) failed:', repr(e), '-> trying mj.save')
    mj.save(jpath)
say('java dump size:', os.path.getsize(jpath) if os.path.exists(jpath) else 'MISSING')

# ---------- 3. tree summary ----------
T = ['# Regenerator14.mph — Model tree summary', '',
     f'_exported {datetime.datetime.now().strftime("%F %T")}, COMSOL {safe(lambda: client.version, "?")}_', '']

def section(title, entries):
    T.append(f'## {title} ({len(entries)})')
    T.append('')
    for row in entries:
        T.append('- ' + row)
    T.append('')

comps = safe(lambda: jl(mj.component().tags()), [])
say('components:', comps)
for ct in comps:
    comp = mj.component(ct)

    for gt in safe(lambda: jl(comp.geom().tags()), []):
        g = comp.geom(gt)
        rows = []
        for ft in safe(lambda: jl(g.feature().tags()), []):
            f = g.feature(ft)
            tag, label, typ = ent(f)
            props = safe(lambda: jl(f.properties()), [])
            extra = f' — props: {", ".join(props[:25])}{" …" if len(props) > 25 else ""}' if props else ''
            rows.append(f'`{ft}` **{label}** [{typ}]{extra}')
        section(f'Geometry `{gt}` ({safe(lambda: str(g.label()), "")}) — features', rows)

    rows = [f'`{t}` **{safe(lambda: str(comp.material(t).label()), "")}**'
            for t in safe(lambda: jl(comp.material().tags()), [])]
    section('Materials', rows)

    for pt in safe(lambda: jl(comp.physics().tags()), []):
        p = comp.physics(pt)
        rows = []
        for ft in safe(lambda: jl(p.feature().tags()), []):
            f = p.feature(ft)
            tag, label, typ = ent(f)
            rows.append(f'`{ft}` **{label}** [{typ}]')
        section(f'Physics `{pt}` ({safe(lambda: str(p.label()), "")}) — features', rows)

    rows = []
    for mt in safe(lambda: jl(comp.multiphysics().tags()), []):
        m = comp.multiphysics(mt)
        tag, label, typ = ent(m)
        rows.append(f'`{mt}` **{label}** [{typ}]')
    section('Multiphysics', rows)

    for mt in safe(lambda: jl(comp.mesh().tags()), []):
        m = comp.mesh(mt)
        rows = []
        for ft in safe(lambda: jl(m.feature().tags()), []):
            f = m.feature(ft)
            tag, label, typ = ent(f)
            rows.append(f'`{ft}` **{label}** [{typ}]')
        section(f'Mesh `{mt}` ({safe(lambda: str(m.label()), "")}) — features', rows)

    rows = []
    for st in safe(lambda: jl(comp.selection().tags()), []):
        s = comp.selection(st); tag, label, typ = ent(s)
        rows.append(f'`{st}` **{label}** [{typ}]')
    section('Selections (definitions)', rows)

    rows = []
    for vt in safe(lambda: jl(comp.variable().tags()), []):
        v = comp.variable(vt); tag, label, typ = ent(v)
        rows.append(f'`{vt}` **{label}** [{typ}]')
    section('Variable groups (definitions)', rows)

    rows = []
    for pt in safe(lambda: jl(comp.probe().tags()), []):
        p = comp.probe(pt); tag, label, typ = ent(p)
        rows.append(f'`{pt}` **{label}** [{typ}]')
    section('Probes (definitions)', rows)

    rows = []
    for ct2 in safe(lambda: jl(comp.cpl().tags()), []):
        c = comp.cpl(ct2); tag, label, typ = ent(c)
        rows.append(f'`{ct2}` **{label}** [{typ}]')
    section('Nonlocal couplings / operators (definitions)', rows)

rows = []
for ft in safe(lambda: jl(mj.func().tags()), []):
    f = mj.func(ft); tag, label, typ = ent(f)
    rows.append(f'`{ft}` **{label}** [{typ}]')
section('Functions (model level)', rows)

for st in safe(lambda: jl(mj.study().tags()), []):
    s = mj.study(st)
    rows = []
    for ft in safe(lambda: jl(s.feature().tags()), []):
        f = s.feature(ft); tag, label, typ = ent(f)
        rows.append(f'`{ft}` **{label}** [{typ}]')
    section(f'Study `{st}` ({safe(lambda: str(s.label()), "")}) — steps', rows)

section('Solutions', [f'`{t}`' for t in safe(lambda: jl(mj.sol().tags()), [])])

res = safe(lambda: jl(mj.result().tags()), [])
say('result nodes:', len(res))
section('Results — top level',
        [f'`{t}` **{safe(lambda: str(mj.result(t).label()), "")}** [{safe(lambda: str(mj.result(t).getType()), "")}]'
         for t in res])
rows = []
for nt in safe(lambda: jl(mj.result().numerical().tags()), []):
    n = mj.result().numerical(nt); tag, label, typ = ent(n)
    rows.append(f'`{nt}` **{label}** [{typ}]')
section('Results — derived values (numerical)', rows)
rows = []
for dt in safe(lambda: jl(mj.result().dataset().tags()), []):
    d = mj.result().dataset(dt); tag, label, typ = ent(d)
    rows.append(f'`{dt}` **{label}** [{typ}]')
section('Results — datasets', rows)
rows = []
for et in safe(lambda: jl(mj.result().export().tags()), []):
    e2 = mj.result().export(et); tag, label, typ = ent(e2)
    rows.append(f'`{et}` **{label}** [{typ}]')
section('Results — exports', rows)
for pt in res:
    feats = safe(lambda: jl(mj.result(pt).feature().tags()), [])
    if feats:
        rows = []
        for ft in feats:
            f = mj.result(pt).feature(ft); tag, label, typ = ent(f)
            rows.append(f'`{ft}` **{label}** [{typ}]')
        section(f'Plot group `{pt}` ({safe(lambda: str(mj.result(pt).label()), "")})', rows)

open(os.path.join(OUT, 'Regenerator14_tree.md'), 'w', encoding='utf-8').write('\n'.join(T))
say('tree summary written:', len(T), 'lines')

try:
    client.disconnect()
except Exception:
    pass
say('== done', datetime.datetime.now().strftime('%F %T'))
LOG.close()
