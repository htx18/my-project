import sys, os, datetime
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
import mph

OUT = '_model_export'
LOG = open(os.path.join(OUT, 'session5_log.txt'), 'w', encoding='utf-8')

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
    say('== session5 start', datetime.datetime.now().strftime('%T'))
    client = mph.start(version='6.0')
    model = client.load('Regenerator14.mph')
    say('loaded')
    mj = model.java
    comp = mj.component('comp1')

    lines = ['# ht.porous1 subfeatures + definition operators', '']
    porous = comp.physics('ht').feature('porous1')
    for gt in safe(lambda: [str(x) for x in porous.feature().tags()], []):
        g = porous.feature(gt)
        lines.append(f'## porous1.`{gt}` [{safe(lambda x=g: str(x.getType()), "")}] active={safe(lambda x=g: str(x.isActive()))}')
        for st in safe(lambda x=g: [str(y) for y in x.feature().tags()], []):
            sf = g.feature(st)
            sel2 = safe(lambda s=sf: [int(y) for y in s.selection().entities(2)])
            sel1 = safe(lambda s=sf: [int(y) for y in s.selection().entities(1)])
            lines.append(f'- `{st}` [{safe(lambda s=sf: str(s.getType()), "")}] active={safe(lambda s=sf: str(s.isActive()))} '
                         f'域={sel2} 边界={sel1}')
            for pn in ['Tustr', 'T0', 'Q0', 'heatSourceType', 'Temperature']:
                pv = safe(lambda s=sf, n=pn: str(s.getString(n)))
                if pv:
                    lines.append(f'    {pn} = {pv[:120]}')
        lines.append('')

    for ot in ['intop1', 'aveop1', 'aveop2']:
        o = comp.cpl(ot)
        sel2 = safe(lambda x=o: [int(y) for y in x.selection().entities(2)])
        sel1 = safe(lambda x=o: [int(y) for y in x.selection().entities(1)])
        lines.append(f'## {ot} [{safe(lambda x=o: str(x.getType()), "")}] 域={sel2} 边界={sel1} '
                     f'active={safe(lambda x=o: str(x.isActive()))}')
    open(os.path.join(OUT, 'porous_subfeatures.md'), 'w', encoding='utf-8').write('\n'.join(lines))
    say('porous_subfeatures.md written')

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
