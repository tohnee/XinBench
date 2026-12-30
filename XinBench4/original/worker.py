"""Offline worker. Prompts never include non-public verifiers or saved submissions."""
from contextlib import contextmanager,redirect_stdout
import fcntl
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile

from adapter import DRAM, INSTRUCTION, read
from chipmax import protocol as p
from chip4r2 import grade as engine
from external_run import compose,guard,physical,recheck,toolenv,workspace
from external_run.collect import short_group
from external_run.engine import native
from v20 import panel
from v20.source import bank,digest,need,nv,seal,targets,V

def restore(ids):
    manifest=read('manifest.json')
    need(manifest['plan']==p.PIN and p.INSTRUCTION==INSTRUCTION)
    for n,h in manifest['code'].items():
        need(digest((DRAM/'tools'/n).read_bytes())==h, 'grading dependency drift')
    idx={m['id']:m for m in manifest['inputs']}
    b=bank()
    msgs={}
    for i in ids:
        m=idx[i]
        for t in m['positions']:
            k=t['key']
            need(t['harness']==p.BY_ID[k]['harness'] and p.BY_ID[k]['input_hash']==m['input'])
            msg=p.get_prompt(k,b[k])
            need(digest(msg)==m['prompt'])
            msgs[i]=msg
    return b,idx,msgs

def init_tools():
    # Require the preprovisioned tool tree. No installer / fetch operation here.
    tools=V/'isolated-tools'
    if sys.platform=='darwin':
        need((tools/'external-abc/oss-cad-suite/bin/yosys').is_file())
        os.environ['SILICONBENCH_TOOLS']=str(tools/'external-abc')
    cv=tools/'external-run-bin'
    need((cv/'pytest').is_file())
    # Match the frozen Chip-Max host launcher order, without inheriting user PATH entries.
    base=DRAM.parent/'tmp/tools7'
    host=[base/'shims',base/'icarus-verilog/13.0/bin',base/'yosys/0.72/bin',base/'ns/bin',DRAM/'vault/v7/OpenSTA/build',DRAM/'.venv/bin']
    need((host[1]/'iverilog').is_file() and (host[2]/'yosys').is_file())
    os.environ['PATH']=os.pathsep.join(map(str,[cv,*host,"/opt/homebrew/bin","/usr/bin","/bin","/usr/sbin","/sbin"]))

def public_probe(k,msg,answer):
    # v24.build operates only on the visible fragment. No private testbench or expansion.
    from v24.feedback import build
    with tempfile.TemporaryDirectory() as folder:
        x=build(k,msg,answer,Path(folder).resolve())
    # Strip host metadata even from tool diagnostics.
    text=x['feedback'].replace(str(DRAM),'<project>').replace(str(Path.home()),'<home>')
    text=re.sub(r'/(?:private/)?(?:var|tmp|Users|home|opt)/[^\s:]*','<local>',text)
    return {'pass':None,'status':'probe','feedback':text,'runs':x['runs'],'scope':x['scope']}

@contextmanager
def virtual_machine():
    """Serialize against the original offline worker. Never submit to a provider."""
    def lima(*args, timeout=90):
        return subprocess.check_output([str(compose.LIMA/'dist/bin/limactl'),*args],
            cwd=compose.LIMA,env=compose.lima_env(),timeout=timeout,text=True).strip()

    with (compose.WORK/'compose/.lock').open('r') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX)
        state=lima('list','cb','--format','{{.Status}}')
        need(state in {'Running','Stopped'})
        if state=='Stopped':
            lima('start','--tty=false','--timeout=4m','cb',timeout=270)
        try:
            h=lima('shell','--workdir=/tmp','cb','bash','-c','sha256sum ~/bench/guest.py').split()[0]
            need(h==digest(Path(compose.__file__).with_name('guest.py').read_bytes()))
            yield
        finally:
            if state=='Stopped': lima('stop','cb',timeout=150)

def docker(k,card,answer,scope):
    try:
        edits=panel.answer(card,answer) if scope=='dual' else workspace.submission(k,card,answer)
        need(edits and isinstance(edits,dict) and set(edits)<=set(targets(card)))
    except (TypeError,ValueError,RecursionError):
        return {'status':'invalid_output'}
    with tempfile.TemporaryDirectory() as d:
        payload=compose.pack(k,card,edits,Path(d).resolve())
    return compose.send(payload,scope)

def judge(k,b,answer,d):
    """Only the local proof reader is replaced. The original guarded EDA entry is unchanged."""
    oldbase,oldout,oldreader=engine.BASE,engine.OUT,engine.checked
    key='offline'
    def reader(*args):
        return {'id':k,'submitted':True,'origin':'xinbench4','answer':digest(answer),
                'receipt':seal([k,digest(answer)]),'harness':p.BY_ID[k]['harness']},answer
    engine.BASE=engine.OUT=d
    engine.checked=reader
    recheck.ALL_MODELS=physical.ALL_MODELS={key:key}
    try:
        with engine.redirect():
            card=b[k]
            if compose.scope(k):
                return docker(k,card,answer,compose.scope(k))
            rec=engine.grade_one(key,k,b)
            if '_analysis' in rec:
                native.analyze({'task':rec})
            if card[0] in ('code','heavy','silicon') and recheck.needs(k,key,rec) and rec['status']!='timeout':
                rec=recheck.replay(k,key,card,b,rec)
            if k in ('silicon/case_2001','silicon/case_9014') and rec.get('stage')=='physical':
                from external_run.grade import result_path
                from v20.source import save
                save(result_path(key,k),rec)
                with tempfile.TemporaryDirectory(dir='/private/tmp') as phys:
                    rr=physical.evaluate(k.split('/')[1],Path(phys),key,b)
                need(type(rr.get('model_score')) is bool)
                rec=dict(rr,status='verdict',passed=rr['model_score'])
            return rec
    finally:
        engine.BASE,engine.OUT,engine.checked=oldbase,oldout,oldreader

def final(m,b,answer):
    from contextlib import nullcontext
    keys=[t['key'] for t in m['positions']]
    vm=any(compose.scope(k) or k in ('silicon/case_2001','silicon/case_9014') for k in keys)
    verdicts=[]
    with virtual_machine() if vm else nullcontext():
        for k in keys:
            with tempfile.TemporaryDirectory() as folder:
                try:
                    rec=judge(k,b,answer,Path(folder).resolve())
                except guard.Violation:
                    rec={'status':'verdict','passed':False,'stage':'isolation'}
                except native.Blocked as e:
                    rec={'status':str(e)}
                except (OSError,ValueError,RuntimeError,TypeError,KeyError,subprocess.SubprocessError) as e:
                    rec={'status':'environment_error','cause':type(e).__name__}
                verdicts.append(dict(id=k,harness=p.BY_ID[k]['harness'],status=rec['status'],
                    grade=seal(rec),**{'pass':p.score(rec)}))
    scores=[x['pass'] for x in verdicts]
    s=None if None in scores else scores[0] if len(set(scores))==1 else sum(scores)/len(scores)
    return {'pass':s,'status':'verdict' if s is not None else 'pending',
            'feedback':'original verdict' if s is not None else 'unresolved verifier',
            'answer':digest(answer),'positions':verdicts}

def main(op,payload):
    if op=='prompts': return restore(payload)[2]
    i,answer=payload
    b,index,msgs=restore([i])
    init_tools()
    if op=='probe':
        return public_probe(index[i]['positions'][0]['key'],msgs[i],answer)
    need(op=='grade')
    nv()
    return final(index[i],b,answer)

if __name__=='__main__':
    os.umask(0o077)
    with redirect_stdout(sys.stderr): out=main(sys.argv[1],json.load(sys.stdin))
    print(json.dumps(out,ensure_ascii=False,allow_nan=False))
