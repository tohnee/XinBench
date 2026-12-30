"""Offline controls and replay checks. Does not submit any model request."""
from pathlib import Path
import sys,json,hashlib,math,itertools,platform,time,shutil,subprocess,re
from unittest.mock import patch
import suite
S=suite.sim
D=Path(__file__).resolve().parent
OUT=D/'evidence'
def check(condition,why='control mismatch'):
    if not condition:raise RuntimeError(why)
def digest(data):return hashlib.sha256(data).hexdigest()
def hashes():
    for raw in (D/'track.freeze').read_text().splitlines():
        h,p=raw.split()
        check(digest((D/p).read_bytes())==h,'changed: '+p)
    for p,x in S.INDEX.items():check(digest((D/p).read_bytes())==x['sha256'],p)

def compute(n,a,c,log):
    # Parse raw voltage extrema, endpoint samples and charge integrals independently.
    y=[float(row.split('=')[1].split()[0]) for row in log.splitlines()if re.match(r'^obs\d+\s+=',row)]
    v=c[3]*.001
    z=lambda f:f*1000/v
    if n=='6T':
        l,h,r,q,b,t,u=y
        ans=[(h-l)*1e3,z(r),min(z(q),1000-z(b)),min(z(t),1000-z(u)),a['down']+a['up']+a['pass']]
    elif n=='8T':
        l,h,k,q=y
        ans=[z(l),z(h),z(k),q*(-1e15)*v,a['gate']+a['foot']+a['keep']]
    elif n=='BL':
        h,p,l,m,q=y
        ans=[z(h),1000-z(l),min(z(p),1000-z(m)),q*(-1e15)*v,a['n1']+a['n2']+a['p1']+a['p2']]
    else:
        lo,hi,cap=y
        ans=[c[3]/2-lo*1e3,hi*1e3-c[3]/2,z(cap),a['cell']*5+a['access']*10+(a['write']+a['read'])//5]
    return dict(zip(suite.SPECS[n],ans))
def verify_case(n,a,c,log,m):
    x=compute(n,a,c,log)
    check(x.keys()==m.keys() and all(abs(x[k]-m[k])<.000501 for k in x),n+' '+c[0]+' metrics')
def independently_check(n,result,conditions):
    values=result['metrics']['corners']
    check(set(values)==set(c[0]for c in conditions),'unexpected corner')
    limits=suite.SPECS[n]
    best={}
    for k,t in limits.items():
        col=[v[k] for v in values.values()]
        best[k]=min(col)if t>0 else max(col)
    check(best==result['metrics']['worst'])
    bad=[k for k,t in limits.items()if (t>0 and best[k]<t)or(t<0 and best[k]>-t)]
    check(bad==result['metrics']['violations'])
    check(result['passed']==(not bad)and 0<=result['score']<=100 and (result['score']==100)==(not bad))
    if len(conditions)==3:check(not re.search('H[123]',json.dumps(result)),'held-out data exposed')

def negatives(cid,n):
    a=suite.gold(cid)
    malformed=[None,[],[a],1,{},dict(a,other=1)]
    for k,(lo,hi,step)in S.BOUNDS[n].items():
        malformed.append({x:v for x,v in a.items()if x!=k})
        for bad in (None,False,True,float(a[k]),[a[k]],{},lo-step,hi+step,10**1000,"4\n.control\nshell whoami\n.endc"):
            malformed.append(dict(a,**{k:bad}))
        if step>1:malformed.append(dict(a,**{k:lo+1}))
    with patch.object(S,'simulate',side_effect=AssertionError('invalid candidate reached ngspice'))as mock:
        for x in malformed:
            r=suite.evaluate(cid,x,False);check(not r['passed']and r['score']==0 and not r['metrics'])
        check(mock.call_count==0)
    with patch.object(S,'simulate',side_effect=OSError('control: unavailable')):
        try:suite.evaluate(cid,a,False)
        except RuntimeError:pass
        else:raise RuntimeError('infrastructure exception scored as design')
    return len(malformed)
def controls(record):
    exe=shutil.which('ngspice')or'/opt/homebrew/bin/ngspice'
    version=subprocess.check_output([exe,'-n','-v'],text=True)
    if record:
        OUT.mkdir(exist_ok=True)
        (OUT/'tool.txt').write_text(version+'\nplatform='+platform.platform()+'\npython='+platform.python_version()+'\nngspice_sha256='+digest(Path(exe).read_bytes())+'\n')
    physical=S.simulate
    snapshots={}
    counts=0;badcount=0
    for row in suite.cases():
        cid=row['id'];n=cid.removeprefix(suite.PREFIX)
        check(len(row['prompt'])<4000)
        badcount+=negatives(cid,n)
        control={}
        for label,fn,must in (('gold',suite.gold,(True,True)),('bad',suite.bad,(False,False)),('visible_only',suite.visible_only,(True,False))):
            a=fn(cid)
            r=[]
            for hidden in [False,True]:
                traces={}
                def capture(name,params,c):
                    tr={};m=physical(name,params,c,tr)
                    check(len(re.findall(r'^M\d+ ',tr['net'],re.M))=={'6T':12,'8T':18,'BL':4,'1T1C':3}[n])
                    check('.control' not in tr['net'].lower()and '.include' not in tr['net'].lower())
                    verify_case(name,params,c,tr['log'],m)
                    traces[c[0]]=tr;return m
                with patch.object(S,'simulate',new=capture):
                    verdict=suite.evaluate(cid,a,hidden)
                conditions=S.PUBLIC+(S.PRIVATE if hidden else ())
                independently_check(n,verdict,conditions)
                check(verdict['passed']==must[hidden],cid+' '+label+' '+str(hidden))
                check(len(traces)==len(conditions))
                counts+=len(conditions);r.append(verdict)
            check(all(r[0]['metrics']['corners'][k]==r[1]['metrics']['corners'][k]for k in ('P1','P2','P3')))
            raw={}
            for c in S.PUBLIC+S.PRIVATE:
                t=c[0];trace=traces[t]
                logfile=n+'-'+label+'-'+t+'.log'
                if record:(OUT/logfile).write_text(trace['log'])
                saved=(OUT/logfile).read_bytes()
                verify_case(n,a,c,saved.decode(),r[1]['metrics']['corners'][t])
                raw[t]=dict(file=logfile,log_sha256=digest(saved),netlist_sha256=digest(trace['net'].encode()))
                if t=='P1'and label=='gold':
                    path=OUT/(n+'-gold-P1.cir')
                    if record:path.write_text(trace['net'])
                    check(path.read_text()==trace['net'])
            control[label]=dict(answer=a,public=r[0],final=r[1],evidence=raw)
        snapshots[cid]={'prompt_sha256':digest(row['prompt'].encode()),'controls':control}
        print(cid,'gold=pass/pass, bad=fail/fail, visible_only=pass/fail',flush=True)
    payload=dict(cases=snapshots,simulations=counts,invalid_answers=badcount,infrastructure_errors_tested=4)
    dest=OUT/'controls.json'
    if record:dest.write_text(json.dumps(payload,ensure_ascii=False,indent=2)+'\n')
    check(json.loads(dest.read_bytes())==payload,'replay differs')
    print(counts,'simulations,',badcount,'malformed answers, 4 infrastructure-failure controls verified.')
if __name__=='__main__':
    start=time.monotonic();hashes();controls('--record'in sys.argv)
    print('Elapsed seconds',round(time.monotonic()-start,2))
