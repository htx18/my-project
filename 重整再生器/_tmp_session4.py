import sys, os, datetime
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
import mph

OUT = '_model_export'
LOG = open(os.path.join(OUT, 'session4_log.txt'), 'w', encoding='utf-8')

def say(*a):
    s = ' '.join(str(x) for x in a)
    print(s, flush=True)
    LOG.write(s + '\n'); LOG.flush()

def safe(fn, default=None):
    try:
        return fn()
    except Exception:
        return default

client = None
try:
    say('== session4 start', datetime.datetime.now().strftime('%T'))
    client = mph.start(version='6.0')
    model = client.load('Regenerator14.mph')
    say('loaded (no solve needed)')
    mj = model.java
    comp = mj.component('comp1')

    lines = ['# Physics features — active flags & key strings', '']
    for pt in ['dl', 'tds', 'tds2', 'ht']:
        p = comp.physics(pt)
        lines.append(f'## {pt}')
        for ft in safe(lambda pp=p: [str(x) for x in pp.feature().tags()], []):
            f = p.feature(ft)
            act = safe(lambda ff=f: str(ff.isActive()), safe(lambda ff=f: str(ff.getString('active'))))
            extra = ''
            if pt == 'tds' and ft in ('in1', 'in2'):
                extra = f' | c0={safe(lambda ff=f: [str(x) for x in ff.getStringArray("c0")])} | type={safe(lambda ff=f: str(ff.getString("BoundaryConditionType")))}'
            if pt == 'ht' and ft == 'ifl2':
                extra = f' | Tustr={safe(lambda ff=f: str(ff.getString("Tustr")))}'
            lines.append(f'- `{ft}` {safe(lambda ff=f: str(ff.label()), "")} — active={act}{extra}')
        lines.append('')
    open(os.path.join(OUT, 'physics_active_current.md'), 'w', encoding='utf-8').write('\n'.join(lines))
    say('physics_active_current.md written')

    # mesh: edg1 / copy1 details
    mesh = comp.mesh('mesh1')
    lines = ['# Mesh edg1/copy1/map1 details', '']
    for t in ['edg1', 'copy1', 'map1', 'size', 'ftri2', 'ftri3', 'size1']:
        f = mesh.feature(t)
        act = safe(lambda ff=f: str(ff.isActive()))
        lines.append(f'## `{t}` active={act}')
        subs = safe(lambda ff=f: [str(x) for x in ff.feature().tags()], [])
        for st in subs:
            sf = f.feature(st)
            lines.append(f'- sub `{st}` [{safe(lambda s=sf: str(s.getType()), "")}] active={safe(lambda s=sf: str(s.isActive()))}')
            for pn in safe(lambda s=sf: [str(x) for x in s.properties()], []):
                pv = safe(lambda s=sf, n=pn: str(s.getString(n)), safe(lambda s=sf, n=pn: str([str(x) for x in s.getStringArray(n)])))
                if pv and pv not in ('[]', ''):
                    lines.append(f'  - {pn} = {pv[:100]}')
        for pn in ['number', 'edgedefault', 'custom', 'type', 'growthrate', 'elemsize', 'input', 'source', 'destination', 'hmax']:
            pv = safe(lambda ff=f, n=pn: str(ff.getString(n)), safe(lambda ff=f, n=pn: str([str(x) for x in ff.getStringArray(n)])))
            if pv and pv not in ('[]', 'None'):
                lines.append(f'- {pn} = {pv[:150]}')
        lines.append('')
    open(os.path.join(OUT, 'mesh_details.md'), 'w', encoding='utf-8').write('\n'.join(lines))
    say('mesh_details.md written')

    client.disconnect()
    say('== done', datetime.datetime.now().strftime('%T'))
except Exception as e:
    say('FAILED:', repr(e)[:300])
finally:
    try:
        if client is not None:
            client.disconnect()
    except Exception:
        pass
LOG.close()
