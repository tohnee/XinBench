"""Offline scoring. Keeps failed and missing records in the original denominator."""
import argparse,csv,io,math,statistics
from datetime import datetime
from bench import *
from experiment import directory,check_ticket
from runner import safe_setup

OUT=ROOT/'results'
PENALTY=('timeout','over_budget','excess_calls')
def exact(plus,minus):
    n=plus+minus
    return min(1.,2*sum(math.comb(n,k)for k in range(min(plus,minus)+1))/(2**n)) if n else 1.
def paired(v):
    known=[(a,b) for a,b in v if None not in (a,b)]
    aa=sum(a and b for a,b in known);zz=sum(not a and not b for a,b in known)
    plus=sum(not a and b for a,b in known);minus=sum(a and not b for a,b in known)
    check(len(known)==aa+zz+plus+minus)
    return dict(n=len(v),known=len(known),both=aa,neither=zz,agent_only=plus,closed_only=minus,
      delta_pp=round(100*(plus-minus)/len(v),5)if v and len(known)==len(v) else None,
      exact_p=exact(plus,minus) if known else None)
def mean(data):return round(statistics.mean(data),5) if data else None
def collect(q,i,m):
    d=directory(i,m);t=d/'ticket.json';rc=d/'receipt.json'
    v=dict(id=i,mode=m,status='missing',passed=None,score=None,public=None,probes=[],usage={},elapsed=None)
    if not t.exists():check(not rc.exists());return v
    ticket=read(t);check_ticket(ticket,i,m,q);check(ticket['ordinary']is True)
    check(read(F)['timestamp']<=ticket['created']);v.update(status='unresolved',ticket_sha256=digest(t))
    if not rc.exists():return v
    r=read(rc);check((i,m,digest(t))==(r['id'],r['mode'],r['ticket_sha256']))
    check(ticket['created']<=r.get('turn_sent',r['end'])<=r['end'])
    status=r['status'];v.update(receipt_sha256=digest(rc),status=status,
         usage=r.get('usage',{}),elapsed=r['elapsed'],retry_notices=r.get('retry_notice',0),
         sent=r.get('turn_sent'),end=r['end'],client=ticket['client'],requested=r.get('tool_requests',0))
    if status not in ('complete',*PENALTY):return v
    safe_setup(r['setup']);check('turn_sent'in r and 'turn_sha256'in r)
    v.update(thread_sha256=r['thread_sha256'],turn_sha256=r['turn_sha256'],turn_seconds=r.get('turn_seconds'))
    calls=r['probes'];check(len(calls)==min(r['tool_requests'],LIMITS['public_probes']))
    check(m=='agent'or(r['tool_requests']==0 and 'dynamicToolCall' not in r['item_types']))
    for j,p in enumerate(calls,1):
        check(p['index']==j);u=probe(i,p['candidate'])
        check(pack(u)==pack(p['result']),i+' public feedback drift')
        check(sha(dict(probe=j,remaining=LIMITS['public_probes']-j,result=u))==p['returned_sha256'])
        v['probes'].append(dict(index=j,seconds=p['seconds'],public=u))
    if status in PENALTY:
        if status=='timeout':check(r['deadline_expired'] and r['elapsed']>=LIMITS['wall'])
        if status=='over_budget':check(any(r['usage'][k]>LIMITS[k] for k in ('outputTokens','totalTokens')))
        if status=='excess_calls':check(r['tool_requests']>LIMITS['public_probes']+3)
        v.update(passed=False,score=0,final=failure(status))
        return v
    check(r['events'].get('turn/started')==r['events'].get('turn/completed')==1)
    check(r['turn_seconds']<=LIMITS['wall'] and r['turn_status']=='completed'and r['final_messages']<=1)
    check(r['item_types'].count('dynamicToolCall')==r['tool_requests'])
    check(set(r['item_types'])<={'userMessage','reasoning','dynamicToolCall','agentMessage'})
    check(r['usage']['totalTokens']<=LIMITS['totalTokens'] and r['usage']['outputTokens']<=LIMITS['outputTokens'])
    check(sha(r['answer'].encode())==r['answer_sha256'])
    public=probe(i,r['answer']);final=evaluate(i,r['answer'],True)
    check(not final['passed']or public['passed'],i+' inconsistent gates')
    v.update(final=final,public=public,passed=final['passed'],score=final['score'],answer_sha256=r['answer_sha256'])
    if calls:
        v['first_final']=evaluate(i,calls[0]['candidate'],True)
        def norm(x):
            try:return pack(raw_answer(x))
            except (ValueError,TypeError,RecursionError,OverflowError):return None
        v['changed']=norm(r['answer'])!=norm(calls[0]['candidate']) if norm(r['answer']) is not None else r['answer']!=calls[0]['candidate']
        v['final_tested']=norm(r['answer'])is not None and any(norm(r['answer'])==norm(p['candidate']) for p in calls)
    return v
def describe(vv):
    n=len(vv);known=[x for x in vv if x['passed']!=None];s=sum(x['passed']for x in known)
    p=[x['public']['passed']for x in known if x['public']!=None]
    probes=[x for x in known if 'first_final'in x]
    uses=[x['usage']for x in vv if x['usage']]
    ts=[x['elapsed']for x in vv if x['elapsed']is not None]
    return dict(n=n,judged=len(known),passed=s,failed=len(known)-s,unknown=n-len(known),pass_at_1=s/n if n==len(known) and n else None,
        public_pass=sum(p),public_judged=len(p),public_only=sum(p)-s,mean_score_judged=mean([x['score']for x in known]),
        mean_seconds=mean(ts),median_seconds=statistics.median(ts) if ts else None,
        usage_records=len(uses),retry_notices=sum(x.get('retry_notices',0)for x in vv),
        tokens={k:sum(u[k]for u in uses)for k in ['totalTokens','inputTokens','cachedInputTokens','outputTokens','reasoningOutputTokens']},
        calls=sum(len(x['probes'])for x in vv),tool_tasks=sum(bool(x['probes'])for x in vv),changed=sum(x['changed']for x in probes),
        final_tested=sum(x['final_tested']for x in probes),first_vs_final=paired([(x['first_final']['passed'],x['passed'])for x in probes]),
        first_pass=sum(x['first_final']['passed']for x in probes),
        score_up=sum(x['score']>x['first_final']['score']for x in probes),score_down=sum(x['score']<x['first_final']['score']for x in probes))
def group(ids,vs):
    return {**{m:describe([vs[i][m]for i in ids])for m in MODES},
        'paired':paired([(vs[i]['closed']['passed'],vs[i]['agent']['passed'])for i in ids])}
def tab(rows):
    text=io.StringIO();w=csv.DictWriter(text,fieldnames=list(rows[0]),lineterminator='\n');w.writeheader();w.writerows(rows)
    return text.getvalue().encode('utf-8-sig')
def build():
    q=verify();vs={};rows=[];probes=[]
    for i,c in q.items():
        vs[i]={};row={'id':i,'title':c['title'],'track':case_track(i)}
        for m in MODES:
            v=vs[i][m]=collect(q,i,m)
            for k in ['status','passed','score','elapsed','answer_sha256','receipt_sha256']:
                row[m+'_'+k]=v.get(k)
            row[m+'_public']=v['public']['passed']if v['public'] else None
            for k in ['totalTokens','outputTokens','cachedInputTokens']:row[m+'_'+k]=v['usage'].get(k)
        a=vs[i]['agent'];b=vs[i]['closed']
        row.update(probes=len(a['probes']),first_passed=a.get('first_final',{}).get('passed'),first_score=a.get('first_final',{}).get('score'),
            changed=a.get('changed'),final_tested=a.get('final_tested'),delta_score=round(a['score']-b['score'],6)if None not in(a['score'],b['score'])else None)
        rows.append(row)
        for p in a['probes']:
            probes.append(dict(id=i,index=p['index'],seconds=p['seconds'],public_pass=p['public']['passed'],public_score=p['public']['score']))
        print(i,b['status'],b['passed'],a['status'],a['passed'],len(a['probes']),flush=True)
    for key in ('thread_sha256','turn_sha256'):
        ids=[x[key]for vs_i in vs.values()for x in vs_i.values()if key in x];check(len(ids)==len(set(ids)),'reused '+key)
    summary={'frozen':digest(F),'plan':PLAN,'all':group(q,vs),'by_track':{t:group([i for i in q if case_track(i)==t],vs)for t in TRACKS}}
    outputs={'summary.json':pack(summary)+b'\n','verdicts.json':pack(vs)+b'\n','paired.csv':tab(rows),'probes.csv':tab(probes) if probes else b''}
    return outputs,summary
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--check',action='store_true');a=p.parse_args()
    outputs,s=build()
    for n,b in outputs.items():
        f=OUT/n
        if a.check:check(f.read_bytes()==b,'replay drift '+n)
        else:OUT.mkdir(exist_ok=True);f.write_bytes(b)
    print('verified' if a.check else 'graded',s['all']['paired'])
