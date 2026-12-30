"""No model, no execution of untrusted code. Re-score arrays and verify original grade receipts."""
from engine.common import *
from engine.grade import controls,evaluate
from engine import dispatch
from unittest.mock import patch
def cmd():
    with patch.object(dispatch,'cli',return_value='codex'):
        return dispatch.cmd()
from prepare import batch
from datetime import datetime
import csv,sys,collections,io
STAGES={'00-commercial':5,'00-layout':3,'00-qa':2,'00-rtl':1,'00-sil':8,'01-core':10,'02-fab':6,'03-device':6,'04-device':8,'04-loop':3,'05-fab':10,'05-ion':2,'05-phm':2,'06-extra':6}
def split_track(stage):
    return 'original' if stage.startswith('00-') else 'challenge' if stage.startswith('06-') else 'engineering'
def ts(t):
    d=datetime.fromisoformat(t);require(d.tzinfo is not None);return d
def stamped(d,f):
    require(sha({k:v for k,v in d.items() if k!=f})==d[f],'receipt hash mismatch')
def ticket_read(case,lock,t):
    require(case['id']==t['id'] and sha(case['prompt'].encode())==t['prompt_sha256'] and lock['digest']==t['binding'])
    require(t['ordinary_usage'] is True and t['model']==MODEL and t['effort']=='max' and t['tools']==0)
    require(t['args_sha256']==sha(cmd()[1:]),'command changed')
    require(ts(t['start'])>=ts(lock['frozen_at']),'postdated seal')
def receipt_read(t,r):
    stamped(r,'receipt_sha256')
    require(t['id']==r['id'] and r['ticket']==sha(t) and ts(r['end'])>=ts(t['start']))
    require(r['seconds']>=0)
    st=r['status']
    if st in ['complete','over_budget']:
        require(r['exit']==0 and r['tool_events']==0 and r['events'].count('turn.completed')==r['events'].count('turn.started')==1 and r['events'][-1]=='turn.completed' and 'turn.failed' not in r['events'])
        require(not (set(r['echo_model'])-{MODEL}) and not (set(r['echo_effort'])-{'max'}))
        require(set(r['items'])<={'agent_message','reasoning'} and r['items'].count('agent_message')<=1)
        require(sha(r['answer'].encode())==r['answer_sha256'])
        u=r['usage'];a,b=u['input_tokens'],u['output_tokens']
        require(all(type(n)==int and n>=0 for n in (a,b)))
        require((a+b<=POLICY['max_total_tokens'] and b<=POLICY['max_output_tokens'])==(st=='complete'))
    elif st=='deadline':require('turn.started' in r['events'] and r['seconds']>=POLICY['wall_seconds']-1)
    else:require(st in ('client_timeout','unresolved','unparsed','protocol_error'))
def original(k,r,root):
    i=k['id'];family=k['family'];h=r['answer_sha256']
    if family=='commercial':return None,'no_xcelium',None
    if family=='layout':
        m=root/'physical/validation.json'
        if not m.exists():return None,'pending_layout',None
        x=read(m);require(x['answer_sha256']==h and x['id']==i)
        if x['converted']:require(sha((m.parent/'layout.gds').read_bytes())==x['gds_sha256'])
        # Single-turn geometry transport is not a native interactive submission.
        postfile=ROOT/'layout/post'/i.split('.')[-1]/'summary.json'
        if postfile.exists():
            a=read(postfile)
            require(a['id']==i and a['answer_sha256']==h and a['gds_sha256']==x['gds_sha256'] and a['validation_sha256']==sha(m.read_bytes()),'physical evidence drift')
            require(a['source_exact_match'] and a['source_nominal']['measurements']==a['frozen_baseline'])
            require(set(a['jobs'])=={'artifact','drc','lvs','geometry','parasitics','nominal'})
            require(all(z['status']=='passed' for z in a['jobs'].values()) and a['score']['components']['G']==1)
            require(0<=a['score']['value']<=100 and a['score']['maximum']==100)
            return None,'local_layout_verified',dict(jobs={j:v['status'] for j,v in a['jobs'].items()},score=a['score']['value'],components=a['score']['components'],area_um2=x['outline']['details']['area_um2'],model='native offline',local_passed=True)
        return None,'geometry_'+x['status'],{n:x[n]['status'] for n in ('artifact','outline','drc','lvs','geometry','extraction','electrical')}|{'converted':x['converted'],'transport':x.get('transport'),'reason':x.get('reason')}
    c=ROOT/'original/controls'/(i+'.json')
    diag=ROOT/'original/diagnostics'/(i+'.json')
    if not c.exists() or not read(c)['ok']:
        where=None
        if diag.exists():
            w=read(diag);require(w['answer_sha256']==h);where=w['diagnosis']
        return None,'control_unavailable',where
    q=root/'native.json'
    if not q.exists():return None,'pending_grader',None
    d=read(q);stamped(d,'digest')
    require(d['answer']==h and d['ctrl']==sha(c.read_bytes()) and read(c)['prompt_sha256']==sha(k['prompt'].encode()))
    known=[ROOT/'original/grade.py',*list((ROOT/'original/adapters').glob('*.txt'))]
    require(d['grader'] in {sha(f.read_bytes()) for f in known},'unknown adapter')
    g=d['result'];require(g['id']==i)
    if g['status']=='invalid_output':return False,'format',None
    if g['status'] not in ('metric','verdict'):return None,g['status'],None
    require(type(g['passed'])==bool and g['answer_sha256']==h and g['prompt_sha256']==sha(k['prompt'].encode()))
    if family=='qa':
        require((g['bleu2']>0.40 and g['rouge2']>0.40)==g['passed']==g['dual_pass'])
        return g['passed'],'lexical',dict(bleu2=g['bleu2'],rouge2=g['rouge2'])
    return g['passed'],'native',g.get('stage')
def case_verdict(stage,lock,k):
    p=ROOT/'results'/stage/k['id']
    d={key:k[key] for key in ('id','source','family','tier','kind')}
    d.update(track=split_track(stage),stage=stage,submitted=False,receipt=False,generation='not_sent',passed=None,reason='not_sent',details=None,start=None,end=None,seconds=None,input_tokens=None,output_tokens=None,reasoning_tokens=None,answer_sha256=None,receipt_sha256=None)
    if not (p/'ticket.json').exists():
        require(not (p/'receipt.json').exists());return d
    t=read(p/'ticket.json');ticket_read(k,lock,t)
    d.update(submitted=True,start=t['start'],generation='opened',reason='no_receipt')
    if not (p/'receipt.json').exists():return d
    r=read(p/'receipt.json');receipt_read(t,r)
    st=r['status'];u=r.get('usage',{})
    d.update(receipt=True,generation=st,reason=st,seconds=r['seconds'],end=r['end'],input_tokens=u.get('input_tokens'),output_tokens=u.get('output_tokens'),reasoning_tokens=u.get('reasoning_output_tokens'),answer_sha256=r.get('answer_sha256'),receipt_sha256=r['receipt_sha256'])
    if st in ('deadline','over_budget'):d.update(passed=False)
    if st!='complete':return d
    if k.get('format')=='upstream':ok,why,detail=original(k,r,p)
    else:ok,why=evaluate(k,r['answer']);detail=None
    d.update(passed=ok,reason=why,details=detail)
    return d
def summary(rows):
    n=len(rows);pos=sum(r['passed'] is True for r in rows);fail=sum(r['passed'] is False for r in rows);m=pos+fail
    return dict(n=n,submitted=sum(r['submitted'] for r in rows),receipts=sum(r['receipt'] for r in rows),complete=sum(r['generation']=='complete' for r in rows),passed=pos,failed=fail,unknown=n-m,judged=m,observed=pos/m if m else None,pass_at_1=pos/n if n and m==n else None,bounds=[pos/n,1-fail/n] if n else None)
def all_cases():
    data=ROOT/'data';require(set(p.parent.name for p in data.glob('*/lock.json'))==set(STAGES))
    ids=set();prompts=set();answer_hashes=set()
    for s,size in STAGES.items():
        lock,k=loadstage(s)
        require(len(k)==size and batch(s)==k,'mismatch source for '+s)
        for row in k:
            require(row['id'] not in ids and row['prompt'] not in prompts)
            prompts.add(row['prompt']);ids.add(row['id'])
            yield s,lock,row
def compute():
    rows=[];negative=positive=0
    for s,l,k in all_cases():
        if 'answer' in k:negative+=controls(k);positive+=1
        rows.append(case_verdict(s,l,k))
    pairs={(r['stage'],r['id'])for r in rows}
    for f in ['ticket.json','receipt.json']:
        require(all((a.parent.parent.name,a.parent.name) in pairs for a in (ROOT/'results').rglob(f)),'unregistered attempt')
    groups={}
    for track in ('original','engineering','challenge'):
        a=[r for r in rows if r['track']==track]
        groups[track]={'total':summary(a)}
        for col in ('tier','kind','stage','source'):
            groups[track][col]={v:summary([r for r in a if r[col]==v])for v in sorted({r[col] for r in a})}
    info=dict(benchmark='XinBench 1.0',protocol=POLICY,at=max((r['end'] for r in rows if r['end']),default=None),validation=dict(positive=positive,negative=negative),groups=groups)
    layouts=[r for r in rows if r['reason']=='local_layout_verified']
    info['separate_native_layout']=dict(subset_of='original',n=3,validated=len(layouts),mean_quality=sum(r['details']['score'] for r in layouts)/3 if len(layouts)==3 else None,per_case={r['id']:r['details'] for r in layouts})
    info['accounting']={k:sum(r[k] or 0 for r in rows) for k in ('input_tokens','output_tokens','reasoning_tokens')}
    info['accounting']['usage_records']=sum(r['input_tokens'] is not None for r in rows)
    return info,rows
def persist(info,rows,check=False):
    out=ROOT/'results';buf=io.StringIO(newline='')
    w=csv.DictWriter(buf,fieldnames=list(rows[0]));w.writeheader()
    for r in rows:w.writerow({k:json.dumps(v,ensure_ascii=False,sort_keys=True) if type(v) in (list,dict) else v for k,v in r.items()})
    b=buf.getvalue().encode('utf-8-sig')
    if check:require((out/'scores.csv').read_bytes()==b)
    else:(out/'scores.csv').write_bytes(b)
    for name,d in [('summary',info),('verdicts',rows)]:
        if check:require(read(out/(name+'.json'))==d,'recount mismatch')
        else:write(out/(name+'.json'),d)
if __name__=='__main__':
    info,rows=compute();persist(info,rows,'--check' in sys.argv)
    for k,d in info['groups'].items():print(k,d['total'])
    print(info['validation'],info['accounting'])
