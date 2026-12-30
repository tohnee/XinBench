"""Run original graders on received answers only, with no networked model call."""
from engine.common import *
import tempfile,subprocess,sys
def attempt(k,path,text):
    p=ROOT/'original'/'controls'/(k+'.json')
    if not p.exists() or not read(p)['ok']:return
    f=path/'native.json'
    if f.exists() and (read(f)['result']['passed']!=None or read(f)['result']['status']=='invalid_output'):return
    with tempfile.TemporaryDirectory() as td:
        a=Path(td)/'submission.txt';a.write_bytes(text.encode())
        proc=subprocess.run([sys.executable,'-B',str(ROOT/'original'/'grade.py'),k,str(a)],capture_output=True,timeout=2100)
        if proc.returncode:raise ValueError((k,proc.stderr[-280:]))
        v=parse(proc.stdout.splitlines()[-1])
    require(v['id']==k and (not v.get('answer_sha256') or v['answer_sha256']==sha(text.encode())))
    if f.exists():f.rename(f.with_name('prior-'+sha(f.read_bytes())[:12]+'.json'))
    d=dict(answer=sha(text.encode()),ctrl=sha(p.read_bytes()),grader=sha((ROOT/'original'/'grade.py').read_bytes()),result=v,at=now())
    d['digest']=sha(d);write(f,d);print(k,v,flush=True)
if __name__=='__main__':
    for s in sorted((ROOT/'data').glob('00-*/lock.json')):
        lock,tests=loadstage(s.parent.name)
        for case in tests:
            k=case['id'];p=ROOT/'results'/s.parent.name/k
            if sys.argv[1:] and k not in sys.argv[1:]:continue
            if not (p/'receipt.json').exists():continue
            d=read(p/'receipt.json')
            if d['status']=='complete' and d['answer_sha256']==sha(d['answer'].encode()):attempt(k,p,d['answer'])
