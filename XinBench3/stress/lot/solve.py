from functools import cache
from pathlib import Path
import json
if __package__:from .policy import *
else:from policy import *
ROOT=Path(__file__).resolve().parent
def solve(c,tables,weights):
    def add(fn,*args):return sum(w*fn(t,*args)for w,t in zip(weights,tables)if w)
    if c=='BEAT':
        @cache
        def e(i,r,j,s):return add(edge,i,r,j,s)
        @cache
        def dp(mask,i,r,left):
            if not mask:return e(i,r,0,0),()
            best=(10**12,())
            for s in range(min(1-r,left)+1):
                if left-s>(mask.bit_count()-s)//2:continue
                m=mask
                while m:
                    f=m&-m;m-=f;j=f.bit_length()-1
                    z,p=dp(mask^f,j,s,left-s)
                    cost=z+e(i,r,j,s)
                    if cost<best[0]:best=(cost,((j,s),)+p)
            return best
        val,path=dp(4094,0,0,5)
        ans=dict(order=[0]+[v for v,_ in path],rev=[0]+[v for _,v in path])
    else:
        @cache
        def charge(i,j,d,p):return add(segment,i,j,d,p)
        @cache
        def dp(i,left,b):
            if left==0:return 0,()
            best=(10**12,())
            for j in range(i+2,min(i+7,31)+1):
                if not 2*(left-1)<=31-j<=7*(left-1):continue
                for d in range(4):
                    for p in range(4):
                        if d+p>min(b,4):continue
                        z,v=dp(j,left-1,b-d-p)
                        if z+charge(i,j,d,p)<best[0]:best=z+charge(i,j,d,p),((j,d,p),)+v
            return best
        val,path=dp(0,7,15);k,d,p=map(list,zip(*path))
        ans=dict(knots=[0]+k,d=d,p=p)
    dp.cache_clear()
    costs=[loss(c,ans,t)[0]for t in tables]
    if issue(c,ans) or val!=sum(w*z for w,z in zip(weights,costs)):raise RuntimeError('solver mismatch')
    return ans,costs
def build():
    alltab=json.loads((ROOT/'public.json').read_bytes())+[json.loads((ROOT/'hidden.json').read_bytes())]
    result={}
    for c in ('BEAT','GRID'):
        result[c]={}
        for w in [(1,0,0),(0,1,0),(0,0,1),(1,1,0),(1,3,0),(3,1,0)]:
            a,v=solve(c,[t[c]for t in alltab],w)
            print(c,w,v,flush=True)
            result[c][''.join(map(str,w))]=dict(answer=a,cost=v)
    return result
if __name__=='__main__':
    import sys
    p=ROOT/'oracles.json';r=build()
    if '--write'in sys.argv:p.write_text(json.dumps(r,sort_keys=True,indent=2)+'\n')
    if json.loads(p.read_bytes())!=r:raise RuntimeError('oracle drift')
