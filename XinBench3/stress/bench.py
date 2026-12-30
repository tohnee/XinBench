"""XinBench 3.0 interface and protocol. No model requests in this module."""
import json, math, os, random, re, sys, platform
from pathlib import Path
from importlib import import_module
from functools import lru_cache
from runner import ROOT,sha,check,pack,LIMITS,MODES,BASE,STYLE,TOOL,now

sys.path.insert(1,str(ROOT.parent))
TRACKS={'PVT':('pvt',2),'LOT':('lot',2),'ECO':('eco',2)}
PARENT='6c57ff546b7c937e5f18d4a74cb847ce298ebe143a97959842ece30b44ba9f63'
def parent_lock():
    base=ROOT.parent/'freeze.json'
    check(digest(base)==PARENT,'core freeze')
    for name,expected in read(base)['hashes'].items():check(digest(ROOT.parent/name)==expected,'core dependency '+name)
PLAN={'version':'3.0.0-stress','parent':PARENT,'cohort':'Predeclared six supplementary tasks after initial core observations; never pool into main score.','n':sum(n for _,n in TRACKS.values()),'tracks':TRACKS,'limits':LIMITS,
      'conditions':MODES, 'order':'shuffle pairs with Python 3.11 random seed 300021. Alternate condition order; scheduling may overlap.',
      'outcome':'binary final-answer public AND unseen engineering gates. One turn. No best-of-k.',
      'population':'all 6 additional cases, each equally weighted. Pass@1 null if any missing verdict.',
      'failure':'Malformed answer, excess probes >9, 1800s timeout from turn/start send, only if turn/started confirmed, post hoc total or output token overflow count as failures.',
      'isolate':'Absent or ambiguous provider receipts, protocol, identity, setup and grading infrastructure errors are unknown. No model retry.',
      'paired':'Agent minus closed percentage points. Discordant counts and two-sided exact McNemar on complete pairs only, descriptive.',
      'secondary':'Scores specific to track, runtime and usage. First validly requested probe (index 1, even malformed) vs final offline. Never select best.',
      'protocol':'Single ephemeral app-server thread per condition; identical task. Only Agent has the public test_candidate tool. Record zero-use cases without retry.'}
F=ROOT/'freeze.json'
def read(p):return json.loads(p.read_bytes())
def put(p,data,exclusive=False):
    p.parent.mkdir(exist_ok=True,parents=True)
    dst=p if exclusive else p.with_suffix('.tmp')
    with dst.open('xb' if exclusive else 'wb') as file:
        file.write(pack(data)+b'\n');file.flush();os.fsync(file.fileno())
    if not exclusive:os.replace(dst,p)
def digest(p):return sha(p.read_bytes())
def rel(p):return p.relative_to(ROOT).as_posix()
def case_track(i):
    check(isinstance(i,str)and re.fullmatch(r'XB3-[A-Z]+-[A-Za-z0-9_-]+',i),'ID')
    return i.split('-')[1]
@lru_cache
def suite(tr):return import_module(TRACKS[tr][0]+'.suite')
def questions(tracks=None):
    prior=read(ROOT/'prior.json');seen=set(prior.values());out={}
    check(len(prior)==124)
    for t in (tracks or TRACKS):
        cases=suite(t).cases()
        check(len(cases)==TRACKS[t][1],t)
        for c in cases:
            i=c['id'];h=sha(c['prompt'].encode())
            check(i not in out and i not in prior and h not in seen and case_track(i)==t,i)
            seen.add(h);out[i]=dict(c,prompt_sha256=h)
    return out
def raw_answer(x):
    def unique(pairs):
        d=dict(pairs)
        if len(d)!=len(pairs):raise ValueError
        return d
    def reject(x):raise ValueError
    if type(x)!=str or len(x.encode())>16384:raise ValueError
    v=json.loads(x,object_pairs_hook=unique,parse_constant=reject)
    if type(v)!=dict:raise ValueError
    pack(v)
    return v
def failure(msg):return dict(passed=False,score=0,feedback=msg,metrics={'invalid':True})
def evaluate(i,raw,hidden):
    if type(hidden)!=bool:raise ValueError
    try:v=raw_answer(raw)
    except (TypeError,ValueError,RecursionError,OverflowError):return failure('需要一个有效 JSON 对象，禁止重复键、非有限数、附加文本或超过 16384 字节。')
    m=suite(case_track(i))
    r=m.evaluate(i,v,hidden)
    check(set(r)=={'passed','score','feedback','metrics'} and type(r['passed'])==bool and
          type(r['score'])in(int,float)and 0<=r['score']<=100 and type(r['feedback'])==str and type(r['metrics'])==dict,'grader contract')
    return json.loads(json.dumps(r,allow_nan=False,ensure_ascii=False))
def probe(i,x):return evaluate(i,x,False)
def control(i):
    m=suite(case_track(i));out={}
    for k in ['gold','bad']:
        x=pack(getattr(m,k)(i)).decode()
        a=probe(i,x);b=evaluate(i,x,True)
        check(b['passed']==(k=='gold') and (k=='bad' or a['passed']),i+' '+k)
        out[k]={'answer':json.loads(x),'public':a,'final':b}
    check(not evaluate(i,'{}',True)['passed'],i+' empty')
    return out
def files():
    yield from (ROOT/name for name in ['bench.py','runner.py','runtime.py','experiment.py','analysis.py','test_protocol.py','plan.json','prior.json','questions.jsonl','controls.json'])
    for directory,n in TRACKS.values():
        for p in (ROOT/directory).rglob('*'):
            if p.is_file()and 'evidence' not in p.relative_to(ROOT).parts and not any((elt.startswith('.')or elt=='__pycache__')for elt in p.relative_to(ROOT).parts) and p.suffix in ('.py','.json','.gds','.sv','.inc','.rb','.csv','.lydrc','.gds2'):
                yield p
def design(q):
    order=list(q);random.Random(300021).shuffle(order)
    return [[i,k]for j,i in enumerate(order)for k in (MODES if j%2==0 else MODES[::-1])]
def freeze():
    parent_lock()
    check(not F.exists() and not (ROOT/'runs').exists(),'already frozen')
    q=questions()
    (ROOT/'questions.jsonl').write_bytes(b''.join(pack(c)+b'\n'for c in q.values()))
    controls={}
    for i in q:
        controls[i]=control(i);print(i,'OK',flush=True)
    put(ROOT/'controls.json',controls)
    put(F,{'plan':PLAN,'timestamp':now(),'system':platform.system(),'python':platform.python_version(),
           'base':BASE,'style':STYLE,'tool':TOOL,'schedule':design(q),'prompt_hashes':{i:c['prompt_sha256']for i,c in q.items()},
           'hashes':{rel(p):digest(p)for p in files()}},True)
    verify()
    print('Frozen',digest(F))
def verify():
    parent_lock()
    f=read(F)
    check(pack(f['plan'])==pack(PLAN) and f['base']==BASE and f['style']==STYLE and f['tool']==TOOL)
    check(set(f['hashes'])=={rel(p)for p in files()},'file set changed')
    for p,h in f['hashes'].items():check(digest(ROOT/p)==h,'changed '+p)
    q=questions()
    check(f['schedule']==design(q) and f['prompt_hashes']=={i:c['prompt_sha256']for i,c in q.items()})
    check(list(q.values())==[json.loads(x)for x in (ROOT/'questions.jsonl').read_bytes().splitlines()])
    return q
if __name__=='__main__':
    if sys.argv[1:]==['freeze']:freeze()
    elif sys.argv[1:]==['verify']:print(len(verify()),'verified')
    elif sys.argv[1:]==['controls']:
        for i in verify():check(control(i)==read(ROOT/'controls.json')[i],i)
        print('positive/negative controls replayed')
    elif len(sys.argv)==3 and sys.argv[1]in('probe','grade'):
        i=sys.argv[2];check(i in verify());print(pack(evaluate(i,sys.stdin.read(),sys.argv[1]=='grade')).decode())
    else:sys.exit('bench.py freeze | verify | controls | probe ID < answer.json | grade ID < answer.json')
