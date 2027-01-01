"""One ticket per version-independent prompt / model / mode. Offline unless --dispatch."""
from core import *
import argparse, time, tempfile, fcntl, concurrent.futures as futures, contextlib
import native, run as clients, readiness
from datetime import datetime

def emit(*z):print(now(),*z,flush=True)
def grade_existing(d,r):
    if (d/'grade.json').exists():return
    try:
        if r['status']=='complete':
            check(sha(r['answer'])==r['answer_sha256'],'answer checksum')
            g=judge(r['suite'],r['id'],r['answer'])
        elif r['status'] in ('over_budget','invalid_output','excess_calls'):
            g={'pass':False,'status':r['status']}
        else:return
        if g['pass'] is None:
            put(d/'pending.json',g)
        else:
            put(d/'grade.json',dict(g,receipt=digest(d/'receipt.json'),graded=now()),True)
        emit('grade',r['model'],r['id'],r['mode'],g['pass'])
    except Exception as exc:
        put(d/'pending.json',dict(status='verifier_error',reason=type(exc).__name__))
        emit('verifier pending',r['id'],type(exc).__name__)

def one(m,s,t,mode,credential,grading):
    if blocked(m,mode,t):return 'skip'
    h=key(t);d=folder(m,mode,h)
    d.parent.mkdir(parents=True,exist_ok=True)
    try:d.mkdir(mode=0o700)
    except FileExistsError:return 'skip'
    r=dict(id=t['id'],model=m,requested=MODELS[m],effort='max',prompt=h,suite=s,mode=mode,
           freeze=read(freeze_path(s))['sha256'],started=now(),status='claimed',calls=[],probes=[])
    put(d/'ticket.json',r,True)
    def log(x):put(d/'state.json',x)
    def probe(a):
        try:g=judge(s,t['id'],a,True)
        except Exception:
            r['probe_environment_error']=True
            return {'pass':None,'feedback':'Public verifier unavailable'}
        if g.get('status')=='environment_error':r['probe_environment_error']=True
        return {'pass':g.get('pass'),'feedback':str(g.get('feedback',''))[:2000]}
    start=time.monotonic()
    emit('begin',m,s,t['id'],mode)
    try:
        if m=='astra':
            with tempfile.TemporaryDirectory() as wd,native.Server(wd,time.monotonic()+60) as server:
                if s=='original' and mode=='closed': server.original_system=adapter.INSTRUCTION
                native.play(server,mode,t['prompt'],probe,r,log)
        elif m=='glm54':
            system=adapter.INSTRUCTION if s=='original' and mode=='closed' else BASE+' '+STYLE[mode]
            if s=='legacy':
                import ast
                z=ast.parse((ROOT/'XinBench3/runner.py').read_text())
                meta={a.targets[0].id:ast.literal_eval(a.value) for a in z.body if isinstance(a,ast.Assign) and getattr(a.targets[0],'id','') in ('BASE','STYLE','TOOL')}
                system=meta['BASE']+' '+meta['STYLE'][mode]
                clients.TOOL=meta['TOOL']
            try:clients.api(m,t['prompt'],probe,r,log,credential,system)
            finally:clients.TOOL=TOOL
        else:raise ValueError('model')
    except Exception as e:r.update(status='held',reason=type(e).__name__)
    if r.get('probe_environment_error') and r['status']=='complete':
        r['status']='probe_environment_error'
    r.update(finished=now(),seconds=round(time.monotonic()-start,3))
    put(d/'receipt.json',r,True)
    emit('finish',m,s,t['id'],mode,r['status'],r.get('reason',''),r.get('code',''),r.get('reset',''),len(r['probes']))
    grading.submit(grade_existing,d,r)
    return r['status']

def launch(m,groups,do=False,wait=False,secret=None,workers=1):
    check(m in MODELS and 1<=workers<={'astra':4,'glm54':1}[m],'worker bound')
    os.umask(0o077)
    RUN.mkdir(exist_ok=True,parents=True)
    if not do:
        for s in groups:
            if not freeze_path(s).exists():continue
            validate(s)
            print(s,Counter(blocked(m,v,t) or 'unclaimed' for t in tasks(s) for v in MODES))
        return
    if m=='glm54':
        secret=secret or readiness.credential(m)
        check(secret and readiness.p.MODELS[m]=='glm-5.4','missing official credential')
    else:check(readiness.check(m)['status']=='ready','Max unavailable')
    locks=[]
    for f in (RUN/(m+'.lock'),p.RUN/(m+'.lock'),ROOT/'private-dram/chipmax-20261227'/m/'.lock'):
        fd=f.open('a');fcntl.flock(fd,fcntl.LOCK_EX|fcntl.LOCK_NB);locks.append(fd)
    check(len(reuse())>=152,'receipts not loaded')
    deadline=time.monotonic()+48*3600
    done=set(); stop=False
    with futures.ThreadPoolExecutor(max_workers=2) as grading, futures.ThreadPoolExecutor(max_workers=workers) as pool:
        inflight=set();todo=[]
        while time.monotonic()<deadline:
            for s in groups:
                if s in done or not freeze_path(s).is_file():continue
                validate(s)
                add=[(s,t,v) for t in tasks(s) for v in MODES if blocked(m,v,t) is None]
                emit('ready',s,len(add));todo.extend(add);done.add(s)
            if (PRIV/('PAUSE-'+m)).exists():stop=True
            while todo and len(inflight)<workers and not stop:
                s,t,v=todo.pop(0)
                inflight.add(pool.submit(one,m,s,t,v,secret,grading))
            if not inflight:
                if stop or not wait or len(done)==len(groups):break
                time.sleep(15);continue
            complete,inflight=futures.wait(inflight,return_when=futures.FIRST_COMPLETED,timeout=12)
            for f in complete:
                status=f.result()
                if status not in ('skip','complete','invalid_output','over_budget','excess_calls'):
                    emit('hold new dispatch',m,status);stop=True
            if m=='glm54' and complete and not stop:time.sleep(3)
    emit('end',m,'halted' if stop else 'finished')
if __name__=='__main__':
    a=argparse.ArgumentParser()
    a.add_argument('model',choices=MODELS)
    a.add_argument('groups',nargs='+',choices=TARGETS)
    a.add_argument('--dispatch',action='store_true')
    a.add_argument('--wait',action='store_true')
    a.add_argument('--jobs',type=int,default=1)
    f=a.parse_args()
    launch(f.model,f.groups,f.dispatch,f.wait,workers=f.jobs)
