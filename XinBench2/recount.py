"""Offline verification of old inputs, per-turn receipts, scoring and partitioned metrics."""
import csv,io,sys,zipfile,collections
from datetime import datetime
from unittest.mock import patch
from registry import *
from engine import dispatch
from engine.grade import assess,controls
from archive.audit import verify
def ts(d):
    v=datetime.fromisoformat(d);require(v.tzinfo is not None);return v
def receipt(case,lock,t,d):
    require(t['id']==case['id']==d['id'] and sha(t)==d['ticket'])
    require(sha({k:v for k,v in d.items() if k!='receipt_sha256'})==d['receipt_sha256'])
    require(sha(case['prompt'].encode())==t['prompt_sha256'] and lock['digest']==t['binding'])
    require(t['model']==MODEL and t['effort']=='max' and t['tools']==0 and t['ordinary_usage'] is True)
    with patch.object(dispatch,'cli',return_value='codex'):
        require(sha(dispatch.cmd()[1:])==t['args_sha256'])
    require(ts(lock['frozen_at'])<=ts(t['start'])<=ts(d['end']) and d['seconds']>=0)
    if 'answer' in d:require(d['answer_sha256']==sha(d['answer'].encode()))
    st=d['status']
    if st in ('complete','over_budget'):
        require(d['exit']==d['tool_events']==0 and not(set(d['echo_model'])-{MODEL}) and not(set(d['echo_effort'])-{'max'}))
        require(d['events'].count('turn.started')==d['events'].count('turn.completed')==1 and d['events'][-1]=='turn.completed' and 'turn.failed' not in d['events'])
        require(set(d['items'])<={'agent_message','reasoning'} and d['items'].count('agent_message')<=1)
        a,b=d['usage']['input_tokens'],d['usage']['output_tokens'];require(all(type(i)==int and i>=0 for i in (a,b)))
        require((a+b<=POLICY['max_total_tokens'] and b<=POLICY['max_output_tokens'])==(st=='complete'))
        if st=='complete':return assess(case,d['answer'])
    elif st=='deadline':require('turn.started'in d['events'] and d['seconds']>=POLICY['wall_seconds']-1)
    else:require(st in ['client_timeout','protocol_error','unresolved','unparsed'])
    bad=st in ('over_budget','deadline')
    return dict(passed=False if bad else None,reason=st,quality=0 if bad else None)
def load_new():
    rows=[];n=0;expected=set();base=ROOT/'results'
    for stage,(lock,items)in registry().items():
        for case in items:
            i=case['id'];n+=controls(case)
            p=base/stage/i;expected.add(p)
            r=dict(id=i,stage=stage,source=case['source'],family=case['family'],material=case['material'],kind=case['kind'],tier=case['tier'],
                   prompt_sha256=sha(case['prompt'].encode()),seal=lock['digest'],frozen=lock['frozen_at'],reference=case['answer'])
            if case['kind']!='exact':
                vals=case['utilities'];v=sorted(vals.values());c=v[math.ceil(len(v)*.9)-1]
                x=dict(cutoff=c,at_cutoff=v.count(c),optima=v.count(max(v)),random_optimal=v.count(max(v))/len(v),
                       random_pass=sum(j>=c for j in v)/len(v),n=len(v))
                require(x['random_pass']==case['random_pass'] and x['optima']==case['optima'])
                r.update(x)
            t=p/'ticket.json';d=p/'receipt.json'
            if not d.exists():
                rows.append(dict(r,status='open' if t.exists() else 'unsubmitted',passed=None,exact_or_optimal=None));continue
            t=read(t);d=read(d);stats=receipt(case,lock,t,d)
            rows.append(dict(r,**dict(stats,status=d['status'],answer=d.get('answer'),start=t['start'],end=d['end'],seconds=d['seconds'],
                 exact_or_optimal=stats.get('optimal',stats['passed']),cli=t['cli'],model=t['model'],effort=t['effort'],ticket_sha256=d['ticket'],
                 usage=d.get('usage',{}),receipt_sha256=d['receipt_sha256'],answer_sha256=d.get('answer_sha256'),tools=d.get('tool_events'))))
    for pat in ('**/ticket.json','**/receipt.json'):
        require({p.parent for p in base.glob(pat)}<=expected,'unexpected ticket or receipt')
    return rows,n
def old_scores():
    old=verify();require(old==read(ROOT/'archive/exclusions.json'))
    with zipfile.ZipFile(ROOT/'archive/XinBench-1.0.zip')as z:
        rows=list(csv.DictReader(io.StringIO(z.read('XinBench/results/scores.csv').decode('utf-8-sig'))))
    require(len(rows)==72 and {r['id']for r in rows}==set(old))
    U={};pin=ROOT/'silicon';sil=read(pin/'summary.json');com=read(ROOT/'commercial/summary.json')
    require(len(sil['rows'])==8 and len(com['rows'])==5 and sil['generation_requests']==0 and com['official_graded']==0)
    for x in sil['rows']+com['rows']:
        i=x['id'];v=old[i];require(i not in U and v['status']=='complete' and v['answer']==x['answer_sha256'])
        a=dict(id=i,answer_sha256=v['answer'],receipt_sha256=v['receipt'],new_requests=0,official=None)
        if v['stage']=='00-commercial':
            require(x['official_score']is None and x['official_status']=='blocked_no_xcelium' and x['evidence'])
            for f in x['evidence']:require((ROOT/'commercial'/f).is_file())
            a.update(protocol='independent',outcome=x['diagnostic'],details=x['limits'],evidence=x['evidence'])
        else:
            require(v['stage']=='00-sil' and x['receipt_sha256']==v['receipt'] and x['prompt_sha256']==v['prompt'])
            for f in x['evidence']:require((pin/f).is_file())
            m=read(pin/'inputs'/(i+'.json'));require(m['answer_sha256']==v['answer'] and m['seeds']==[101,202])
            matches=[]
            for attempt in x['attempts']:
                group={}
                for k,role in attempt['roles'].items():
                    p=pin/role['path'];require(sha(p.read_bytes())==role['sha256']);record=read(p)
                    require(record['id']==i and record['answer_sha256']==v['answer'] and record['receipt_sha256']==v['receipt'] and record['role']==k)
                    if k=='submission':require(record['input_sha256']==m['edits_sha256'])
                    for key in ('status','stage','grader_passed'):require(record.get(key)==role.get(key))
                    if record.get('profile')=='original' and 'grader_sha256'in record:require(record['grader_sha256']==record['original_grader_sha256'])
                    group[k]=record
                if attempt['passed']is not None:
                    require(set(group)=={'oracle','starter','submission'} and all(q['status']=='verdict'for q in group.values()))
                    require(group['oracle']['grader_passed'] is True and group['starter']['grader_passed'] is False)
                    require(group['starter']['stage'] in ('functional','behavior'))
                    for role in ('oracle','submission'):
                        q=group[role]
                        if q['grader_passed']:require(len(q['reward']['seed_results'])==2 and all(d['verdict']=='PASS'for d in q['reward']['seed_results']))
                    require(group['submission']['grader_passed']==x['passed']==attempt['passed'] and group['submission']['profile']==attempt['protocol'])
                    matches.append(attempt['protocol'])
            protocol=x['protocol'];require(protocol in ['contract','original','extended','pending'])
            if protocol in ['original','extended']:require(matches and protocol==matches[0])
            if protocol=='contract':require(i=='case_25018' and not matches and x['passed'] is False)
            if protocol=='pending':require(not matches and x['passed']is None)
            a.update(protocol=protocol,outcome=x['status'],stage=x.get('stage'),adjudication=x['passed'],
                     details=x.get('reason',x.get('failure_source')),evidence=x['evidence'])
            if protocol=='original':a['official']=x['passed']
        U[i]=a
    require(set(U)=={k for k,z in old.items()if z['stage']in('00-sil','00-commercial')})
    for r in rows:
        i=r['id'];v=old[i];require(r['receipt_sha256']==v['receipt'])
        if i in U:
            v=U[i];r['reason']=v['protocol']+' / '+v['outcome']
            r['passed']=''if v['official']is None else str(v['official'])
    return rows,list(U.values())
def count(rows):
    n=len(rows);a=sum(r['passed']is True for r in rows);b=sum(r['passed']is False for r in rows)
    return dict(n=n,passed=a,failed=b,unknown=n-a-b,pass_at_1=a/n if a+b==n else None,
         exact_or_optimal=sum(r['exact_or_optimal']is True for r in rows),
         optimal_or_exact_at_1=sum(r['exact_or_optimal']is True for r in rows)/n if a+b==n else None)
def totals(rows,legacy,replay,n):
    singles=[r for r in rows if r.get('receipt_sha256')]
    original=[r for r in legacy if r['track']=='original']
    assert len(original)==19
    freq=collections.Counter(r['passed']for r in original)
    return dict(version='2.0',protocol=POLICY,old_tickets=72,old_model_requests=0,
        submitted=sum(r['status']!='unsubmitted'for r in rows),receipts=len(singles),complete=sum(r['status']=='complete'for r in rows),
        start=min((r['start']for r in singles),default=None),end=max((r['end']for r in singles),default=None),
        original_19=dict(official_pass=freq['True'],official_fail=freq['False'],ungraded=freq[''],pass_at_1=None),
        old_13=dict(collections.Counter(r['protocol']for r in replay)),new=count(rows),
        family={x:count([r for r in rows if r['family']==x])for x in sorted({r['family']for r in rows})},
        kind={x:count([r for r in rows if r['kind']==x])for x in sorted({r['kind']for r in rows})},
        positive=len(rows),negative=n,
        portfolio_actions=sum(r.get('n',0)for r in rows),usage={k:sum(r['usage'].get(k,0)for r in singles)for k in ['input_tokens','output_tokens','reasoning_output_tokens','cached_input_tokens']})
def csvdata(rows):
    out=io.StringIO();w=csv.DictWriter(out,list(dict.fromkeys(k for r in rows for k in r)))
    w.writeheader()
    for r in rows:
        w.writerow({k:json.dumps(v,ensure_ascii=False) if type(v)in (list,dict)else v for k,v in r.items()})
    return out.getvalue().encode('utf-8-sig')
def main(check=False):
    rows,n=load_new();legacy,replay=old_scores()
    summary=totals(rows,legacy,replay,n)
    allrows=[dict(version=1,id=r['id'],track=r['track'],source=r['source'],type=r['kind'],status=r['generation'],passed=r['passed'],reason=r['reason'],answer_sha256=r['answer_sha256'],receipt_sha256=r['receipt_sha256'])for r in legacy]
    allrows.extend(dict(version=2,id=r['id'],track=r['family'],source=r['source'],type=r['kind'],status=r['status'],passed=r['passed'],reason=r.get('reason'),answer_sha256=r.get('answer_sha256'),receipt_sha256=r.get('receipt_sha256')) for r in rows)
    require(len(allrows)==len({r['id']for r in allrows})==98)
    for k,v in dict(summary=summary,verdicts=rows,replay=replay).items():
        p=ROOT/'results'/(k+'.json')
        if check:require(read(p)==v,k+' result drift')
        else:write(p,v)
    for k,v in dict(scores=rows,replay=replay,all98=allrows).items():
        p=ROOT/'results'/(k+'.csv');raw=csvdata(v)
        if check:require(p.read_bytes()==raw,k+' CSV drift')
        else:p.write_bytes(raw)
    print({k:summary[k]for k in ['receipts','new','old_13','original_19','portfolio_actions']})
if __name__=='__main__':main('--check' in sys.argv)
