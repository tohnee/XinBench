"""Independent checks from prompt text, derived counts, and optionally the original archive.
No imports from build.py / audit.py, no network access, no file writes.
"""
import argparse,collections,hashlib,itertools as it,json,os,re,sys,zipfile
from pathlib import Path
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from engine.grade import controls
REV='56b34b8b25097fbe9cbcf58b279a218d37e5362c'
def verify_raw(path,facts):
    m=json.loads((HERE/'manifest.json').read_bytes())
    assert hashlib.sha256(path.read_bytes()).hexdigest()==m['sha256']
    with zipfile.ZipFile(path) as z:
        assert z.comment.decode()==REV
        names=[p for p in z.namelist()if not p.endswith('/')]
        assert len(names)==len(m['files'])
        for p in names:
            r=z.read(p)
            assert m['files'][p.split('/',1)[1]]==[len(r),hashlib.sha256(r).hexdigest()]
        for board,br in facts.items():
            previous=None
            for a in br['calibration']+br['hidden']:
                text=z.read(next(n for n in names if n.endswith('/'+board.replace('-','')+'-0.%02d.bin'%(a['mV']//10)))).decode('ascii')
                raw=bytes.fromhex(text)
                assert raw[::2]==raw[1::2]
                # Work from the SECOND byte and native integers. No nibble scanning.
                packed=raw[1::2];n=br['segments']
                assert len(packed)==1024*n
                cur=[int.from_bytes(packed[j:j+1024],'little')for j in range(0,len(packed),1024)]
                group={str(i):8192-x.bit_count()for i,x in enumerate(cur)if x.bit_count()<8192}
                assert a['by_segment']==group
                assert len(group)==a['affected_segments'] and sum(group.values())==a['paired_errors']
                assert a['ods_zero_bits']==2*sum(group.values())
                assert len(packed)-packed.count(255)==a['affected_records']
                if previous is not None:
                    assert sum((old & ~new).bit_count()for old,new in zip(previous,cur))==a['gained']
                    assert sum((~old & new).bit_count()for old,new in zip(previous,cur))==a['disappeared']
                if 'mask204' in a:
                    assert a['mask204']==[[i,255-b]for i,b in enumerate(packed[204*1024:205*1024])if b!=255]
                previous=cur
    print('Raw ZIP verified. Both byte copies, segment counts, changes, sparse ECC event list and 14 dump totals agree.')
def rows(r):
    return [list(map(int,x.split(',')))for x in r['prompt'].splitlines()if re.fullmatch(r'[0-9,]+',x)]
def by_zone(record):
    y=record['by_segment']
    edges=[(890*j+15)//16 for j in range(17)]
    out=[]
    for lo,hi in zip(edges,edges[1:]):
        v=[y.get(str(i),0)for i in range(lo,hi)]
        out.append([sum(v),len(v)-v.count(0)])
    return out
def kc_tables(br):
    return [[j+1,*a,*b,*c]for j,(a,b,c) in enumerate(zip(*(by_zone(r)for r in br['calibration'][2:])))]
def exact_pipe(r,br):
    inp=rows(r)
    assert inp==[[i,*v]for i,_,_,*v in kc_tables(br)]
    scores=[]
    for lengths in it.product(range(2,7),repeat=4):
        if sum(lengths)!=16:continue
        t=[];idx=0;cuts=[]
        for speed,n in zip([3,4,3,5],lengths):
            work=sum(5*f+3*g+2*h+4*j for _,f,g,h,j in inp[idx:idx+n])
            idx+=n;cuts.append(idx);t.append(n*2-(-work//speed))
        scores.append((max(t),sum(x*x for x in t),sum(t),cuts[:-1]))
    best=min(scores)
    assert r['answer']==[len(scores),*best[-1],*best[:3],sum(x[:3]==best[:3]for x in scores)]
def exact_ecc(r,br):
    masks=[list(map(int,x))for x in re.findall(r'\b(\d+)/(\d+)\b',r['prompt'])if x!=('r','32')]
    # Only the event list has two literal numeric operands.
    assert masks==br['calibration'][-1]['mask204']
    n=sum(m.bit_count()for _,m in masks)
    outcomes=[]
    for a in range(5):
        for b in range(a+1,5):
            for s in [1,3]:
                v=[0]*128
                for row,m in masks:
                    for k,x in enumerate(format(m,'08b')[::-1]):
                        if x=='0':continue
                        lane=(row//(2**a)%4)^(row//(2**b)%4)^(k*s%4)
                        v[4*(row//32)+lane]+=1
                outcomes.append((n-v.count(1),128-v.count(0)-v.count(1),max(v),a,b,s))
    best=min(outcomes)
    assert r['answer']==[n,*best[3:],*best[:3],sum(x[:3]==best[:3]for x in outcomes)]
def check_portfolio(r,estimated,real):
    assert set(estimated)==set(real)
    assert r['utilities']=={','.join(map(str,x)):s for x,s in real.items()}
    b=max(real.values());best=min(k for k,v in real.items()if v==b)
    assert r['answer']==list(best) and r['optima']==list(real.values()).count(b)
    baseline=min(((-v,k) for k,v in estimated.items()))[1]
    assert list(baseline)==r['baseline']['choice']
    freq=collections.Counter(real.values());n=len(real);higher=passed=0
    for score in sorted(freq,reverse=True):
        if 10*higher<=n:passed+=freq[score]
        if score==real[baseline]:
            assert r['baseline']['result']==dict(passed=10*higher<=n,reason='top_decile'if 10*higher<=n else 'below_decile',
                      quality=round(100*(n-higher)/n,5),utility=score,optimal=score==b,best=b,regret=b-score,
                      tied=freq[score],n=n,strictly_better=higher)
        higher+=freq[score]
    assert r['random_pass']==passed/n and len(freq)>10
    print(r['id'],n,'actions,',len(freq),'distinct utilities,',passed,'pass, best',b,
          'calibration-only utility',real[baseline],'quality',r['baseline']['result']['quality'])
def blind_select(r,br):
    t=rows(r)
    assert t==kc_tables(br)
    val1,val2=map(by_zone,br['hidden']);real={};estimated={}
    for bonus in range(4):
        groups=[list(it.combinations(range(j*4,j*4+4),1+(j==bonus)))for j in range(4)]
        for y in it.product(*groups):
            p=sum(y,());k=tuple(1+x for x in p)
            real[k]=sum(9*val1[i][0]+15*val1[i][1]+3*val2[i][0]+5*val2[i][1]for i in p)
            estimated[k]=sum(3*t[i][-2]+5*t[i][-1]for i in p)
    check_portfolio(r,estimated,real)
def blind_slots(r,br):
    lines=[s.split()for s in r['prompt'].splitlines()if re.match(r'^[1-8] \d+/',s)]
    assert len(lines)==8
    observed=[q['by_segment']for q in br['calibration'][2:]]
    left,right=[q['by_segment']for q in br['hidden']]
    real={};estimated={};pri=[]
    for j,line in enumerate(lines):
        assert int(line[0])==j+1
        lo=(2060*j+7)//8;hi=(2060*(j+1)+7)//8
        z=sorted([[i]+[v.get(str(i),0)for v in observed]for i in range(lo,hi)],key=lambda q:(q[3],q[2],-q[0]),reverse=True)
        assert z[:4]==[list(map(int,x.split('/')))for x in line[1:]]
        pri.append(z[:4])
    def expand(x,rem,a,b):
        if len(x)==8:
            if not rem:estimated[x]=a;real[x]=b
            return
        for count in range(min([rem,4,6-x[-1]if x else 4])+1):
            expand(x+(count,),rem-count,a,b)
            if count<4:
                i,_,_,v=pri[len(x)][count]
                a+=v
                b+=3*left.get(str(i),0)+right.get(str(i),0)
    expand((),12,0,0);check_portfolio(r,estimated,real)
def main():
    if not __debug__:raise RuntimeError('run without -O')
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--raw',nargs='?',type=Path,const=HERE.parents[1]/'private-xinbench'/'BRAM-original'/(REV+'.zip'))
    arg=p.parse_args()
    facts=json.loads((HERE/'facts.json').read_bytes());q=json.loads((HERE/'items.json').read_bytes())
    assert [r['id']for r in q]==['XB2-BRAM-'+s for s in ('PIPE','ECC','B1','B2')]
    if arg.raw:verify_raw(arg.raw,facts)
    k=facts['KC705-B'];v=facts['VC707']
    assert [r['mV']for r in k['calibration']+k['hidden']]==[590,580,570,560,550,540,530]
    assert [r['mV']for r in v['calibration']+v['hidden']]==[600,590,580,570,560,550,540]
    for i,r in enumerate(q):
        assert r['kind']==('exact'if i<2 else 'blind') and r['family']=='BRAM' and r['material']=='silicon_readback'
        assert 0<len(r['prompt'])<5000 and r['tol']==0
    exact_pipe(q[0],k);exact_ecc(q[1],v);blind_select(q[2],k);blind_slots(q[3],v)
    print('All four tasks independently verified.',sum(controls(r)for r in q),'grader controls.')
if __name__=='__main__':main()
