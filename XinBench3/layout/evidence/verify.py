"""Replay, invalid input and optional exhaustive matrix audit."""
import sys,subprocess,json,math,hashlib,collections
from pathlib import Path
from unittest.mock import patch
OUT=Path(__file__).resolve().parent;ROOT=OUT.parent
sys.path.insert(0,str(ROOT))
import suite
def check(x,why='control failed'):
    if not x:raise RuntimeError(why)
def exhaustive(n):
    import design
    chosen,p,h=design.allstats(n)
    if n=='WD':
        def valid(x):
            minimum,maximum,deficit,variation,jump,proj=x.T
            return (projection_ok(proj,23500)&(minimum>=45500)&(maximum<=130000)&(deficit<=66500))
    else:
        def valid(x):
            minimum,maximum,deficit,variation,jump,proj=x.T
            return (projection_ok(proj,17500)&(minimum>=135000)&(maximum<=241000)&(variation<=732000)&(jump<=50000))
    def projection_ok(x,t):return x<=t
    a=valid(p);b=valid(h);both=a&b
    d=suite.readpub(n)
    count=math.comb(len(d['slots']),d['count']);check(len(chosen)==count)
    return dict(valid_choices=count,visible_pass=int(a.sum()),both_pass=int(both.sum()),
                uniform_success=float(both.mean()),selected_after_visible_rate=float(both.sum()/a.sum()))
def controls(n):
    cid=suite.PREFIX+n;slots=suite.gold(cid)['slots']
    p=slots[1:]
    failures=[{},None,slots,dict(slots=slots,t='other'),dict(slots=0)]
    for a in (p,slots+[99],slots[::-1],p[:1]+p,[0]+p,[1.0]+p,[False]+p,['1']+p,[[]]+p,[{}]+p,p+[10**80],[';exit']+p):
        failures.append(dict(slots=a))
    with patch.object(suite,'simulate',side_effect=RuntimeError('malformed input entered KLayout'))as checkcall:
        for f in failures:
            r=suite.evaluate(cid,f,False);check(not r['passed']and r['score']==0 and not r['metrics'])
        check(not checkcall.called)
    with patch.object(suite,'interpreter',return_value=str(OUT/'missing-interpreter')):
        try:suite.evaluate(cid,{'slots':slots},False)
        except RuntimeError:pass
        else:raise RuntimeError('infrastructure failure treated as design result')
    out={'invalid_rejected':len(failures)}
    for fn,expected in [(suite.gold,[True,True]),(suite.bad,[False,False]),(suite.visible_only,[True,False])]:
        answer=fn(cid);r=[suite.evaluate(cid,answer,h)for h in (False,True)]
        check([q['passed']for q in r]==expected)
        check('hidden'not in r[0]['metrics'] and '偏移' not in r[0]['feedback'])
        check(r[0]['metrics']['public']==r[1]['metrics']['public'])
        sha=hashlib.sha256((OUT/(n+'-'+fn.__name__+'.gds')).read_bytes()).hexdigest()
        check(all(i['metrics']['gds_sha256']==sha for i in r))
        out[fn.__name__]=dict(answer=answer,visible=r[0],final=r[1])
    return out
if __name__=='__main__':
    for row in (ROOT/'track.freeze').read_text().splitlines():
        h,p=row.split();check(hashlib.sha256((ROOT/p).read_bytes()).hexdigest()==h,'changed '+p)
    subprocess.run([suite.interpreter(),'-I','-B',str(OUT/'check_gds.py')],check=True)
    data={}
    for q in suite.cases():
        n=q['id'].removeprefix(suite.PREFIX)
        x=controls(n)
        x['prompt_sha256']=hashlib.sha256(q['prompt'].encode()).hexdigest()
        if '--exhaustive' in sys.argv:x['enumeration']=exhaustive(n)
        data[n]=x
        print(n,'12 control verdicts total across 2 cases, invalid answers per case',x['invalid_rejected'],x.get('enumeration',''),flush=True)
    dest=OUT/'checks.json'
    if '--record'in sys.argv:
        check('--exhaustive'in sys.argv);dest.write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n')
    saved=json.loads(dest.read_bytes())
    for n,x in data.items():
        for key,v in x.items():check(saved[n][key]==v,'divergence at '+n+' '+key)
