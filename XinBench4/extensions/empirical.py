"""XinBench 4 — six offline, measured-data policy challenges. Standard library only."""
from pathlib import Path
import json, hashlib, math, os
from statistics import fmean

HERE = Path(__file__).resolve().parent / 'empirical_data'
PRIVATE = Path(os.environ.get('XIN_EMPIRICAL', HERE.parents[2] / 'private-xinbench/v4/empirical'))
NAMES = ('LAT','VOLT','VTS','MESS','ETCH','FIELD')
BOUNDS = {
    'LAT': [(0,3),(0,3),(1,2)]*2,
    'VOLT': [(-1,2),(-1,2),(-.5,.5)],
    'VTS': [(-2,2),(-2,2),(-1,2)],
    'MESS': [(.1,12),(.1,12)],
    'ETCH': [(0,2)]+[(-2,2)]*3,
    'FIELD': [(-10,10)]*7,
}

def _pairs(pairs):
    obj=dict(pairs)
    if len(obj)!=len(pairs):
        raise ValueError('duplicate keys')
    return obj

def parse(name, text):
    if not isinstance(text,str) or len(text)>2048:
        raise ValueError('length')
    x=json.loads(text,object_pairs_hook=_pairs)
    if type(x) is not dict or list(x)!=['w'] or type(x['w']) is not list:
        raise ValueError('format')
    w=x['w']
    for a,(lo,hi) in zip(w,BOUNDS[name],strict=True):
        if type(a) not in (int,float) or not lo<=a<=hi:
            raise ValueError('range')
    if name=='LAT':
        for i in [0,3]:
            if type(w[i])!=int or type(w[i+1])!=int or w[i]>=w[i+1]:
                raise ValueError('patterns')
    if name=='VOLT' and not .8<=w[0]+w[1]<=1.2: raise ValueError('gain')
    if name=='ETCH' and sum(abs(v) for v in w[1:])>3: raise ValueError('gain')
    if name=='FIELD' and not any(w): raise ValueError('all zero')
    return w

def load(name,tag):
    fname=f'{name}-{tag}.json'
    expected=json.loads((HERE/'manifest.json').read_bytes())['partitions'][fname]
    raw=(PRIVATE/fname).read_bytes()
    if hashlib.sha256(raw).hexdigest()!=expected:
        raise ValueError('measurement digest drift')
    return json.loads(raw)

def _p95(err):
    return sorted(err)[math.ceil(len(err)*.95)-1]

def score(name, w, rows):
    """All losses are minimized. The candidate cannot submit executable code."""
    if name=='LAT':
        losses=[[],[]]
        for axis,banks in rows:
            p=max(banks)
            if p<=0: continue
            i,j,g=w[axis*3:axis*3+3]
            err=g*max(banks[i],banks[j])/p-1
            losses[axis].append(max(err,-4*err))
        return [fmean(q) for q in losses]
    if name=='VOLT':
        a,b,c=w
        diff=[max(0,a*x+b*y+c)-z for x,y,z in rows]
        return [fmean(map(abs,diff)),math.sqrt(fmean(min(0,d)**2 for d in diff))]
    if name=='VTS':
        a,b,c=w
        err=[abs(max(0,x3+a*(x3-x2)+b*(x2-x1)+c)-y) for x1,x2,x3,y in rows]
        return [fmean(err),_p95(err)]
    if name=='MESS':
        errors=[[],[]]
        for band,t,y0,y1,y in rows:
            errors[band].append(abs((y0+(y1-y0)*t**w[band])/y-1))
        return [m(sub) for sub in errors for m in (fmean,_p95)]
    if name=='ETCH':
        a,b,c,d=w
        err=[abs(a*x+b*y+c*z+d*v-target) for x,y,z,v,target in rows]
        return [fmean(err),_p95(err)]
    if name=='FIELD':
        seen=0
        taken={1:0,5:0}
        hit={1:0,5:0}
        alarm=early=early_hit=0
        for day in rows:
            seen+=len(day)
            ranked=sorted(day,key=lambda item: -math.fsum(x*v for x,v in zip(item[0],w,strict=True)))
            alarm+=sum(y>0 for _,y in day)
            early+=sum(y==2 for _,y in day)
            for pct in (1,5):
                k=seen*pct//100-taken[pct]
                selected=ranked[:k]
                hit[pct]+=sum(y>0 for _,y in selected)
                if pct==5: early_hit+=sum(y==2 for _,y in selected)
                taken[pct]+=k
        return [(alarm-hit[1])/(seen-taken[1]), (alarm-hit[5])/(seen-taken[5]), 1-early_hit/early]
    raise ValueError('unknown empirical task')

def tasks():
    return json.loads((HERE/'tasks.json').read_text())

def grade(id,answer,public):
    name=id[4:] if isinstance(id,str) and id.startswith('EMP-') else None
    if name not in NAMES or type(public) is not bool:
        return {'pass':None,'feedback':'unknown task or mode'}
    try:
        w=parse(name,answer)
    except (TypeError,ValueError,RecursionError,OverflowError):
        return {'pass':False,'feedback':'invalid JSON policy or coefficient constraint'}
    try:
        card=json.loads((HERE/'cards.json').read_text())[name]
        cal=score(name,w,load(name,'cal'))
        ok=all(x<=cap+1e-12 for x,cap in zip(cal,card['max'],strict=True))
        if public:
            return {'pass':ok,'feedback':'calibration only '+json.dumps([round(v,9) for v in cal])}
        seal=(PRIVATE/'limits.json').read_bytes()
        if hashlib.sha256(seal).hexdigest()!=card['limit_file_sha256']: raise ValueError('limit drift')
        losses=score(name,w,load(name,'eval'))
        caps=json.loads(seal)[name]
        ok=ok and all(x<=cap+1e-12 for x,cap in zip(losses,caps,strict=True))
        return {'pass':ok,'feedback':'terminal accepted' if ok else 'terminal rejected'}
    except (OSError,KeyError,ArithmeticError,ValueError):
        return {'pass':None,'feedback':'measurement cache missing, changed, or unreadable'}
