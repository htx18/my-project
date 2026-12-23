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

client = None
try:
    say('== session3b start', datetime.datetime.now().strftime('%T'))
    client = mph.start(version='6.0')
    model = client.load('Regenerator14.mph')
    say('loaded')
    mj = model.java
    res = mj.result()

    n = res.numerical().create('tmpaves', 'AvSurface')
    n.set('data', 'dset1')

    def avg(e, expr, as_volume):
        safe(lambda: n.set('intvolume', as_volume))
        n.selection().set(e)
        n.set('expr', expr)
        v = val(safe(lambda: n.computeResult(), []))
        return v[0] if v else None

    maprows = ['# Entity map (2D axi, r/z centroids, revolved-weighted)', '',
               '| 实体 | 平均 r (m) | 平均 z (m) |', '|---|---|---|']
    for e in range(1, 19):
        r = avg(e, 'r', False)
        z = avg(e, 'z', False)
        say('boundary', e, 'r=', r, 'z=', z)
        maprows.append(f'| 边界 {e} | {r} | {z} |')
    for e in range(1, 6):
        r = avg(e, 'r', True)
        z = avg(e, 'z', True)
        say('domain', e, 'r=', r, 'z=', z)
        maprows.append(f'| 域 {e} | {r} | {z} |')

    safe(lambda: res.numerical().remove('tmpaves'))
    open(os.path.join(OUT, 'entity_map.md'), 'w', encoding='utf-8').write('\n'.join(maprows))
    say('entity_map.md written')

    client.disconnect()
    say('== done', datetime.datetime.now().strftime('%T'))
except Exception as e:
    say('FAILED:', repr(e))
finally:
    try:
        if client is not None:
            client.disconnect()
    except Exception:
        pass
LOG.close()
