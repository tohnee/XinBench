"""Read-only scorer for images and paired low-voltage readback. Never sends a request."""
from .protocol import *
from recount import csvdata,count
import sys
SEALS={'sem':'97f70b428c1e670da61a5735cc53ba072d23d8656b17a8d74ff23d0923d337da',
       'bram':'d82d7dc961034ff9d8966ebea671e31b744d90cdd9f18cfab89913bc2ec35e22'}
from exact_guard import checked
def labs():
    q={}
    for s,v in SEALS.items():
        lock,rs=load(s);require(lock['digest']==v);q[s]=lock,rs
    r=[x for _,qs in q.values()for x in qs]
    require(len({x['id'] for x in r})==len({x['prompt'] for x in r})==len(r)==10)
    require(len({x['sha256']for i in r for x in i.get('assets',[])})==10)
    return q
def summarize(scores):
    return dict(n=len(scores),passed=sum(r['passed']is True for r in scores),failed=sum(r['passed']is False for r in scores),
        unknown=sum(r['passed']is None for r in scores),strict=sum(r['strict']is True for r in scores))
def export():
    return b''.join(pack(k)+b'\n'for _,qs in labs().values() for k in project(qs))
def external(lines):
    q={k['id']:k for _,qs in labs().values() for k in qs};seen={}
    for raw in lines:
        require(len(raw)<=1048576);v=parse(raw)
        require(type(v)==dict and set(v)=={'id','answer'} and isinstance(v['answer'],str))
        i=v['id'];require(type(i)is str and i in q and i not in seen);seen[i]=v['answer']
    r=[dict(id=i,**(checked(grade,k,seen[i]) if i in seen else dict(passed=None,strict=None,reason='missing')))for i,k in q.items()]
    return dict(summary=summarize(r),rows=r)
def results():
    scores=[];expect=set()
    for s,(l,qs)in labs().items():
        for k in qs:
            i=k['id'];p=LAB/'results'/s/i;expect.add(p)
            r=dict(id=i,stage=s,family=k['family'],kind=k['kind'],source=k['source'],material=k['material'],tier=k['tier'],reference=k['answer'],
                   prompt_sha256=sha(k['prompt'].encode()),seal=l['digest'],frozen=l['frozen_at'],images=[x['sha256']for x in k.get('assets',[])])
            if 'tolerances'in k:r.update(tolerances=k['tolerances'],field_names=k['fields'])
            if 'baseline'in k:r.update(baseline=k['baseline'],random_pass=k['random_pass'])
            if not (p/'receipt.json').exists():
                scores.append(dict(r,status='open'if(p/'ticket.json').exists()else 'unsubmitted',passed=None,strict=None));continue
            t=read(p/'ticket.json');d=read(p/'receipt.json')
            r.update(validate(t,d,k,l))
            r.update(status=d['status'],answer=d.get('answer'),seconds=d['seconds'],start=t['start'],end=d['end'],ticket_sha256=d['ticket'],usage=d.get('usage',{}),
                     tools=d.get('tool_events'),receipt_sha256=d['receipt_sha256'],answer_sha256=d.get('answer_sha256'),cli=t['cli'],model=t['model'],effort=t['effort'])
            scores.append(r)
    require(all(p.parent in expect for p in (LAB/'results').glob('*/*/*.json')))
    return scores
def report(check=False):
    rows=results();summary={s:summarize([r for r in rows if r['stage']==s])for s in SEALS}
    summary['all']=summarize(rows)
    hits=[z for r in rows for z in r.get('fields',[])]
    summary['pixels']=dict(fields=len(hits),hits=sum(hits))
    for name,value in [('summary',summary),('verdicts',rows)]:
        p=LAB/'results'/(name+'.json')
        if check:require(read(p)==value)
        else:write(p,value)
    for p,b in [(LAB/'results/scores.csv',csvdata(rows)),(LAB/'public.jsonl',export())]:
        if check:require(p.read_bytes()==b)
        else:p.write_bytes(b)
    print(summary)
if __name__=='__main__':
    if '--score'in sys.argv:
        with Path(sys.argv[-1]).open('rb')as f:print(json.dumps(external(f),ensure_ascii=False))
    else:report('--check'in sys.argv)
