"""Deterministic legal-policy diagnostics. No answers, model calls or hardware replays."""
import sys
sys.dont_write_bytecode = True
from pathlib import Path
import json
import os
import argparse
from bisect import bisect_right
from functools import cache
from hashlib import sha256
from itertools import product
from statistics import median
from math import ceil

HERE = Path(__file__).resolve().parent
BASE = HERE.parents[1]
FAB = BASE / 'fab'
N = 4096
SEED = 'XinBench3/FAB-uniform/20261230/v1'
MANIFEST = 'ccd81cd89fc8916a9ba1161684ea40deabed1e290c91d07cb6accb43e672bc5d'
CODES = ('BIRA','PAIR','CODE','SPARE','RAIL','TRIM')
# Fixed tolerances in the questions. Optima are independently derived below.
MARGINS = dict(zip(CODES,[(3,12),(2,9),(1,3),(2,10),(3,8),(2,14)]))

def check(ok, message):
    if not ok:
        raise RuntimeError(message)

def integrity():
    p = FAB / 'MANIFEST.sha256'
    check(sha256(p.read_bytes()).hexdigest()==MANIFEST, 'frozen manifest mismatch')
    pins = {line[66:]:line[:64] for line in p.read_text().splitlines()}
    for name in ['__init__.py','public.json','holdout.json','model.py','suite.py','counts.py','controls.json']:
        check(sha256((FAB/name).read_bytes()).hexdigest()==pins[name], name)
    return json.loads((FAB/'public.json').read_bytes()), json.loads((FAB/'holdout.json').read_bytes())

def ranks(code, size):
    # Accept an integer number of full residue classes. No floating point.
    ceiling = (1<<256)//size*size
    counter = accepted = 0
    while accepted<N:
        z = int.from_bytes(sha256(f'{SEED}/{code}/{counter}'.encode('ascii')).digest(),'big')
        counter += 1
        if z<ceiling:
            accepted += 1
            yield z%size

def transitions(code, public, hidden):
    """One distinct path per legal policy. Every edge is (action, public loss, hidden loss, suffix state)."""
    tables = public,hidden
    def bira(s):
        i,r,c,half,prev = s or (0,18,9,6,False)
        for u in range(min(4,r)+1):
            for v in range(min(c,half,1 if prev else 2)+1):
                costs = []
                for t,threshold in zip(tables,(18,50)):
                    x = t[i][5*v+u]
                    costs.append(3*x if x<=threshold else 13*x+45-10*threshold)
                nxt=(i+1,r-u,c-v,6 if i==4 else half-v,v==2)
                yield (u,v),*costs,None if i==9 else nxt
    def pair(s):
        mask,b,prev = s or (255,5,-1)
        i=8-mask.bit_count()
        for j in range(8):
            flag=1<<j
            if not mask&flag:continue
            for d,price in enumerate((0,1,1,2)):
                if price>b or (d and d==prev):continue
                nxt = mask^flag,b-price,d
                yield (j,d),public[i][j][d],hidden[i][j][d],None if mask==flag else nxt
    def ecc(s):
        i,b,q,left,first,prev = s or (0,34,13,6,-1,-1)
        for mode,price in enumerate((0,1,3,6)):
            count=(i>0 and prev!=mode)+(i==15 and mode!=first)
            if count>left or price>min(b,q):continue
            nxt=i+1,b-price,13 if i in (3,7,11) else q-price,left-count,mode if i==0 else first,mode
            yield mode,public[i][mode],hidden[i][mode],None if i==15 else nxt
    def spare(s):
        if not s:
            for bit in product(range(4),repeat=4):
                yield bit,0,0,(0,bit)
            return
        i,bit=s
        by_row=[]
        for t in tables:
            charges=[]
            for row in t[4*i:4*i+4]:
                count=sum(row)-sum(row[j*4+b]for j,b in enumerate(bit))
                charges.append(max(count,3*count-44))
            by_row.append(charges)
        for w in range(4):
            yield w,*(sum(r)-r[w]for r in by_row),None if i==3 else (i+1,bit)
    @cache
    def pulse(i,abc,phase):
        out=[]
        for t in tables:
            cost=0
            for j in range(4):
                d,p=-18400,-12980
                for bank,(f,k)in enumerate(zip((i,)+abc,(0,)+phase,strict=True)):
                    x,y=t[bank*4+f][(j+k)&3]
                    d+=x
                    p+=y
                cost+=abs(d)+2*abs(p)+max(0,5*d-800)+max(0,6*p-660)
            out.append(cost)
        return out
    def rail(s):
        if not s:
            for x,y in product(range(4),repeat=2):
                phase=x,y,(-x-y)%4
                yield phase,0,0,(0,phase,(15,15,15))
            return
        i,phase,available=s
        options=[[v for v in range(4)if mask&(1<<v)]for mask in available]
        for abc in product(*options):
            nxt=i+1,phase,tuple(mask^(1<<v)for mask,v in zip(available,abc))
            yield abc,*pulse(i,abc,phase),None if i==3 else nxt
    @cache
    def calibration(g,i,d,p):
        a,b,c,t=g
        out=[]
        for tab in tables:
            value=0
            for hot,slow,x,y in tab[i::6]:
                # Positive errors indicate underestimation of the measured drift.
                ed=x-43-5*a-10*d+10*c*slow-(4*t-8)*hot
                ep=y-56-7*b-14*p-8*c*slow+(4*t-8)*hot
                value+=max(3*ed,-ed)+max(4*ep,-ep)+60*(ed>20 or ep>28)
            out.append(value)
        return out
    def trim(s):
        if not s:
            for g in product(range(5),repeat=4):
                yield g,0,0,(g,0,7)
            return
        g,i,b=s
        for d,p in product(range(3),repeat=2):
            left=b-(d!=1)-(p!=1)
            if left<0:continue
            yield (d,p),*calibration(g,i,d,p),None if i==5 else (g,i+1,left)
    return dict(BIRA=bira,PAIR=pair,CODE=ecc,SPARE=spare,RAIL=rail,TRIM=trim)[code]

def assemble(code,path):
    if code=='BIRA':return dict(zip(('rows','cols'),map(list,zip(*path))))
    if code=='PAIR':return dict(zip(('mate','phase'),map(list,zip(*path))))
    if code=='CODE':return {'mode':path}
    if code=='SPARE':return {'word':path[1:],'bit':list(path[0])}
    if code=='RAIL':return dict(phase=list(path[0]),**dict(zip('bcd',map(list,zip(*path[1:])))))
    if code=='TRIM':return {'global':list(path[0]),**dict(zip(('d','p'),map(list,zip(*path[1:]))))}
    raise ValueError(code)

def graph(code,p,h):
    edges=transitions(code,p,h)

    @cache
    def suffix(s):
        if s is None:return 1,0,0
        count,mp,mh=0,10**20,10**20
        for _,x,y,next_state in edges(s):
            n,a,b=suffix(next_state)
            if n:
                count+=n
                mp=min(mp,x+a)
                mh=min(mh,y+b)
        return count,mp,mh

    @cache
    def branches(s):
        ends,items=[],[]
        count=0
        for step in edges(s):
            w=suffix(step[-1])[0]
            if w:
                count+=w
                ends.append(count)
                items.append(step)
        check(count==suffix(s)[0],'rank interval')
        return ends,items

    def decode(rank):
        s=()
        path=[]
        a=b=0
        while s is not None:
            ends,items=branches(s)
            k=bisect_right(ends,rank)
            if k:rank-=ends[k-1]
            action,x,y,s=items[k]
            path.append(action)
            a+=x
            b+=y
        check(rank==0,'rank not exhausted')
        return assemble(code,path),a,b

    @cache
    def passing(s,left,right):
        # Count public pass and intersection. A negative right budget is irrecoverable.
        n,a,b=suffix(s)
        if not n or a>left:return 0,0
        if s is None:return 1,int(right>=0)
        if b>right:right=-1
        public=joint=0
        for _,x,y,next_state in edges(s):
            u,v=passing(next_state,left-x,max(-1,right-y))
            public+=u
            joint+=v
        return public,joint

    def full(s=(),x=0,y=0):
        if s is None:
            yield x,y
            return
        for _,u,v,t in edges(s):
            yield from full(t,x+u,y+v)
    return suffix(()),decode,passing,full

def distribution(values):
    values=sorted(values)
    return dict(median=round(median(values),7),p90=values[ceil(9*len(values)/10)-1],
                p99=values[ceil(99*len(values)/100)-1],best=values[-1])

def results(code,p,h,expected,suite,model):
    (size,mp,mh),decode,passing,full=graph(code,p,h)
    check(expected==size,'independent counts')
    gp,gh=MARGINS[code]
    lp,lh=mp+mp*gp//100,mh+mh*gh//100
    check(suite.LIMITS[code]==(mp,gp,gh),'public reference')
    check(suite.data('controls')[code]['hidden']==mh,'hidden reference')
    def scores(x,y):
        pp=100*(x-mp)/(mp*gp)
        hp=100*(y-mh)/(mh*gh)
        return round(400/(4+pp),6),round(400/(4+max(pp,hp)),6)
    def flags(x,y):
        return x<=lp,x<=lp and y<=lh
    def summary(rows):
        u,v=zip(*rows)
        return dict(public_pass=sum(u),joint_pass=sum(v),public_rate=sum(u)/len(rows),joint_rate=sum(v)/len(rows))
    public_count,joint_count=passing((),lp,lh)
    exact=dict(legal=size,public_min=mp,hidden_min=mh,public_limit=lp,hidden_limit=lh,
               public_pass=public_count,joint_pass=joint_count,public_rate=public_count/size,
               joint_rate=joint_count/size)
    if code in ('SPARE','RAIL'):
        rows=[]
        values=[]
        for x,y in full():
            rows.append(flags(x,y))
            values.append(scores(x,y)[1])
        check(len(rows)==size,'enumeration mismatch')
        for k,v in summary(rows).items():check(exact[k]==v,'exact check '+k)
        exact['joint_score']=distribution(values)
        del rows,values
    seen={}
    digest=sha256()
    public_scores=[]
    final_scores=[]
    passes=[]
    for j,rank in enumerate(ranks(code,size)):
        ans,x,y=decode(rank)
        canonical=json.dumps(ans,sort_keys=True,separators=(',',':'))
        check(seen.setdefault(canonical,rank)==rank,'noninjective rank')
        digest.update(f'{rank} {canonical} {x} {y}\n'.encode('ascii'))
        check(model.illegal(code,ans)is None,'illegal sample')
        check(model.loss(code,ans,p,False)[0]==x and model.loss(code,ans,h,True)[0]==y,'loss mismatch')
        a,b=scores(x,y)
        f=flags(x,y)
        if j<8 or j==N-1:
            for mode in (False,True):
                got=suite.evaluate('XB3-FAB-'+code,ans,mode)
                check(got['passed']==f[mode] and got['score']==(a,b)[mode],'frozen grader mismatch')
        public_scores.append(a)
        final_scores.append(b)
        passes.append(f)
    check(len(passes)==N,'sample count')
    sample=dict(n=N,unique=len(seen),**summary(passes),public_score=distribution(public_scores),
                joint_score=distribution(final_scores),rank_policy_loss_sha256=digest.hexdigest())
    print(code,size,'exact',public_count,joint_count,'sample',sample['public_pass'],sample['joint_pass'],
          sample['joint_score'],flush=True)
    return dict(sample=sample,exact=exact)

def run():
    p,h=integrity()
    sys.path.insert(0,str(BASE))
    from fab import counts,model,suite
    import gc
    sizes=counts.sizes()
    report={'seed':SEED,'frozen_manifest_sha256':MANIFEST,'draws_per_task':N,
            'scheme':'uniform legal policies with replacement via integer suffix counts and SHA-256 rejection',
            'summary':'median = middle-pair mean, p90/p99 = nearest rank, best = maximum in sample or exact enumeration',
            'cases':{}}
    for c in CODES:
        report['cases'][c]=results(c,p[c],h[c],sizes[c],suite,model)
        gc.collect()
    return report

if __name__=='__main__':
    if hasattr(os,'nice') and os.nice(0)<12:os.nice(12-os.nice(0))
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write',action='store_true')
    args=parser.parse_args()
    target=HERE/'results.json'
    out=(json.dumps(run(),indent=2,sort_keys=True,allow_nan=False)+'\n').encode('utf-8')
    if args.write:target.write_bytes(out)
    check(target.read_bytes()==out,'results mismatch')
    print('verified',sha256(out).hexdigest())
