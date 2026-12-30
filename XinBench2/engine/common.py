import hashlib,os,json,re,math
from pathlib import Path
from .runtime import ROOT,POLICY,MODEL,now
def pack(obj):return json.dumps(obj,ensure_ascii=False,sort_keys=True,allow_nan=False,separators=(',',':')).encode('utf8')
def sha(b):return hashlib.sha256(b if isinstance(b,bytes) else pack(b)).hexdigest()
def bad(*a):raise ValueError('invalid JSON')
def unique(obj):
    if len(dict(obj))!=len(obj):bad()
    return dict(obj)
def parse(s):return json.loads(s,parse_constant=bad,object_pairs_hook=unique)
def read(path):return parse(Path(path).read_bytes())
def write(path,obj):
    p=Path(path);p.parent.mkdir(exist_ok=True,parents=True)
    temp=p.with_name(p.name+f'.{os.getpid()}.part')
    temp.write_bytes(json.dumps(obj,ensure_ascii=False,indent=2,allow_nan=False).encode()+b'\n')
    os.replace(temp,p)
def require(check,msg='validation failed'):
    if not check:raise ValueError(msg)
def code_hash():
    return {p.name:sha(p.read_bytes()) for p in sorted((ROOT/'engine').glob('*.py'))}
def fresh(rows):
    old=read(ROOT/'archive/exclusions.json')
    require(sha(old)=='2e9352488572d0e9daffb2df639f40e4c7248962bde979baec460c3b9a67061f','old inventory drift')
    for r in rows:
        require(r['id'].startswith('XB2-') and r['id'] not in old and sha(r['prompt'].encode()) not in {v['prompt'] for v in old.values()},'previous submission')
        require(r.get('format','exact') in ('exact','portfolio'))
def freeze(rows,stage):
    fresh(rows)
    from .grade import controls
    for row in rows:controls(row)
    require(re.fullmatch('[a-z0-9_-]+',stage))
    require(len(rows)>0,'empty batch')
    ids=set(); questions=set()
    for r in rows:
        require(re.fullmatch('[a-zA-Z0-9._-]+',r['id']) and not r['id'].startswith('.') and r['id'] not in ids,'invalid or duplicate ID')
        require(isinstance(r['prompt'],str) and r['prompt'].strip() and r['prompt'] not in questions,'invalid or duplicate prompt')
        require(r['source'] and r['family'] and r['kind'] and r['provenance'] and r['tier'] in ['P0','P1','P2'])
        ids.add(r['id']);questions.add(r['prompt'])
        if r.get('format')!='upstream':
            require(type(r['answer'])==list and r['answer'] and all(type(v) in (int,float,str) for v in r['answer']),r['id'])
            require(type(r.get('tol',0)) in (float,int) and 0<=r.get('tol',0)<1,r['id']+' tol')
    p=ROOT/'data'/stage
    public=[{k:r[k] for k in ['id','prompt']} for r in rows]
    lock={'version':'XinBench-2.0','stage':stage,'code':code_hash(),'policy':POLICY,'public':sha(public),'private':sha(rows),'ids':[r['id'] for r in rows]}
    if (p/'lock.json').exists():
        require(lock==read(p/'lock.json')['binding'],'frozen stage changed')
        return
    for p2 in (ROOT/'data').glob('*/lock.json'):
        for q in read(p2.with_name('questions.json')):
            require(q['id'] not in ids and q['prompt'] not in questions,'cross-stage duplicate')
    write(p/'questions.json',public);write(p/'key.json',rows)
    write(p/'lock.json',{'frozen_at':now(),'binding':lock,'digest':sha(lock)})
def loadstage(stage):
    path=ROOT/'data'/stage
    d=read(path/'lock.json'); x=d['binding']
    require(sha(x)==d['digest'] and x['stage']==stage and x['policy']==POLICY and x['code']==code_hash(),'lock mismatch')
    q=read(path/'questions.json'); k=read(path/'key.json')
    require(x['public']==sha(q) and x['private']==sha(k) and q==[{y:i[y] for y in ('id','prompt')} for i in k] and x['ids']==[r['id'] for r in k])
    fresh(k)
    return d,k
