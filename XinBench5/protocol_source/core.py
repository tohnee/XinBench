"""Closed/agent evaluation. Imports frozen v4 providers without touching older ledgers."""
import csv, json, sys, os, subprocess, importlib, math, hashlib, functools
from pathlib import Path
from collections import Counter

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
V4 = ROOT/'XinBench4'
OUT = ROOT/'output/XinBench-5.0'
PRIV = ROOT/'private-xinbench/v5'
RUN = PRIV/'runs'
sys.path.insert(1, str(V4))
import protocol as p
from protocol import read,put,pack,sha,now
from original import adapter
from native import MODES, BASE, STYLE, TOOL
MODELS = {v:p.MODELS[v] for v in ('astra','glm54')}
TARGETS = {'anchor':25, 'original':12,'engineering':5,'manufacturing':6,'circuits':10,'legacy':16,'silicon':26}
RULES = dict(version='5.0', models=MODELS, seconds=1800, total_tokens=196608,
             output_tokens=65536, effort='max',public_probes=6, attempts=1,
             score='one unit per prompt, mean if multiple original judges all decided; null if pending',
             roster=TARGETS, closed=STYLE['closed'],agent=STYLE['agent'], base=BASE, tool=TOOL)
def csvread(path):
    with path.open(encoding='utf-8-sig') as f:return list(csv.DictReader(f))
def check(condition, msg):
    if not condition: raise RuntimeError(msg)
def digest(path):return sha(path.read_bytes())
def freeze_path(s):return HERE/'freeze'/(s+'.json')
def key(t):return sha(t['prompt'])
def sources(s):
    files=[V4/f for f in ['native.py','run.py','protocol.py','runtime.py']]
    if s in ('anchor','original'):
        files.extend(V4/'original'/n for n in ['worker.py','adapter.py','snapshot.json','manifest.json'])
    elif s=='legacy':
        files.extend(ROOT/'XinBench3'/n for n in ['bench.py','runner.py','freeze.json','questions.jsonl'])
    else:
        files.extend(sorted((HERE/s).rglob('*.py')))
    return {str(f.relative_to(ROOT)):digest(f) for f in files}
def archive(name):
    a=p.PRIV/'exam'/(name+'.jsonl')
    check(digest(a)==read(V4/'exam_manifest.json')['sets'][name]['sha256'],'archived question drift')
    return {x['id']:x for x in map(json.loads,a.open())}
@functools.lru_cache(None)
def tasks(s):
    if s=='original':
        a=archive('archive932')
        selected=[z for z in csvread(ROOT/'output/XinBench-4.0.1-Research/archive/candidates.csv') if z['priority']=='A']
        rows=[dict(a[z['id']],title=z['theme']) for z in selected]
        for r in rows:
            m=adapter.index()[r['id']]
            check(key(r)==m['prompt'] and not m['prior'] and not m['core'],'original overlap')
    elif s=='anchor':
        x=archive('main25')
        e=read(ROOT/'XinBench-public/output/XinBench-4.0/evidence.json')
        rows=[dict(x[r['id']],title=r['title']) for r in e if r['mode']=='closed' and r['model']=='astra' and r['suite']!='stress']
    elif s=='legacy':
        rows=[dict(id=x['id'],prompt=x['prompt'],title=x['title'],lane=x['id'].split('-')[1]) for x in map(json.loads,(ROOT/'XinBench3/questions.jsonl').open())]
    else: rows=list(importlib.import_module(s).tasks())
    check(len(rows)==TARGETS[s] and all(t.get('prompt') and t.get('title') and t.get('lane') for t in rows),s+' incomplete')
    check(len(set(map(key,rows)))==len({t['id'] for t in rows})==len(rows),'duplicate tasks')
    return rows
def contract(s):
    cards=[dict(id=t['id'],lane=t['lane'],title=t['title'],prompt=key(t)) for t in tasks(s)]
    return dict(rules=RULES,group=s,inputs=cards,sources=sources(s))
def freeze(s):
    f=freeze_path(s)
    c=contract(s)
    if f.exists():check(read(f)['contract']==c and read(f)['sha256']==sha(pack(c)),s+' changed')
    else:
        prior=[t for q in f.parent.glob('*.json') for t in read(q)['contract']['inputs']]
        for k in ['prompt','id']:check(not {z[k] for z in c['inputs']}&{z[k] for z in prior},'reuse conflict')
        if s not in ('legacy','anchor','original'):
            old=set(sum(read(ROOT/'XinBench-public/publication/prior4.json').values(),[]))
            old.update(x['prompt'] for x in adapter.index().values())
            old.update(x['prompt'] for x in read(ROOT/'XinBench-public/output/XinBench-4.0/evidence.json'))
            check(not old & set(map(key,tasks(s))),'historical collision')
        put(f,dict(at=now(),sha256=sha(pack(c)),contract=c),True)
    return read(f)
def validate(s):
    check(freeze_path(s).is_file(),s+' not frozen')
    return freeze(s)
@functools.lru_cache(None)
def reuse():
    out={}
    def add(m,v,h,d):
        check((m,v,h) not in out,'duplicate evidence')
        out[m,v,h]=d
    anchor=read(ROOT/'XinBench-public/output/XinBench-4.0/evidence.json')
    for e in anchor:
        if e['suite']=='stress' or e['model'] not in MODELS:continue
        add(e['model'],e['mode'],e['prompt'],dict(source='v4.0.1',score=e['score'],status=e['status'],receipt=e['receipt'],request=e['request'],grade=e['grade'],probes=e['probes'],tokens=e['tokens'],supplement=e.get('supplement')))
    check(len(out)==100,'v4 ledger')
    old=ROOT/'XinBench3/results'
    led={(r['id'],r['mode']):r for r in csvread(old/'ledger.csv')}
    for r in csvread(old/'paired.csv'):
        for v in MODES:
            y=led[r['id'],v];check(y['receipt_sha256']==r[v+'_receipt_sha256'] and y['status']==r[v+'_status'],'v3 receipt')
            check(r[v+'_passed'] in ('True','False'),'v3 verdict')
            add('astra',v,y['question_sha256'],dict(source='v3.0',score=int(r[v+'_passed']=='True'),status=r[v+'_status'],receipt=y['receipt_sha256'],request=y['ticket_sha256'],grade=sha(pack(r)),probes=int(r['probes']) if v=='agent' else 0,tokens=int(r[v+'_totalTokens'])))
    check(len(out)==132,'v3 ledger')
    req={(x['model'],x['prompt']):x for x in csvread(p.CHIP/'requests.csv')}
    snapshot=read(V4/'original/snapshot.json')
    led={(a[0],a[1]):a for a in snapshot['ledger']}
    for t in tasks('original'):
        h=key(t)
        for m in MODELS:
            q=req.get((m,h))
            group=[led[m,z['key']] for z in adapter.index()[t['id']]['positions']]
            if q is None:
                check(not any(z[2] or z[3] or z[-1] is not None for z in group),'missing old ticket')
                continue
            check(q['effort']=='max' and q['status']=='ok' and (q['cli_model'] or q['reply_model']).lower()==MODELS[m], 'old model identity')
            check(all(z[2:4]==[q['request'],q['response']] and z[4] and type(z[-1])==bool for z in group),'old ledger mismatch')
            raw=ROOT/'private-dram/chipmax-20261227'/m
            check(all(sha(pack(read(raw/(h+'.'+a))))==q[a] for a in ('request','response')), 'old receipt digest')
            add(m,'closed',h,dict(source='Chip-Max',score=sum(z[-1]for z in group)/len(group),status='reused',receipt=q['response'],request=q['request'],grade=sha(pack(group)),probes=0,tokens=int(q['tokens']) if q['tokens'].isdigit() else None,positions=[dict(id=z[1],score=z[-1],grade=z[4]) for z in group]))
    return out
def folder(m,mode,h):return RUN/m/mode/h
def blocked(m,mode,t):
    h=key(t)
    if (m,mode,h) in reuse(): return 'imported'
    if folder(m,mode,h).exists():return 'existing'
    if p.folder(m,h,mode).exists() or p.old(m,h,mode) is not None:return 'held_history'
    if mode=='closed' and (ROOT/'private-dram/chipmax-20261227'/m/(h+'.request')).exists():return 'cross_queue'
    return None
def judge(s,i,a,public=False):
    if type(a)!=str or not a.strip() or len(a)>1500000:return {'pass':False,'feedback':'Invalid submission'}
    if s=='original':return adapter.grade(i,a,public)
    # Each task's frozen contract determines the outer container.
    array=(s=='manufacturing' and i in {'DEV-IV','DEV-VT','DEV-SCAN','FAB-REVIEW'}) or (s=='silicon' and i.startswith('WFR-'))
    try:
        def reject(x):raise ValueError('nonfinite')
        j=json.loads(a,object_pairs_hook=p.unique,parse_constant=reject,parse_float=lambda t:float(t) if math.isfinite(float(t)) else reject(t))
        if type(j) is not (list if array else dict):raise ValueError()
    except (ValueError,RecursionError,OverflowError):
        return {'pass':False,'feedback':'one JSON array, unique keys, finite numbers' if array else 'one JSON object, unique keys, finite numbers'}
    if s=='legacy':
        env={k:v for k,v in os.environ.items() if k in ['PATH','HOME','TMPDIR','LANG','USER']}
        proc=subprocess.run([sys.executable,'-B',str(HERE/'legacy_worker.py')],input=pack([i,a,public]),text=True,capture_output=True,cwd=ROOT/'XinBench3',env=env,timeout=240)
        if proc.returncode:raise RuntimeError('legacy verifier')
        return json.loads(proc.stdout)
    r=importlib.import_module(s).grade(i,a,public)
    check(r['pass'] in (True,False,None),'verdict type')
    return r
if __name__=='__main__':
    os.umask(0o077)
    print(Counter((m,r['source'],mode) for (m,mode,h),r in reuse().items()))
    for s in sys.argv[1:]:
        print(s,freeze(s)['sha256'], Counter((m,blocked(m,v,t)) for t in tasks(s) for m in MODELS for v in MODES))
