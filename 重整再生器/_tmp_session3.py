import sys, os, datetime
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
import mph

OUT = '_model_export'
LOG = open(os.path.join(OUT, 'session3_log.txt'), 'w', encoding='utf-8')

def say(*a):
    s = ' '.join(str(x) for x in a)
    print(s, flush=True)
    LOG.write(s + '\n'); LOG.flush()

def safe(fn, default=None):
    try:
        return fn()
    except Exception:
        return default

def flat(x, out):
    try:
        it = iter(x)
    except Exception:
        out.append(float(x)); return
    for xi in it:
        flat(xi, out)

def val(x):
    o = []
    flat(x, o)
    return o

say('== session3 start', datetime.datetime.now().strftime('%T'))
client = mph.start(version='6.0')
model = client.load('Regenerator14.mph')
say('loaded')
mj = model.java
comp = mj.component('comp1')
res = mj.result()

# ---------- 1. physics features: current selections ----------
lines = ['# Physics features — CURRENT selections', '']
for pt in ['dl', 'tds', 'tds2', 'ht']:
    p = comp.physics(pt)
    lines.append(f'## {pt} ({safe(lambda: str(p.label()), "")})')
    for ft in safe(lambda: [str(x) for x in p.feature().tags()], []):
        f = p.feature(ft)
        sel2 = safe(lambda: [int(x) for x in f.selection().entities(2)])
        sel1 = safe(lambda: [int(x) for x in f.selection().entities(1)])
        s = f'- `{ft}` {safe(lambda: str(f.label()), "")}'
        if sel2:
            s += f' — 域 {sel2}'
        if sel1:
            s += f' — 边界 {sel1}'
        lines.append(s)
    lines.append('')
open(os.path.join(OUT, 'physics_selections_current.md'), 'w', encoding='utf-8').write('\n'.join(lines))
say('physics selections written')

# ---------- 2. numerical features: current expr/selection ----------
lines = ['# Numerical features — CURRENT expr/selection', '']
for nt in safe(lambda: [str(x) for x in res.numerical().tags()], []):
    n = res.numerical(nt)
    expr = safe(lambda: [str(x) for x in n.getStringArray('expr')], safe(lambda: str(n.getString('expr'))))
    unit = safe(lambda: [str(x) for x in n.getStringArray('unit')])
    sel1 = safe(lambda: [int(x) for x in n.selection().entities(1)])
    sel2 = safe(lambda: [int(x) for x in n.selection().entities(2)])
    data = safe(lambda: str(n.getString('data')))
    lines.append(f'- `{nt}` {safe(lambda: str(n.label()), "")} | expr={expr} | unit={unit} | data={data} | 边界={sel1} 域={sel2}')
open(os.path.join(OUT, 'numerical_current.md'), 'w', encoding='utf-8').write('\n'.join(lines))
say('numerical current written')

# ---------- 3. entity centroids via temp average features ----------
def make_av(kind, tag):
    n = res.numerical().create(tag, kind)
    n.set('data', 'dset1')
    return n

tmp_s = make_av('AvSurface', 'tmpaves')
tmp_v = make_av('AvVolume', 'tmpavv')

def avg(n, expr, e):
    n.selection().set(e)
    n.set('expr', expr)
    v = val(n.computeResult())
    return v[0] if v else None

maprows = ['# Entity map (2D axi, r/z centroids via revolved averages)', '',
           '| 实体 | 平均 r (m) | 平均 z (m) | 推断位置 |', '|---|---|---|---|']
for e in range(1, 19):
    r = safe(lambda: avg(tmp_s, 'r', e))
    z = safe(lambda: avg(tmp_s, 'z', e))
    say('boundary', e, 'r_avg=', r, 'z_avg=', z)
    maprows.append(f'| 边界 {e} | {r} | {z} | |')
for e in range(1, 6):
    r = safe(lambda: avg(tmp_v, 'r', e))
    z = safe(lambda: avg(tmp_v, 'z', e))
    say('domain', e, 'r_avg=', r, 'z_avg=', z)
    maprows.append(f'| 域 {e} | {r} | {z} | |')

res.numerical().remove('tmpaves')
res.numerical().remove('tmpavv')
open(os.path.join(OUT, 'entity_map.md'), 'w', encoding='utf-8').write('\n'.join(maprows))
say('entity_map.md written')

client.disconnect()
say('== done', datetime.datetime.now().strftime('%T'))
LOG.close()
