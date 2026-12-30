"""Independent forward dynamic programming. No simulation, submissions or source downloads."""
from pathlib import Path
from unittest.mock import patch
from math import factorial,comb
from fractions import Fraction
from collections import defaultdict
from itertools import product
import json
if __package__:from . import suite as s
else:import suite as s

def need(x):
    if not x:raise RuntimeError('LOT validation failed')

def transition(t,i,r,j,b):
    old=t[i][1-r];new=t[j][b]
    x=new[0]-old[0];y=new[1]-old[1]
    return abs(x)+6*abs(y)+max(0,4*x-1000)+max(0,20*y-240)
def part(t,l,r,d,p):
    res=0
    for i in range(l+1,r):
        ratios=[Fraction(t[r][j]-t[l][j],r-l)*(i-l)for j in [0,1]]
        x,y=[t[i][j]-t[l][j]-ratios[j].__floor__()-2*b for j,b in enumerate([d,p])]
        res+=max(-x,4*x)+max(-y,5*y)+30*(x>4 or y>4)
    return res

def independent(tabs,code):
    weights=[(1,1,0),(0,0,1),(3,1,0)if code=='BEAT'else (1,3,0)]
    def prices(fn,*args):
        a,b,h=[fn(t,*args)for t in tabs]
        return a+b,h,3*a+b if code=='BEAT'else a+3*b
    def relax(out,key,x,c):
        v=x[0]+c[0],x[1]+c[1],x[2]+c[2]
        z=out.get(key)
        out[key]=v if z is None else (min(v[0],z[0]),min(v[1],z[1]),min(v[2],z[2]))
    if code=='BEAT':
        E={(i,a,j,b):prices(transition,i,a,j,b)for i,a,j,b in product(range(12),range(2),range(12),range(2))}
        state={(1,0,0,0):(0,0,0)}
        for step in range(1,12):
            out={}
            for (mask,i,a,n),x in state.items():
                for j in range(1,12):
                    if mask>>j&1:continue
                    for b in range(2-a):
                        if n+b<=5:relax(out,(mask|1<<j,j,b,n+b),x,E[i,a,j,b])
            state=out
        out={}
        for (_,i,a,n),x in state.items():
            if n==5:relax(out,0,x,E[i,a,0,0])
        return out[0],factorial(11)*comb(7,5)
    E={(l,r,d,p):prices(part,l,r,d,p)for l in range(30)for r in range(l+2,min(l+8,32))
       for d,p in product(range(4),repeat=2)if d+p<=4}
    state={(0,0):(0,0,0)}
    count={(0,0):1}
    for step in range(7):
        out={};cnt=defaultdict(int)
        for (l,b),x in state.items():
            for r in range(l+2,min(l+8,32)):
                for d,p in product(range(4),repeat=2):
                    if d+p<=4 and b+d+p<=15:
                        k=(r,b+d+p)
                        relax(out,k,x,E[l,r,d,p])
                        cnt[k]+=count[l,b]
        state=out;count=cnt
    return tuple(map(min,zip(*(v for (j,_),v in state.items()if j==31)))),sum(n for (j,_),n in count.items()if j==31)

def run():
    data=s.read('public')+[s.read('hidden')]
    for q in s.cases():
        i=q['id'];c=s.key(i)
        values,n=independent([z[c]for z in data],c)
        lo,lim,hl,hlim,_=s.RULE[c]
        need(values[:2]==(lo,hl))
        for fn in [s.gold,s.bad,s.visible_only]:
            a=fn(i)
            z=s.evaluate(i,a,True);v=s.evaluate(i,a,False)
            need(v['passed']==(fn!=s.bad) and z['passed']==(fn==s.gold))
            need(v['metrics']['public']==z['metrics']['public'] and 'hidden'not in v['metrics'])
            m=z['metrics']['public']
            if fn==s.gold:need(values[2]==(3*m['A']+m['B'] if c=='BEAT'else m['A']+3*m['B']))
            if fn==s.visible_only:need(m['cost']==lo)
        g=s.gold(i)
        for k in g:
            for x in [False,0.,'1',None,99,-1]:
                need(not s.evaluate(i,{**g,k:[x]+g[k][1:]},True)['passed'])
        need(not s.evaluate(i,dict(g,extra=1),True)['passed'])
        read=s.read
        def public(name):
            need(name=='public')
            return read(name)
        with patch.object(s,'read',public):need(s.evaluate(i,g,False)['passed'])
        print(c,'legal',n,'public min, hidden min, reweighted min',values,flush=True)
if __name__=='__main__':run()
