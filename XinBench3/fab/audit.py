"""Additional feasible engineering baselines, public/hidden separation and contract tests."""
from pathlib import Path
from unittest.mock import patch
from copy import deepcopy
from itertools import product,permutations
from statistics import median
from time import perf_counter
import tempfile, json, sys
if __package__:
    from . import suite as s
    from . import model
else:
    import suite as s
    import model
HERE=Path(__file__).resolve().parent
def need(ok):
    if not ok:raise RuntimeError('audit failure')
def baseline(c,t):
    # Uses only the public table. Never calls the closed scorer to make a choice.
    def key(a):return model.loss(c,a,t)[0]
    if c in ('BIRA','CODE'):
        x=s.bad(s.PREFIX+c)
        if c=='CODE':x['mode']=[1]*16
        while True:
            choices=[]
            for field in sorted(x):
                for i in range(len(x[field])):
                    y=deepcopy(x);y[field][i]+=1
                    if not model.illegal(c,y):choices.append(y)
            if not choices or min(map(key,choices))>=key(x):return x
            x=min(choices,key=key)
    if c=='PAIR':
        x={'mate':[],'phase':[]};b=5
        for row in t:
            _,j,d=min((row[j][d],j,d)for j in range(8) if j not in x['mate']
                      for d,w in enumerate([0,1,1,2])if w<=b and (d==0 or x['phase'][-1:]!=[d]))
            x['mate'].append(j);x['phase'].append(d);b-=(0,1,1,2)[d]
        return x
    if c=='SPARE':
        w=[max(range(4),key=lambda j:sum(t[i+j]))for i in range(0,16,4)]
        b=[max(range(4),key=lambda j:sum(row[i+j] for k,row in enumerate(t)if k%4!=w[k//4]))
           for i in range(0,16,4)]
        return dict(word=w,bit=b)
    if c=='RAIL':
        r={k:[]for k in 'bcd'}
        for i in range(4):
            _,best=min((model.rail_cost(t,[i,b+4,h+8,d+12],[0]*4),(b,h,d))
                       for b,h,d in product(range(4),repeat=3)
                       if b not in r['b'] and h not in r['c']and d not in r['d'])
            for k,x in zip('bcd',best):r[k].append(x)
        r['phase']=[0]*3
        return r
    if c=='TRIM':
        return min(({'d':[1]*6,'p':[1]*6,'global':list(g)}for g in product(range(5),repeat=4)),key=key)
    raise RuntimeError(c)
def audit():
    cases=s.cases();need(len(cases)==len(set(q['id']for q in cases))==6)
    report={};times=[]
    # Any call to open a holdout or reference table in public mode is a failure.
    read=s.data
    def public_only(n):
        need(n=='public')
        return read(n)
    with patch.object(s,'data',public_only):
        need(cases==s.cases())
        for q in cases:s.evaluate(q['id'],s.bad(q['id']),False)
    for q in cases:
        i=q['id'];c=s.identify(i);p=s.data('public')[c]
        g=s.gold(i);b=s.bad(i);base=baseline(c,p)
        report[c]={}
        for name,a in [('gold',g),('bad',b),('baseline',base)]:
            x=s.evaluate(i,a,False);y=s.evaluate(i,a,True)
            need(x['metrics']['feasible'] and y['metrics']['feasible'])
            need(x['metrics']['public']==y['metrics']['public'] and set(x['metrics'])=={'feasible','public'})
            if name=='gold':need(x['passed'] and y['passed'] and x['score']==100)
            if name=='bad':need(not x['passed']and not y['passed'])
            report[c][name]=dict(answer=a,public=x['metrics']['public']['cost'],
                held=y['metrics']['hidden']['cost'],passed=y['passed'],score=y['score'])
        for k in g:
            for x in [True,None,0.0,'0',-1,100,[],{},10**99]:
                a=deepcopy(g);a[k][0]=x
                need(not s.evaluate(i,a,True)['passed'])
            for x in (g[k][:-1],g[k]+[0],None):
                need(not s.evaluate(i,{**g,k:x},False)['passed'])
        for a in [[],None,True,1.1,{},dict(g,extra=0)]:
            need(s.evaluate(i,a,False)['score']==0)
        for _ in range(40):
            t=perf_counter();s.evaluate(i,g,True);times.append((perf_counter()-t)*1000)
        print(c,[ (r['public'],r['held'],r['passed'])for r in report[c].values()])
    # Simulate an unreadable table in memory. This must not become a model failure.
    with patch.object(Path,'read_bytes',side_effect=OSError):
        try:s.evaluate(i,g,False)
        except RuntimeError:pass
        else:raise RuntimeError('I/O fault silently accepted')
    with patch.object(Path,'read_bytes',return_value=b'{}'):
        try:s.evaluate(i,g,False)
        except RuntimeError:pass
        else:raise RuntimeError('bad digest silently accepted')
    print('median/max ms',round(median(times),3),round(max(times),3))
    return report
if __name__=='__main__':
    x=audit();file=HERE/'baselines.json'
    if sys.argv[1:]==['--write']:file.write_text(json.dumps(x,sort_keys=True,indent=2)+'\n')
    need(json.loads(file.read_bytes())==x)
