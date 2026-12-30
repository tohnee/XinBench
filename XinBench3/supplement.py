"""Post hoc engineering audit. The frozen verdicts and denominators are never overwritten."""
import csv,sys,io,statistics,math
from pathlib import Path
from bench import *
from analysis import tab,paired
from review import load
from evidence import emit
from stress.eco import suite as eco
from stress.pvt import suite as pvt
from stress.lot import suite as lot
import tempfile

EXT={'ECO':eco,'PVT':pvt,'LOT':lot}
def grade(i,x,hidden=True):
    t=case_track(i)
    if t not in EXT:return evaluate(i,x,hidden)
    try:a=raw_answer(x)
    except (TypeError,ValueError,RecursionError,OverflowError):return failure('需要一个有效 JSON 对象，禁止重复键、非有限数、附加文本或超过 16384 字节。')
    return EXT[t].evaluate(i,a,hidden)
def export(i,m,answer,v,d):
    g=v['metrics']
    if not g or g.get('invalid') or g.get('feasible')is False:return
    a=raw_answer(answer)
    if case_track(i)=='ECO':
        text,count=(eco.net_x if i==eco.X else eco.net_r)(a)
        check(sha(text.encode())==g['rtl_sha256'])
        emit(d/'dut.sv',text)
        with tempfile.TemporaryDirectory()as tmp:
            path=Path(tmp);(path/'dut.sv').write_text(text)
            metrics,_=eco.simulate(path,i,count,True);metrics.update(eco.synth(path,i))
            check(all(g[k]==val for k,val in metrics.items()))
            for key in ['stim.hex','tb.sv']:emit(d/key,(path/key).read_bytes())
    if case_track(i)=='PVT':
        sim=pvt.sim
        for c in sim.VISIBLE+sim.FINAL:
            trace={};z=sim.simulate(i.split('-')[-1],a,c,trace)
            check(z==g['bins'][c[0]])
            emit(d/(c[0]+'.cir'),trace['net'])
            lines=[x.strip() for x in trace['log'].splitlines() if re.match(r'^obs[0-9]+\s*=',x)]
            check(lines);emit(d/(c[0]+'.meas'),'\n'.join(lines)+'\n')
    emit(d/'candidate.json',pack(a)+b'\n');emit(d/'metrics.json',pack(g)+b'\n')
def supplemental(base):
    p=load(base);out=base/'results';rows=[];extra={};all_probes=[]
    for t in p['tasks']:
        i=t['id'];extra[i]={}
        for m in MODES:
            x=t[m];u=x['usage'];status=x['status'];r=read(base/'runs'/i/m/'receipt.json')
            held='answer'in r and status in ('complete','over_budget')
            s=extra[i][m]={}
            s['answer_present']=held
            active=u.get('totalTokens',0)-u.get('cachedInputTokens',0)
            if status=='complete':final=x['final'];public=x['public']
            elif held:
                final=grade(i,r['answer']);public=grade(i,r['answer'],False)
                s['unbudgeted_final']=final;s['unbudgeted_public']=public
            else:final=public={}
            eng=final.get('passed',False if x['passed']is False else None)
            uncached=(eng and active<=LIMITS['totalTokens']and u.get('outputTokens',0)<=LIMITS['outputTokens'])if held else eng
            actual=eng if held else None
            if held and (base!=ROOT or status!='complete'):export(i,m,r['answer'],final,out/'designs'/i/m)
            probes=[]
            for j,attempt in enumerate(r.get('probes',[]),1):
                v=x.get('first_final')if j==1 else None
                if v is None:v=grade(i,attempt['candidate'])
                probes.append(v)
                all_probes.append(dict(id=i,index=j,public_pass=attempt['result']['passed'],public_score=attempt['result']['score'],
                       offline_hidden_joint_pass=v['passed'],offline_hidden_joint_score=v['score'],candidate_sha256=sha(attempt['candidate'])))
            s.update(probe_audits=probes)
            failures=[]
            if status!='complete':failures.append(status)
            if held and not public['passed']:failures.append('public')
            elif held and not eng:failures.append('hidden')
            rows.append(dict(id=i,mode=m,status=status,official=x['passed'],engineering_answer_only=actual,ignore_total_token_cap=(eng and u.get("outputTokens",0)<=LIMITS["outputTokens"])if held else eng,
                             subtract_cached=uncached,public=public.get('passed'),issues='+'.join(failures),
                             total=u.get('totalTokens'),cached=u.get('cachedInputTokens'),uncached_plus_output=active if u else None,output=u.get('outputTokens'),
                             attempts=len(probes),first=probes[0]['passed']if probes else None,
                             any_joint_pass=any(v['passed']for v in probes)if probes else None,final_score=final.get('score')))
        print(base.name,i,rows[-2]['issues'],rows[-1]['issues'],flush=True)
    (out/'sensitivity.csv').write_bytes(tab(rows))
    (out/'probe_replay.csv').write_bytes(tab(all_probes)if all_probes else b'')
    (out/'supplement.json').write_bytes(pack(extra)+b'\n')
    summary={}
    for k in ['official','ignore_total_token_cap','subtract_cached']:
        values=[(x[k],y[k])for x,y in zip(rows[::2],rows[1::2])]
        summary[k]=dict(paired=paired(values),counts={m:sum(x[k]is True for x in rows if x['mode']==m)for m in MODES})
    (out/'sensitivity.json').write_bytes(pack(summary)+b'\n')
    print(summary)
if __name__=='__main__':
    if len(sys.argv)==2:supplemental(ROOT if sys.argv[1]=='main'else ROOT/'stress')
    else:
        for base in [ROOT,ROOT/'stress']:supplemental(base)
