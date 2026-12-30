"""LIVE ONLY when explicitly invoked with --submit-new. Never resubmit an ID/condition."""
from concurrent.futures import ThreadPoolExecutor
import argparse, sys, tempfile, time
from bench import ROOT,F,PLAN,MODES,LIMITS,read,put,sha,check,digest,verify,probe,now
from runner import Server,play,quota,safe_setup

def directory(i,m):return ROOT/'runs'/i/m
def ticket_data(i,m,q):
    return dict(id=i,mode=m,question_sha256=q[i]['prompt_sha256'],freeze_sha256=digest(F),limits=LIMITS)
def check_ticket(t,i,m,q):
    for k,v in ticket_data(i,m,q).items():check(t[k]==v,'invalid ticket '+k)
def use(q,i,m,client):
    dest=directory(i,m);ticket=dest/'ticket.json'
    if any((dest/n).exists()for n in ('ticket.json','receipt.json','checkpoint.json')):return 'preserved'
    check(digest(F)==client['freeze_sha256'])
    t=dict(**ticket_data(i,m,q),created=now(),client=client['cli'],ordinary=client['ordinary'])
    try:put(ticket,t,True)
    except FileExistsError:return 'preserved'
    start=time.monotonic();print(now(),'reserved',i,m,flush=True)
    r=dict(id=i,mode=m,ticket_sha256=digest(ticket))
    def checkpoint(record):put(dest/'checkpoint.json',record)
    try:
        with tempfile.TemporaryDirectory(prefix='exam-')as wd,Server(wd,start+90)as s:
            play(s,m,q[i]['prompt'],lambda raw:probe(i,raw),r,checkpoint)
    except TimeoutError:
        r['status']='timeout' if 'turn_sha256'in r and time.monotonic()>=s.deadline else 'unconfirmed_timeout'
        r['deadline_expired']=bool(r['status']=='timeout')
    except Exception as ex:
        r.update(status='interrupted' if 'turn_sent'in r else 'setup_error',error_class=type(ex).__name__)
    r.update(end=now(),elapsed=round(time.monotonic()-start,3))
    put(dest/'receipt.json',r,True)
    (dest/'checkpoint.json').unlink(missing_ok=True)
    print(now(),r['status'],i,m,r['elapsed'],'s',len(r.get('probes',[])),'probes',flush=True)
    return r['status']
def live(workers):
    q=verify();client=quota();client['freeze_sha256']=digest(F)
    check(client['ordinary']is True and client['model']==LIMITS['model']and 'max'in client['efforts'],'model or ordinary access unavailable')
    for m in MODES:
        with tempfile.TemporaryDirectory()as wd,Server(wd,time.monotonic()+60)as s:safe_setup(s.setup(m))
    queue=read(F)['schedule']
    check(1<=workers<=6)
    with ThreadPoolExecutor(max_workers=workers)as pool:
        def job(pair):return use(q,*pair,client)
        states=list(pool.map(job,queue))
    print({k:states.count(k)for k in set(states)})
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--submit-new',action='store_true',required=True)
    p.add_argument('--workers',type=int,default=4)
    args=p.parse_args();live(args.workers)
