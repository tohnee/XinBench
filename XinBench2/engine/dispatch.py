"""First submissions only. No automatic retry of a previously opened ticket."""
import tempfile,signal,subprocess,time,sys,threading,concurrent.futures
from .common import *
from .runtime import cli,env,quota
SYSTEM='Solve this single independent engineering assessment. The user message is the complete task. No external tools, no lookup, no access to local files or other agents. Output only the requested final artifact in the specified format, with no commentary or Markdown unless the task requires it.'
OFF=['hooks','shell_tool','unified_exec','shell_snapshot','apps','plugins','memories','multi_agent','multi_agent_v2','image_generation','browser_use_external','view_image','skill_search']
def cmd():
    a=[cli(),'exec','--ephemeral','--ignore-user-config','--ignore-rules','--skip-git-repo-check','--sandbox','read-only','--json','-m',MODEL]
    for k in OFF:a+=['--disable',k]
    a+=['--enable','skip_host_skill_discovery']
    for k,v in dict(model_reasoning_effort='max',web_search='disabled',project_doc_max_bytes=0,mcp_servers={},developer_instructions=SYSTEM,approval_policy='never',suppress_unstable_features_warning=True).items():a+=['-c',k+'='+json.dumps(v)]
    return a+['-']
def interpret(raw,err,ret,timeout):
    state={'stdout_digest':sha(raw),'stderr_digest':sha(err),'exit':ret}
    try: rows=[parse(line) for line in raw.splitlines() if line.strip()]
    except Exception:return dict(state,status='unparsed')
    types=state['events']=[r.get('type') for r in rows]
    state['echo_model']=sorted({r['model'] for r in rows if r.get('model')})
    state['echo_effort']=sorted({r['reasoning_effort'] for r in rows if r.get('reasoning_effort')})
    pre=types.index('turn.started') if 'turn.started' in types else 0
    # A client catalogue warning may be emitted before the only model turn.
    benign=[i for i,r in enumerate(rows[:pre]) if r.get('type')=='item.completed' and r.get('item',{}).get('type')=='error']
    state['client_warnings']=len(benign)
    rows=[r for i,r in enumerate(rows) if i not in benign]
    items=[r['item'] for r in rows if r.get('type')=='item.completed']
    state['items']=[i.get('type') for i in items]
    state['tool_events']=len([r for r in rows if r.get('type') in ('item.started','item.completed') and r.get('item',{}).get('type') not in ('reasoning','agent_message')])
    texts=[i.get('text','') for i in items if i['type']=='agent_message']
    if texts:state.update(answer=texts[-1],answer_sha256=sha(texts[-1].encode()))
    if rows and rows[-1].get('usage'):state.update(usage=rows[-1]['usage'])
    if timeout:return dict(state,status='deadline' if 'turn.started' in types else 'client_timeout')
    if ret or types.count('turn.completed')!=1 or types[-1:]!=['turn.completed'] or types.count('turn.started')!=1 or 'turn.failed' in types:
        combined=(err+raw).lower()
        reason=next((s for s in ['unknown feature','unexpected argument','usage limit','rate limit','quota','unauthorized','not supported','invalid value','authentication','connection','network','login'] if s.encode() in combined),'provider_or_transport')
        return dict(state,status='unresolved',reason=reason)
    if state['tool_events'] or set(state['echo_model'])-{MODEL} or set(state['echo_effort'])-{'max'}:return dict(state,status='protocol_error')
    texts=[i.get('text','') for i in items if i['type']=='agent_message']
    u=rows[-1].get('usage') or {}
    if len(texts)>1 or not all(type(u.get(k))==int and u[k]>=0 for k in ('input_tokens','output_tokens')):return dict(state,status='protocol_error')
    ans=texts[0] if texts else ''
    status='over_budget' if u['input_tokens']+u['output_tokens']>POLICY['max_total_tokens'] or u['output_tokens']>POLICY['max_output_tokens'] else 'complete'
    return dict(state,status=status,usage=u,answer=ans,answer_sha256=sha(ans.encode()))
def run(stage,only=None,workers=3):
    lock,key=loadstage(stage);root=ROOT/'results'/stage
    work=[k for k in key if (not only or k['id'] in only) and not (root/k['id']/'ticket.json').exists()]
    if not work:print(stage,'nothing unsubmitted');return
    for try_no in range(3):
        try:q=quota();break
        except (TimeoutError,OSError):
            if try_no==2:raise
            time.sleep(3)
    require(q['ordinary'] is True and q['model']==MODEL and 'max' in q['efforts'],'subscription or model unavailable')
    print(stage,len(work),q['cli'],q['model'],'max',flush=True)
    stop=threading.Event()
    def one(k):
        if stop.is_set():return
        p=root/k['id'];p.mkdir(parents=True,exist_ok=True)
        request=cmd();msg=k['prompt'].encode()
        t={'id':k['id'],'start':now(),'binding':lock['digest'],'prompt_sha256':sha(msg),'model':MODEL,'effort':'max','args_sha256':sha(request[1:]),'cli':q['cli'],'ordinary_usage':q['ordinary'],'tools':0}
        with (p/'ticket.json').open('xb') as f:f.write(pack(t)+b'\n');f.flush();os.fsync(f.fileno())
        began=time.monotonic();expired=False
        with tempfile.TemporaryDirectory(prefix='xb-exam-') as wd:
            proc=subprocess.Popen(request,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE,cwd=wd,env=env(),start_new_session=True)
            try:out,err=proc.communicate(msg,timeout=POLICY['wall_seconds'])
            except subprocess.TimeoutExpired:
                expired=True
                try:os.killpg(proc.pid,signal.SIGKILL)
                except ProcessLookupError:pass
                out,err=proc.communicate()
        d=interpret(out,err,proc.returncode,expired)
        d.update(id=k['id'],ticket=sha(t),end=now(),seconds=round(time.monotonic()-began,3))
        if d['status'] not in ('complete','deadline','over_budget'):
            diag=ROOT.parent/'private-xinbench'/stage/k['id'];diag.mkdir(parents=True,exist_ok=True,mode=0o700)
            # Only service diagnostics. Never log hidden reasoning or credentials.
            errors=[]
            for line in out.splitlines():
                try:
                    row=parse(line)
                    if row.get('type') in ['error','turn.failed']:errors.append(str(row.get('message') or row.get('error'))[:400])
                except ValueError:pass
            write(diag/'issue.json',{'errors':errors,'cli_error':err.decode(errors='replace')[-1100:]})
            stop.set()
        d['receipt_sha256']=sha(d);write(p/'receipt.json',d)
        print(k['id'],d['status'],d.get('reason',''),d['seconds'],d.get('usage',{}).get('output_tokens'),flush=True)
    with concurrent.futures.ThreadPoolExecutor(workers) as pool:list(pool.map(one,work))
if __name__=='__main__':
    run(sys.argv[1],sys.argv[2:] or None,int(os.getenv("XB_WORKERS","3")))
