"""Distinguish per-run evidence from one (possibly recovered) judgement per archived response."""
from engine.common import ROOT,read,require,sha
from collections import defaultdict

def timeline():
    pre=ROOT/'silicon/before-recovery-summary.json'
    require(sha(pre.read_bytes())=='b92b5bb27c6932a38f748158b10bbe0ed66c75f438f5f4b0981e1db9cd2fb635')
    old=read(pre)
    path=ROOT/'silicon'
    new=read(path/'summary.json')
    first={q['id']:q for q in old['rows']}
    require(set(first)=={q['id']for q in new['rows']})
    known={z['path']:z['sha256'] for x in old['rows'] for a in x['attempts'] for z in a['roles'].values()}
    uses=defaultdict(list)
    changed=[];attempted=set()
    for x in new['rows']:
        i=x['id'];prior=first[i]
        require(prior['answer_sha256']==x['answer_sha256'] and prior['receipt_sha256']==x['receipt_sha256'])
        if prior['protocol']!=x['protocol']:
            require(prior['protocol']=='extended'and x['protocol']=='original')
            changed.append(i)
        for a in x['attempts']:
            for role,z in a['roles'].items():
                f=z['path']
                require(sha((path/f).read_bytes())==z['sha256'])
                uses[f].append(a['protocol']+'/'+a['backend'])
                if f not in known:
                    require(a['protocol']=='original' and z['profile']=='original')
                    attempted.add(i)
    require(set(known)<=set(uses))
    require(set(changed)<=attempted and attempted<=set(('case_25017','case_23010','case_23013','case_23014')))
    seen=set();rows=[]
    for f in uses:
        p=path/f;v=read(p)
        digest=sha(p.read_bytes())
        if f in known:require(digest==known[f])
        else:
            pair=(v['id'],v['role'])
            require(pair not in seen and v['profile']=='original','duplicate recovery work')
            seen.add(pair)
        fields=('id','role','profile','started','finished','seconds','status','stage','grader_passed','answer_sha256')
        rows.append(dict(phase='first'if f in known else 'recovery',**{k:v.get(k) for k in fields},path=f,record_sha256=digest,used_by=uses[f]))
    return dict(initial_as_of=old['as_of'],initial_counts=old['counts'],initial_original_19=4,attempted=sorted(attempted),
                acquired_original=sorted(changed),final_original_19=4+len(changed),model_requests=0),sorted(rows,key=lambda r:(r['started'],r['id']))
