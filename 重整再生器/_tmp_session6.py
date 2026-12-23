import sys, os, datetime
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
import mph

OUT = '_model_export'
LOG = open(os.path.join(OUT, 'session6_log.txt'), 'w', encoding='utf-8')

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
    say('== session6 start', datetime.datetime.now().strftime('%T'))
    client = mph.start(version='6.0')
    model = client.load('Regenerator14.mph')
    say('loaded')
    mj = model.java
    comp = mj.component('comp1')

    # 1. dl outlet pressure conditions (current)
    for ft in ['out1', 'out2', 'inl1', 'inl2']:
        f = comp.physics('dl').feature(ft)
        say(ft, '| p0=', safe(lambda f=f: str(f.getString('p0')), safe(lambda f=f: str(f.getString('U0')))),
            '| sel=', safe(lambda f=f: [int(x) for x in f.selection().entities(1)]))

    # 2. boundary similarity operators
    for ot in ['bndsim1', 'bndsim2']:
        o = comp.cpl(ot)
        say(ot, '| type=', safe(lambda o=o: str(o.getType())),
            '| 边界=', safe(lambda o=o: [int(x) for x in o.selection().entities(1)]),
            '| 域=', safe(lambda o=o: [int(x) for x in o.selection().entities(2)]))

    # 3. parameters of interest (direct get, bypassing regex parse)
    for pn in ['Velocity_Inward', 'Velocity_Inward_2', 'Q_gas_std', 'Q_makeup_std']:
        v = safe(lambda p=pn: str(mj.param().get(p)))
        d = safe(lambda p=pn: str(mj.param().descr(p)))
        say('param', pn, '=', v, '|', d)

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
