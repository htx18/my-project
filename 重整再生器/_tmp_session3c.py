import sys, os, datetime
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
import mph

OUT = '_model_export'
LOG = open(os.path.join(OUT, 'session3c_log.txt'), 'w', encoding='utf-8')

def say(*a):
    s = ' '.join(str(x) for x in a)
    print(s, flush=True)
    LOG.write(s + '\n'); LOG.flush()

def safe2(fn):
    try:
        return fn(), None
    except Exception as e:
        return None, repr(e)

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
    say('== session3c start', datetime.datetime.now().strftime('%T'))
    client = mph.start(version='6.0')
    model = client.load('Regenerator14.mph')
    say('loaded')
    mj = model.java
    res = mj.result()

    maprows = ['# Entity map (2D axi centroids)', '',
               '| 实体 | 平均 r (m) | 平均 z (m) |', '|---|---|---|']

    # boundaries via AvLine
    nl = res.numerical().create('tmpavl', 'AvLine')
    nl.set('data', 'dset1')
    def avg_line(e, expr):
        nl.selection().set(e)
        nl.set('expr', expr)
        v, err = safe2(lambda: val(nl.computeResult()))
        return (v[0] if v else None), err
    for e in range(1, 19):
        r, e1 = avg_line(e, 'r')
        z, e2 = avg_line(e, 'z')
        say('boundary', e, 'r=', r, 'z=', z, e1 or '', e2 or '')
        maprows.append(f'| 边界 {e} | {r} | {z} |')
    res.numerical().remove('tmpavl')

    # domains via AvSurface (2D domain average)
    ns = res.numerical().create('tmpavs', 'AvSurface')
    ns.set('data', 'dset1')
    def avg_dom(e, expr):
        ns.selection().set(e)
        ns.set('expr', expr)
        v, err = safe2(lambda: val(ns.computeResult()))
        return (v[0] if v else None), err
    for e in range(1, 6):
        r, err1 = avg_dom(e, 'r')
        z, err2 = avg_dom(e, 'z')
        say('domain', e, 'r=', r, 'z=', z, err1 or '', err2 or '')
        maprows.append(f'| 域 {e} | {r} | {z} |')
    res.numerical().remove('tmpavs')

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
