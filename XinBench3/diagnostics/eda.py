"""No model calls or results. Independent design-space checks on frozen EDA tasks."""
import sys,pathlib,json,hashlib,math,random,os,statistics
HERE=pathlib.Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from bench import suite,pack,check,verify,sha
def ana():
    module=suite('ANA');sim=module.sim
    out={}
    for case in module.cases():
        i=case['id'];n=i.split('-')[-1]
        dims={k:list(range(lo,hi+1,step))for k,(lo,hi,step)in sim.BOUNDS[n].items()}
        rng=random.Random('XB3-independent-64-'+n)
        rows=[]
        for j in range(64):
            a={k:rng.choice(grid)for k,grid in dims.items()}
            v=module.evaluate(i,a,True)
            spec=module.SPECS[n];metrics=v['metrics']['corners']
            pub=all((x[k]>=s if s>0 else x[k]<=abs(s))for k,s in spec.items() for c,x in metrics.items() if c.startswith('P'))
            check(pub or not v['passed'])
            rows.append([a,pub,v['passed'],v['score'],sha(metrics)])
        s=sorted(x[3] for x in rows)
        out[i]=dict(space=math.prod(map(len,dims.values())),n=len(s),distinct=len({sha(x[0]) for x in rows}),public=sum(x[1]for x in rows),
           final=sum(x[2]for x in rows),median=statistics.median(s),p90=s[math.ceil(.9*len(s))-1],maximum=max(s),samples=rows)
        print(i,{k:v for k,v in out[i].items()if k!='samples'},flush=True)
    return out
def dfm():
    from layout.design import allstats
    import numpy as np
    module=suite('DFM')
    methods=['minimum','maximum','deficit','variation','jump','projection']
    out={}
    for n,bounds in module.LIMITS.items():
        i='XB3-DFM-'+n
        sel,p,h=allstats(n)
        def passing(z):
            good=np.ones(len(sel),dtype=bool)
            for k,t in bounds.items():
                vals=z[:,methods.index(k)]
                good &= vals>=t if t>0 else vals<=-t
            return good
        pub,unseen=passing(p),passing(h)
        final=pub & unseen
        for j in [0,len(sel)-1,len(sel)//2,int(np.nonzero(final)[0][0]),int(np.nonzero(pub & ~unseen)[0][0])]:
            a={'slots':sel[j].tolist()}
            v=module.evaluate(i,a,True)
            check(v['passed']==bool(final[j]))
            for label,x in [('public',p),('hidden',h)]:
                actual=v['metrics'][label+'_metrics']
                check({k:int(x[j,methods.index(k)])for k in bounds}==actual)
        out[i]=dict(space=len(sel),public=int(pub.sum()),final=int(final.sum()),hidden_only=int((~pub&unseen).sum()),
                   share=float(final.mean()),conditional=float(final.sum()/pub.sum()))
        print(i,out[i],flush=True)
    return out
if __name__=='__main__':
    verify()
    kind=sys.argv[1];d={'ana':ana,'dfm':dfm}[kind]()
    f=HERE/(kind+'.json');b=pack(d)+b'\n'
    if f.exists():check(f.read_bytes()==b)
    else:f.write_bytes(b)
