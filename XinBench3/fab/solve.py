"""Exact, offline oracles. This is an author tool; never needed in the public replay."""
from functools import lru_cache
from itertools import product, permutations
from pathlib import Path
import json
if __package__:from .model import *
else:from model import *
HERE=Path(__file__).resolve().parent
def bira(table,hold):
    @lru_cache(None)
    def dp(i,r,c,h,prev):
        if i==10:return 0,()
        out=[]
        for b in range(min(1 if prev==2 else 2,c,h)+1):
            for a in range(min(4,r)+1):
                z,p=dp(i+1,r-a,c-b,6 if i==4 else h-b,b)
                out.append((z+repair_loss(table[i][a+5*b],hold),((a,b),)+p))
        return min(out)
    z,p=dp(0,18,9,6,0)
    return z,dict(rows=[x for x,y in p],cols=[y for x,y in p])
def pair(table,_):
    @lru_cache(None)
    def dp(mask,b,last):
        i=mask.bit_count()
        if i==8:return 0,()
        out=[]
        for j in range(8):
            if mask>>j&1:continue
            for d,v in enumerate([0,1,1,2]):
                if v>b or last==d!=0:continue
                z,p=dp(mask|(1<<j),b-v,d)
                out.append((z+table[i][j][d],((j,d),)+p))
        return min(out)
    z,p=dp(0,5,0)
    return z,dict(mate=[x for x,y in p],phase=[y for x,y in p])
def code(table,_):
    @lru_cache(None)
    def dp(i,c,quad,changes,first,last):
        if i==16:return (0 if changes>0 or last==first else 10**12),()
        out=[]
        for t,w in enumerate((0,1,3,6)):
            d=(i>0 and t!=last)
            if w>min(c,quad)or changes<d:continue
            z,p=dp(i+1,c-w,13 if i%4==3 else quad-w,changes-d,first if i else t,t)
            out.append((z+table[i][t],(t,)+p))
        return min(out,default=(10**12,()))
    z,p=dp(0,34,13,6,-1,-1)
    return z,dict(mode=list(p))
def spare(table,_):
    # Fixed bit-spares make each word group independent.
    options=[]
    for b in product(range(4),repeat=4):
        v=[sum(v for j,v in enumerate(row) if j%4!=b[j//4])for row in table]
        w=[max(range(4),key=lambda j:v[i+j])for i in range(0,16,4)]
        a=dict(word=w,bit=list(b))
        options.append((loss('SPARE',a,table)[0],b,w))
    z,b,w=min(options)
    return z,dict(word=w,bit=list(b))
def rail(table,_):
    perms=list(permutations(range(4)))
    best=None
    for l,m in product(range(4),repeat=2):
        phase=[0,l,m,(-l-m)%4]
        costs={(i,b,c,d):rail_cost(table,[i,b+4,c+8,d+12],phase)for i,b,c,d in product(range(4),repeat=4)}
        for b,c,d in product(perms,repeat=3):
            z=sum(costs[i,b[i],c[i],d[i]]for i in range(4))
            if best is None or z<best[0]:
                best=z,dict(b=list(b),c=list(c),d=list(d),phase=phase[1:])
    return best
def trim(table,_):
    best=None
    for g in product(range(5),repeat=4):
        states={0:(0,())}
        for i in range(6):
            new={}
            for dd,pp in product(range(3),repeat=2):
                v=sum(trim_loss(row,dd,pp,g)for row in table[i::6])
                for b,(z,path)in states.items():
                    u=b+abs(dd-1)+abs(pp-1)
                    if u<=7:new[u]=min(new.get(u,(10**12,())),(z+v,path+((dd,pp),)))
            states=new
        z,p=min(states.values())
        if best is None or z<best[0]:best=z,{'global':list(g),'d':[x for x,y in p],'p':[y for x,y in p]}
    return best
def compute():
    tables=[json.loads((HERE/(name+'.json')).read_bytes())for name in ('public','holdout')]
    out={}
    for name,solver in zip(CODES,(bira,pair,code,spare,rail,trim),strict=True):
        sols=[solver(t[name],bool(i))for i,t in enumerate(tables)]
        for i,(z,a) in enumerate(sols):
            if illegal(name,a) or z!=loss(name,a,tables[i][name],bool(i))[0]:raise RuntimeError(name)
        out[name]=dict(public=sols[0][0],hidden=sols[1][0],gold=sols[0][1])
        train=sols[0][1];actual=loss(name,train,tables[1][name],True)[0]
        print(name,out[name],actual,'transfer gap %',round(100*(actual/sols[1][0]-1),2),flush=True)
    return out
if __name__=='__main__':
    import sys,hashlib
    v=compute();p=HERE/'controls.json'
    if sys.argv[1:]==['--write']:p.write_text(json.dumps(v,sort_keys=True,indent=2)+'\n')
    if json.loads(p.read_bytes())!=v:raise RuntimeError('oracle mismatch')
    print(hashlib.sha256(p.read_bytes()).hexdigest())
