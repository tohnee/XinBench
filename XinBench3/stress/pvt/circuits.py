"""New PVT stress fixtures. Only read the pinned VTG card loader and deck primitives."""
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
import hashlib,subprocess,importlib.util,shutil,tempfile,math,re,json,os
HERE=Path(__file__).resolve().parent
SOURCE=HERE.parents[1]/'analog'/'sim.py'
if hashlib.sha256(SOURCE.read_bytes()).hexdigest()!='1dcfbb098f86babf79473647d8de84b925c12da2b72efddd0059adb3999d763a':
    raise RuntimeError('analog support differs from pinned release')
spec=importlib.util.spec_from_file_location('_pvt_readonly',SOURCE)
support=importlib.util.module_from_spec(spec);spec.loader.exec_module(support)
# Tag, N/P card, mV, degC, load percent, stress percent. Index is the column bin.
VISIBLE=(('PA','nom','nom',1000,40,100,100),('PB','ss','nom',980,60,100,100),('PC','ss','ss',960,70,100,100))
DEV=(('XA','nom','nom',995,45,103,102),('XB','ss','nom',975,65,103,102),('XC','ss','ss',955,75,103,102))
FINAL=(('HA','nom','nom',996,44,103,101),('HB','ss','nom',976,64,103,101),('HC','ss','ss',956,74,103,101))
RANGES={'EQ':dict(pre=(5,22,1),eq=(2,16,1),base=(50,140,5),step=(0,60,5)),
        'SA':dict(n=(10,42,1),p=(12,52,1),fire=(70,225,5),a=(-40,40,5),b=(-40,40,5),c=(-40,40,5))}
def equalizer(d,z,i):
    v=d.v;t=z['base']+i*z['step'];cap=(16,22,29)[i]*d.k
    d.put(f'Vpre pe 0 pulse({v} 0 20p 8p 8p {t}p 3n)',
          f'Vread wl 0 pulse(0 {v} {t+46}p 8p 8p 300p 3n)',
          f'Cl l 0 {cap}f',f'Cr r 0 {cap*.9}f',f'.ic v(l)={.08*v} v(r)={.92*v}')
    for side in ('l','r'):d.fet(side,'pe','vdd','P',z['pre'])
    d.fet('l','pe','r','P',z['eq'])
    d.cell('q','bq',3,8,1)
    d.fet('q','wl','l','N',5);d.fet('bq','wl','r','N',5)
    d.sample('l',t+42);d.sample('r',t+42)
    d.sample('l',300);d.sample('r',300)
    d.sample('bq','max v(bq) from=15p to=310p')
    d.sample('l','integ i(Vrail) from=10p to=310p')
    return d.finish(315),lambda l,r,x,y,q,charge:dict(ready=min(l,r)/v*1000,skew=abs(l-r)*1000,signal=(x-y)*1000,disturb=q*1000/v,energy=-charge*v*1e15)
def sense(d,z,i):
    v=d.v;t=z['fire'];cap=(76,86,96)[i]*d.k
    ref=v/2+((20,9,-20)[i]+z['abc'[i]])/1000
    d.put(f'Vaccess wl 0 pulse(0 {v+.33} 20p 8p 8p 750p 3n)',
          f'Vn ne 0 pulse(0 {v} {t}p 8p 8p 650p 3n)',
          f'Vp pe 0 pulse({v} 0 {t+8}p 8p 8p 650p 3n)')
    for x,stored in (('l',.11*d.z),('h',1-.11*d.z)):
        a=x+'a';b=x+'b';p=x+'p';n=x+'n';s=x+'s'
        d.put(f'C{a} {a} 0 {cap}f',f'C{b} {b} 0 {cap}f',f'C{s} {s} 0 21f',
            f'.ic v({a})={.5*v} v({b})={ref} v({s})={stored*v} v({p})={.5*v} v({n})={.5*v}')
        d.fet(s,'wl',a,'N',10)
        d.fet(n,'ne','0','N',48);d.fet(p,'pe','vdd','P',56)
        for j,k in ((a,b),(b,a)):
            d.fet(j,k,n,'N',z['n']);d.fet(j,k,p,'P',z['p'])
        for at in (t-2,440):
            d.sample(a,at);d.sample(b,at)
        d.sample(s,600)
    d.sample('la','integ i(Vrail) from=10p to=605p')
    def metrics(l,r,x,y,s,a,b,u,w,h,charge):
        return dict(seed=min(r-l,a-b)*1000,zero=(y-x)*1000/v,one=(u-w)*1000/v,
                    restore=min(v-s,h)*1000/v,energy=-charge*v*1e15)
    return d.finish(610),metrics
def validate(n,z):
    if type(n)!=str or n not in RANGES or type(z)!=dict or set(z)!=set(RANGES[n]):return '需要且仅允许规定的整数设计字段'
    for k,(lo,hi,s)in RANGES[n].items():
        x=z[k]
        if type(x)!=int or not lo<=x<=hi or (x-lo)%s:return f'{k} 需要整数 {lo} 至 {hi}，步长 {s}'
    if n=='EQ' and z['base']+2*z['step']>220:return '最长平台不得超过 220 ps'
    if n=='SA' and len(set(z[k]for k in 'abc'))>2:return 'a,b,c 最多共用两个不同的偏置码'
    return ''
def simulate(n,z,cond,trace=None):
    if validate(n,z)or type(cond)!=tuple or cond not in VISIBLE+DEV+FINAL:raise ValueError('untrusted design or fixture')
    i='ABC'.index(cond[0][-1]);d=support.Deck(cond)
    net,measure=(equalizer if n=='EQ'else sense)(d,z,i)
    binary=shutil.which('ngspice')or'/opt/homebrew/bin/ngspice'
    with tempfile.TemporaryDirectory(prefix='.trial-',dir=HERE)as t:
        (Path(t)/'pvt.cir').write_text(net)
        run=subprocess.run([binary,'-n','-b','pvt.cir'],text=True,timeout=10,capture_output=True,cwd=t,
                           env={'PATH':'/usr/bin:/bin:/opt/homebrew/bin','HOME':t,'LC_ALL':'C','OMP_NUM_THREADS':'1'})
    data=run.stdout+'\n'+run.stderr
    if trace is not None:trace.update(log=data,net=net)
    pairs=re.findall(r'^(obs\d+)\s*=\s*([-+0-9.eE]+)',data,re.M)
    if [k for k,v in pairs]!=d.names or run.returncode or re.search('(?i)aborted|fatal|failed!|timestep too small',data):
        raise RuntimeError('simulator failed to produce all measurements '+data[-640:])
    values=[float(v)for k,v in pairs]
    if not all(math.isfinite(v) for v in values):raise RuntimeError('nonfinite raw measurement')
    obs=measure(*values)
    if not all(math.isfinite(v)for v in obs.values()):raise RuntimeError('nonfinite result')
    return {k:round(v,3)for k,v in obs.items()}
def batch(n,z,conditions):
    try:
        with ThreadPoolExecutor(max_workers=len(conditions)) as pool:
            return dict(zip((c[0]for c in conditions),pool.map(lambda c:simulate(n,z,c),conditions)))
    except Exception as e:raise RuntimeError('ngspice PVT evaluation failed')from e
