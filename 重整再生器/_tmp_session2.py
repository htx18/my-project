import sys, os, datetime
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
import mph

OUT = '_model_export'
os.makedirs(OUT, exist_ok=True)
LOG = open(os.path.join(OUT, 'session2_log.txt'), 'w', encoding='utf-8')

def say(*a):
    s = ' '.join(str(x) for x in a)
    print(s, flush=True)
    LOG.write(s + '\n'); LOG.flush()

def safe(fn, default=None):
    try:
        return fn()
    except Exception as e:
        return default

say('== session2 start', datetime.datetime.now().strftime('%T'))
client = mph.start(version='6.0')
model = client.load('Regenerator14.mph')
say('loaded')
mj = model.java
comp = mj.component('comp1')

# ---------- 1. mesh: current feature properties + statistics ----------
mesh = comp.mesh('mesh1')
tags = [str(t) for t in safe(lambda: mesh.feature().tags(), [])]
say('mesh features:', tags)
lines = ['# Regenerator14.mph — mesh1 CURRENT feature settings', '']
for t in tags:
    f = mesh.feature(t)
    label = safe(lambda: str(f.label()), '')
    lines.append(f'## `{t}` {label} [{safe(lambda: str(f.getType()), "")}]')
    sel2 = safe(lambda: [int(x) for x in f.selection().entities(2)])
    sel1 = safe(lambda: [int(x) for x in f.selection().entities(1)])
    if sel2:
        lines.append(f'- selection(域): {sel2}')
    if sel1:
        lines.append(f'- selection(边界): {sel1}')
    for name in safe(lambda: [str(n) for n in f.properties()], []):
        v = safe(lambda: str(f.getString(name)))
        if v is None:
            va = safe(lambda: [str(x) for x in f.getStringArray(name)])
            v = str(va) if va is not None else None
        if v is None:
            vi = safe(lambda: str(f.getInt(name)))
            v = vi
        if v not in (None, '', '[]'):
            lines.append(f'- {name} = {v[:120]}')
    lines.append('')
open(os.path.join(OUT, 'Regenerator14_mesh_current.md'), 'w', encoding='utf-8').write('\n'.join(lines))
say('mesh_current.md written')

# statistics
for meth in ('stat', 'getNumElem', 'getNElements', 'getNElem'):
    r = safe(lambda: getattr(mesh, meth)())
    if r is not None:
        try:
            say(f'mesh.{meth}():', [str(x) for x in list(r)][:40])
        except Exception:
            say(f'mesh.{meth}():', str(r)[:400])

# ---------- 2. geometry entity counts ----------
geom = comp.geom('geom1')
for meth in ('getNDomains', 'getNBoundaries', 'getNEdges', 'getNVertices', 'getNQuads', 'getNTris'):
    r = safe(lambda: getattr(geom, meth)())
    if r is not None:
        say(f'geom.{meth}() = {r}')

# ---------- 3. per-entity bounding boxes ----------
def try_bbox():
    for dim in (2, 1):
        n = safe(lambda: geom.getNDomains() if dim == 2 else geom.getNBoundaries())
        if not n:
            continue
        ents = list(range(1, int(n) + 1))
        r = safe(lambda: geom.getBoundingBox(dim, ents))
        if r is not None:
            say(f'getBoundingBox({dim}, all) OK')
            return dim, ents, [float(x) for x in list(r)]
    return None

res = try_bbox()
if res:
    dim, ents, flat = res
    say('bbox dim:', dim, 'values:', flat)
else:
    say('per-set bbox failed, trying per-entity loop')
    rows = []
    for dim, name in ((2, 'domain'), (1, 'boundary')):
        n = safe(lambda: geom.getNDomains() if dim == 2 else geom.getNBoundaries())
        if not n:
            continue
        for e in range(1, int(n) + 1):
            bb = None
            for args in ((dim, e), (e,)):
                bb = safe(lambda a=args: [float(x) for x in list(geom.getBoundingBox(*a))])
                if bb:
                    break
            rows.append((name, e, bb))
    for name, e, bb in rows:
        say(name, e, bb)

client.disconnect()
say('== done', datetime.datetime.now().strftime('%T'))
LOG.close()
