"""Isolated material-specific extension. Does not alter the 26 core cases."""
from engine.common import *
from engine.grade import assess,controls
from engine import dispatch
from registry import registry
from unittest.mock import patch
from datetime import datetime
LAB=ROOT/'lab'
def grade(k,s):
    if k['kind']!='image':
        a=assess(k,s);a['strict']=a.get('optimal',a['passed']);return a
    try:
        v=parse(s);t=k['answer'];tol=k['tolerances']
        if type(v)!=list or len(v)!=len(t) or any(type(x)!=int for x in v):bad()
        hit=[abs(x-y)<=d for x,y,d in zip(v,t,tol,strict=True)]
        return dict(passed=all(hit),strict=all(hit),quality=round(100*sum(hit)/len(hit),4),reason='in_tolerance'if all(hit)else 'out_of_tolerance',absolute_error=[abs(x-y)for x,y in zip(v,t)],fields=hit)
    except (RecursionError,TypeError,ValueError):
        return dict(passed=False,strict=False,reason='format',quality=0,fields=[False]*len(k['answer']))
def assets(k):
    paths=k.get('assets',[])
    for x in paths:
        p=(ROOT/x['file']).resolve();require(p.is_relative_to(ROOT/'semraw') and p.suffix=='.png' and sha(p.read_bytes())==x['sha256'])
    return paths
def request(k):
    a=dispatch.cmd()
    for j,_ in enumerate(k.get('assets',[])):a[-1:-1]=['--image',f'measurement{j+1}.png']
    return a
def check(rows):
    old=read(ROOT/'archive/exclusions.json')
    old_msgs={v['prompt']for v in old.values()}
    seen=set(old)
    for _,qs in registry().values():
        for q in qs:old_msgs.add(sha(q['prompt'].encode()));seen.add(q['id'])
    for k in rows:
        i=k['id'];h=sha(k['prompt'].encode());require(i not in seen and h not in old_msgs and re.fullmatch('XB2-(BRAM|PIXEL)-[A-Za-z0-9_-]+',i))
        seen.add(i);old_msgs.add(h)
        if k['kind']=='image':
            require(i.startswith('XB2-PIXEL-') and assets(k) and k['answer'] and len(k['answer'])==len(k['tolerances']))
            require(all(type(x)==int and x>=0 for x in k['tolerances']))
            require(grade(k,pack(k['answer']))['passed'])
            for j,d in enumerate(k['tolerances']):
                y=k['answer'].copy();y[j]+=d+1;require(not grade(k,pack(y))['passed'])
        else:require(k['kind'] in ('blind','exact') and i.startswith('XB2-BRAM-'));controls(k)
def binding(stage,rows):
    ref={f.name:sha(f.read_bytes())for f in [LAB/'protocol.py',LAB/'run.py']}
    return dict(stage=stage,model=POLICY,code=code_hash(),extension=ref,key=sha(rows),public=sha(project(rows)),ids=[r['id'] for r in rows])
def project(rows):
    return [dict(id=r['id'],prompt=r['prompt'],images=[dict(file='inputs/'+x['sha256']+'.png',sha256=x['sha256'])for x in r.get('assets',[])])for r in rows]
def freeze_lab(stage,rows):
    require(stage in ('sem','bram') and len(rows)=={'sem':6,'bram':4}[stage])
    check(rows);dir=LAB/'data'/stage;l=binding(stage,rows)
    if (dir/'lock.json').exists():require(l==read(dir/'lock.json')['binding']);return
    for k in rows:
        for im in assets(k):
            b=(ROOT/im['file']).read_bytes();dest=LAB/'inputs'/(im['sha256']+'.png')
            dest.parent.mkdir(exist_ok=True);dest.write_bytes(b)
    write(dir/'key.json',rows);write(dir/'questions.json',project(rows))
    write(dir/'lock.json',dict(frozen_at=now(),digest=sha(l),binding=l))
    print(stage,len(rows),sha(l),flush=True)
def load(stage):
    require(stage in ('sem','bram'))
    p=LAB/'data'/stage;t=read(p/'lock.json');r=read(p/'key.json');check(r)
    require(t['binding']==binding(stage,r) and t['digest']==sha(t['binding']) and read(p/'questions.json')==project(r))
    for k in project(r):
        for a in k['images']:require(sha((LAB/a['file']).read_bytes())==a['sha256'])
    return t,r
def validate(t,d,k,l):
    require(t['id']==k['id']==d['id'] and sha(t)==d['ticket'] and t['binding']==l['digest'])
    require(t['model']==MODEL and t['effort']=='max' and t['ordinary_usage'] is True and t['tools']==0)
    require(t['prompt_sha256']==sha(k['prompt'].encode()) and t['images']==[x['sha256']for x in assets(k)])
    with patch.object(dispatch,'cli',return_value='codex'):require(t['args_sha256']==sha(request(k)[1:]))
    require(sha({j:v for j,v in d.items()if j!='receipt_sha256'})==d['receipt_sha256'])
    require(datetime.fromisoformat(l['frozen_at'])<=datetime.fromisoformat(t['start'])<=datetime.fromisoformat(d['end']))
    if d['status']=='complete':
        require(d['exit']==0 and d['tool_events']==0 and d['events'].count('turn.started')==d['events'].count('turn.completed')==1 and d['events'][-1]=='turn.completed' and 'turn.failed' not in d['events'])
        require(set(d['items'])<={'reasoning','agent_message'} and d['items'].count('agent_message')<=1 and sha(d['answer'].encode())==d['answer_sha256'])
        require(not set(d['echo_model'])-{MODEL} and not set(d['echo_effort'])-{'max'})
        u=d['usage'];require(0<=u['output_tokens']<=POLICY['max_output_tokens'] and 0<=u['input_tokens']<=POLICY['max_total_tokens']-u['output_tokens'])
        return grade(k,d['answer'])
    bad=d['status']in ('over_budget','deadline')
    return dict(passed=False if bad else None,strict=False if bad else None,quality=0 if bad else None,reason=d['status'])
