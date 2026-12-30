"""Bilingual stress-suite evidence replay, no model calls. Python 3.11+, ngspice 47."""
import sys,json,time,math,hashlib,shutil,subprocess,platform,statistics,itertools,re
from pathlib import Path
from unittest.mock import patch
OUT=Path(__file__).resolve().parent;ROOT=OUT.parent
sys.path.insert(0,str(ROOT))
import suite
S=suite.sim
def check(t,why='verification mismatch'):
    if not t:raise RuntimeError(why)
def sha(x):return hashlib.sha256(x).hexdigest()
def check_source():
    for row in (ROOT/'track.freeze').read_text().splitlines():
        h,p=row.split()
        check(sha((ROOT/p).read_bytes())==h,p)
    for key,v in S.support.INDEX.items():
        check(sha((S.SOURCE.parent/key).read_bytes())==v['sha256'],key)
def observed(n,c,log):
    v=c[3]/1000
    data=[float(l.split('=')[1].split()[0])for l in log.splitlines()if re.match(r'^obs[0-9]+\s+=',l)]
    check(all(math.isfinite(i)for i in data))
    if n=='EQ':
        l,r,x,y,q,i=data
        return dict(ready=min(l,r)*1000/v,skew=abs((r-l)*1e3),signal=x*1000-y*1000,disturb=q*1000/v,energy=-1e15*i*v)
    low_d,low_r,low_a,low_b,low_cap,high_d,high_r,high_a,high_b,high_cap,i=data
    return dict(seed=min(low_r-low_d,high_d-high_r)*1000,zero=(low_b-low_a)*1000/v,one=(high_a-high_b)*1000/v,
                restore=min(1000-low_cap*1000/v,high_cap*1000/v),energy=-1e15*i*v)
def remeasure(n,c,log,result):
    obs=observed(n,c,log)
    check(obs.keys()==result.keys()and all(abs(v-result[k])<=.000501 for k,v in obs.items()),'measurement '+c[0])
def independent(n,z,res,hidden):
    width=2*z['pre']+z['eq']if n=='EQ'else z['n']+z['p']
    d=res['metrics'];check(width==d['width'])
    expected=['width']if width>(31 if n=='EQ'else 70)else []
    check(set(d['bins'])==set(c[0]for c in S.VISIBLE+(S.FINAL if hidden else ())))
    for stage in ('PH'if hidden else'P'):
        energy=0
        for i,bin in enumerate('ABC'):
            tag=stage+bin;m=d['bins'][tag];energy+=m['energy']
            if n=='EQ':
                ok={'ready':m['ready']>=947,'skew':m['skew']<=13.8,'signal':m['signal']>=[935,573,285][i],'disturb':m['disturb']<=137.1}
            else:
                v=[971,890,720][i]
                ok={'seed':m['seed']>=[60,59,50][i],'zero':m['zero']>=v,'one':m['one']>=v,'restore':m['restore']>=780}
            expected.extend(tag+'.'+name for name,passed in ok.items()if not passed)
        check(round(energy,3)==d['energy'][stage])
        if round(energy,3)>(59.6 if n=='EQ'else 309):expected.append(stage+'.energy')
    check(d['violations']==expected and res['passed']==(not expected)and (res['score']==100)==(not expected))
    if not hidden:check(not any(c[0]in json.dumps(res)for c in S.FINAL),'final labels in public logs')
def negatives(cid,n):
    a=suite.gold(cid)
    bad=[[],0,None,{},dict(a,extra=3)]
    for k,(lo,hi,step)in S.RANGES[n].items():
        bad.append({j:y for j,y in a.items()if j!=k})
        for x in [False,True,float(a[k]),str(a[k]),float('nan'),float('inf'),[],{},lo-1,hi+1,10**1000,'1\n.control\n.endc']:
            bad.append(dict(a,**{k:x}))
        if step!=1:bad.append(dict(a,**{k:lo+1}))
    bad.append(dict(a,base=140,step=60)if n=='EQ'else dict(a,a=-10,b=0,c=10))
    with patch.object(S,'batch',side_effect=RuntimeError('input entered simulator'))as fake:
        for v in bad:
            result=suite.evaluate(cid,v,True)
            check(result['score']==0 and not result['passed']and not result['metrics'])
        check(fake.call_count==0)
    for fake in [dict(side_effect=RuntimeError('tool unavailable')),dict(return_value={'PA':{'raw':math.inf}}),dict(return_value={'PA':{'raw':math.nan}})]:
        with patch.object(S,'batch',**fake):
            try:suite.evaluate(cid,a,False)
            except RuntimeError:pass
            else:raise RuntimeError('tool error or nonfinite output became a verdict')
    return len(bad)
def verify(record):
    counts=0;results={};clock=[]
    emulate=S.simulate
    for row in suite.cases():
        cid=row['id'];n=cid.rsplit('-',1)[1]
        controls=results[cid]=dict(prompt_hash=sha(row['prompt'].encode()),rejected=negatives(cid,n),infra_raised=3)
        for method,expected in [(suite.gold,[True,True]),(suite.alternate,[True,True]),(suite.bad,[False,False]),(suite.visible_only,[True,False])]:
            answer=method(cid);name=method.__name__;sets=[]
            for hidden in [False,True]:
                trace={}
                def record_trace(n,z,c):
                    info={};m=emulate(n,z,c,info)
                    check(len(re.findall(r'^M[0-9]+ ',info['net'],re.M))==(9 if n=='EQ'else 14),'incorrect MOS count')
                    check('.control'not in info['net'].lower()and '.include'not in info['net'].lower())
                    remeasure(n,c,info['log'],m)
                    trace[c[0]]=info;return m
                start=time.perf_counter()
                with patch.object(S,'simulate',new=record_trace):
                    r=suite.evaluate(cid,answer,hidden)
                clock.append([n,name,hidden,round(time.perf_counter()-start,5)])
                independent(n,answer,r,hidden)
                check(set(trace)==set(r['metrics']['bins']))
                counts+=len(trace);sets.append(r)
            check([q['passed']for q in sets]==expected,method.__name__+' '+cid)
            for x,y in sets[0]['metrics']['bins'].items():check(sets[1]['metrics']['bins'][x]==y)
            saved={}
            for c in S.VISIBLE+S.FINAL:
                tag=c[0];t=trace[tag];dest=OUT/(n+'-'+name+'-'+tag+'.log')
                if record:dest.write_text(t['log'])
                remeasure(n,c,dest.read_text(),sets[1]['metrics']['bins'][tag])
                saved[tag]=dict(log=dest.name,sha256=sha(dest.read_bytes()),netlist_sha256=sha(t['net'].encode()))
                if name=='gold' and tag in ('PC','HC'):
                    net=OUT/(n+'-'+name+'-'+tag+'.cir')
                    if record:net.write_text(t['net'])
                    check(net.read_text()==t['net'])
            controls[name]=dict(design=answer,public=sets[0],final=sets[1],logs=saved)
        check(controls['gold']['design']!=controls['alternate']['design'])
        print(cid,'two feasible, one deficient, one public-only. Rejected',controls['rejected'],'invalid inputs.',flush=True)
    if record:
        exe=shutil.which('ngspice')or'/opt/homebrew/bin/ngspice'
        ver=subprocess.check_output([exe,'-n','-v'],text=True)
        info=dict(ngspice=ver,binary_sha256=sha(Path(exe).read_bytes()),python=platform.python_version(),klayout_required=False,seconds=clock)
        (OUT/'environment.json').write_text(json.dumps(info,indent=2)+'\n')
    path=OUT/'controls.json'
    if record:path.write_text(json.dumps(results,ensure_ascii=False,indent=2)+'\n')
    check(results==json.loads(path.read_bytes()))
    print(counts,'simulations. Timings median/max seconds',statistics.median(x[3]for x in clock),max(x[3] for x in clock),flush=True)
def audit_anchors(record):
    out={}
    train=json.loads((ROOT/'training.json').read_bytes())
    for n,rows in train.items():
        out[n]=[]
        for z in rows:
            result=suite.evaluate(suite.PREFIX+n,z['z'],True)
            independent(n,z['z'],result,True)
            for b in 'ABC':check(z['measurement']['P'+b]==result['metrics']['bins']['P'+b])
            check(not result['passed'],'anchor directly passes')
            out[n].append(dict(answer=z['z'],reject=result['metrics']['violations']))
    saved=OUT/'anchor_check.json'
    if record:saved.write_text(json.dumps(out,indent=2)+'\n')
    check(json.loads(saved.read_bytes())==out);print('All 17 training choices checked, no direct finalist.')
if __name__=='__main__':
    check_source();record='--record'in sys.argv
    verify(record)
    if '--anchors'in sys.argv:audit_anchors(record)
