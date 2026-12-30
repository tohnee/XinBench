"""Single attempt per locked case, no retry or alternate model."""
from .protocol import *
from engine.runtime import env,quota
from engine.dispatch import interpret
import tempfile,time,subprocess,signal,threading,concurrent.futures,sys
def run(stage,ids=None):
    l,rows=load(stage);folder=LAB/'results'/stage
    work=[r for r in rows if (not ids or r['id']in ids)and not(folder/r['id']/'ticket.json').exists()]
    if not work:print('no unsubmitted questions');return
    info=quota()
    require(info['ordinary'] is True and info['model']==MODEL and 'max'in info['efforts'])
    stop=threading.Event()
    def one(k):
        if stop.is_set():return
        p=folder/k['id'];p.mkdir(parents=True,exist_ok=True)
        with tempfile.TemporaryDirectory(prefix='xb2lab-')as wd:
            imgs=[]
            for i,x in enumerate(assets(k)):
                content=(ROOT/x['file']).read_bytes();require(sha(content)==x['sha256'])
                (Path(wd)/f'measurement{i+1}.png').write_bytes(content);imgs.append(sha(content))
            a=request(k);msg=k['prompt'].encode()
            t=dict(id=k['id'],start=now(),binding=l['digest'],prompt_sha256=sha(msg),images=imgs,model=MODEL,effort='max',args_sha256=sha(a[1:]),cli=info['cli'],ordinary_usage=True,tools=0)
            with (p/'ticket.json').open('xb')as f:f.write(pack(t)+b'\n');f.flush();os.fsync(f.fileno())
            began=time.monotonic();expired=False
            proc=subprocess.Popen(a,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE,cwd=wd,env=env(),start_new_session=True)
            try:out,err=proc.communicate(msg,timeout=POLICY['wall_seconds'])
            except subprocess.TimeoutExpired:
                expired=True
                try:os.killpg(proc.pid,signal.SIGKILL)
                except ProcessLookupError:pass
                out,err=proc.communicate()
            d=interpret(out,err,proc.returncode,expired)
            d.update(id=k['id'],ticket=sha(t),end=now(),seconds=round(time.monotonic()-began,3))
            d['receipt_sha256']=sha(d);write(p/'receipt.json',d)
            print(k['id'],d['status'],d.get('reason',''),d['seconds'],flush=True)
            if d['status'] not in ('complete','deadline','over_budget'):
                stop.set();write(ROOT.parent/'private-xinbench/lab'/k['id']/'error.json',dict(message=err.decode(errors='replace')[-1000:]))
    with concurrent.futures.ThreadPoolExecutor(2)as pool:list(pool.map(one,work))
if __name__=='__main__':run(sys.argv[1],sys.argv[2:])
