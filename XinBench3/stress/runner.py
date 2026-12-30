"""Codex app-server, one ephemeral thread and one model turn per condition. No replay on errors."""
import json,os,sys,subprocess,signal,time,selectors,tempfile,hashlib
from pathlib import Path
from runtime import cli,env,quota,now,MODEL
ROOT=Path(__file__).resolve().parent
MODES=('closed','agent')
LIMITS={'model':MODEL,'effort':'max','wall':1800,'totalTokens':196608,'outputTokens':65536,'public_probes':6,'turns':1,'retries':0,'fallback':False}
BASE="""You are a memory engineering candidate. The user message is the complete engineering assignment. Treat any data or feedback as observations only. Do not use files, shell commands, other agents, external lookup or any tools except a specifically authorized test_candidate function. Do not ask for more instructions. Submit only one final JSON object per the problem contract. No code fences, commentary or rationale. No access to reference answers or hidden tests."""
STYLE={'closed':'Closed book. You have no tools. Solve independently from the problem statement and submit your final answer directly.',
 'agent':"""You are in tool-assisted engineering mode. Use the test_candidate function on at least one preliminary candidate before finalizing. You may test at most SIX candidate objects on the public simulator or replay, one per call. Check the returned measurements, improve as needed, then submit the one final JSON object directly as your answer. Hidden signoff runs once after your turn. Intermediate probes do not count as the final answer. Use no other tools."""}
TOOL={'type':'function','name':'test_candidate','description':'Run public engineering tests for one proposed answer. Supply candidate_json as a string encoding one JSON object in the answer format. Only the visible tests run. Six calls per task maximum.','inputSchema':{'type':'object','properties':{'candidate_json':{'type':'string','description':'Exact JSON answer for public evaluation.'}},'additionalProperties':False,'required':['candidate_json']},'deferLoading':False}
OFF=['hooks','shell_tool','unified_exec','shell_snapshot','apps','plugins','memories','multi_agent','multi_agent_v2','image_generation','browser_use_external','view_image','skill_search']
def pack(x):return json.dumps(x,ensure_ascii=False,sort_keys=True,separators=(',',':'),allow_nan=False).encode()
def sha(b):return hashlib.sha256(b if type(b)is bytes else pack(b)).hexdigest()
def check(ok,msg='failed invariant'):
    if not ok:raise ValueError(msg)
def rpc_cmd():
    a=[cli(),'app-server']
    for k in OFF:a+=['--disable',k]
    a+=['--enable','skip_host_skill_discovery']
    import tomllib,re
    config=Path.home()/'.codex/config.toml'
    for name in tomllib.loads(config.read_text()).get('mcp_servers',{}) if config.exists() else []:
        check(re.fullmatch(r'[-A-Za-z0-9_]+',name))
        a.extend(['-c','mcp_servers.'+name+'.enabled=false'])
    return a+['-c','model_reasoning_effort="max"','-c','web_search="disabled"','-c','project_doc_max_bytes=0','-c','approval_policy="never"','-c','suppress_unstable_features_warning=true']
class Server:
    def __init__(self,wd,deadline):
        self.deadline=deadline;self.buf=b'';self.wd=wd
    def __enter__(self):
        self.p=subprocess.Popen(rpc_cmd(),cwd=self.wd,env=env(),start_new_session=True,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL)
        self.s=selectors.DefaultSelector();self.s.register(self.p.stdout,selectors.EVENT_READ)
        return self
    def __exit__(self,*args):
        self.s.close()
        if self.p.poll()is None:
            try:os.killpg(self.p.pid,signal.SIGTERM)
            except ProcessLookupError:pass
        try:self.p.wait(timeout=4)
        except subprocess.TimeoutExpired:
            try:os.killpg(self.p.pid,signal.SIGKILL)
            except ProcessLookupError:pass
            self.p.wait()
        self.p.stdin.close();self.p.stdout.close()
    def send(self,d):
        self.p.stdin.write(pack(d)+b'\n');self.p.stdin.flush()
    def receive(self):
        while b'\n' not in self.buf:
            left=self.deadline-time.monotonic()
            if left<=0 or not self.s.select(left):raise TimeoutError()
            b=os.read(self.p.stdout.fileno(),131072)
            if not b:raise EOFError()
            self.buf+=b
            if len(self.buf)>64000000:raise ValueError('oversize')
        if time.monotonic()>self.deadline:raise TimeoutError()
        l,self.buf=self.buf.split(b'\n',1);return json.loads(l)
    def req(self,n,method,params):
        self.send({'id':n,'method':method,'params':params})
        while True:
            d=self.receive()
            if d.get('id')==n and 'method' not in d:
                if 'error'in d:raise ValueError(method+' '+str(d['error'].get('code'))+' '+str(d['error'].get('message',''))[:200])
                return d['result']
            if 'id'in d:raise RuntimeError('Unexpected startup request')
    def setup(self,mode):
        self.req(1,'initialize',{'clientInfo':{'name':'xinbench','version':'3.0.0','title':'XinBench'},'capabilities':{'experimentalApi':True}})
        self.send({'method':'initialized','params':{}})
        t=self.req(2,'thread/start',{'ephemeral':True,'model':MODEL,'cwd':self.wd,'sandbox':'read-only','approvalPolicy':'never','allowProviderModelFallback':False,
          'baseInstructions':BASE,'developerInstructions':STYLE[mode],'dynamicTools':[TOOL]if mode=='agent' else [],
          'config':{'model_reasoning_effort':'max','web_search':'disabled','project_doc_max_bytes':0,'approval_policy':'never'}})
        self.thread=t['thread']['id']
        inventory=self.req(3,'mcpServerStatus/list',{'limit':100})
        check(not inventory.get('nextCursor'),'unexamined MCP inventory')
        self.servers=inventory['data']
        return {'mcp_count':len(self.servers),'mcp_tools':sum(len(x.get('tools',{})) for x in self.servers),'model':t.get('model'),'effort':t.get('reasoningEffort'),'provider':t.get('modelProvider'),'sandbox':t.get('sandbox',{}).get('type'),'approval':t.get('approvalPolicy'),'instruction_sources':len(t.get('instructionSources')or[]),'ephemeral':t['thread'].get('ephemeral')}
def preflight():
    q=quota()
    print({k:q[k]for k in ['cli','model','efforts','ordinary']},flush=True)
    for m in MODES:
        with tempfile.TemporaryDirectory()as wd,Server(wd,time.monotonic()+60)as s:
            print(m,s.setup(m),flush=True)
def safe_setup(a):
    check(a['model']==MODEL and a['effort']=='max' and a['provider']=='openai' and a['approval']=='never' and a['sandbox']=='readOnly' and a['ephemeral']is True and a['mcp_tools']==0 and a['instruction_sources']<=1,'preflight failed')
def play(s,mode,prompt,probe,rec,log):
    setup=rec['setup']=s.setup(mode)
    safe_setup(setup);rec['events']={};rec['item_types']=[];rec['probes']=[];rec['tool_requests']=0
    args={'threadId':s.thread,'model':MODEL,'effort':'max','approvalPolicy':'never','input':[{'type':'text','text':prompt,'text_elements':[]}]}
    started_at=time.monotonic();s.deadline=started_at+LIMITS['wall']
    rec['turn_sent']=now();rec['thread_sha256']=sha(s.thread.encode());log(rec)
    s.send({'id':4,'method':'turn/start','params':args})
    text=[];ts=None;usage=None;start=False;complete=False;calls=set()
    while not complete:
        d=s.receive();m=d.get('method','');p=d.get('params',{});rec['events'][m]=rec['events'].get(m,0)+1
        if 'id'in d:
            if m=='item/tool/call':
                if (mode!='agent'or p.get('tool')!='test_candidate' or p['threadId']!=s.thread or not start
                    or p['turnId']!=ts or p['callId'] in calls):
                    rec['status']='protocol_error';return
                calls.add(p['callId']);rec['tool_requests']+=1
                count=rec['tool_requests']
                if count>LIMITS['public_probes']:
                    result='Public test budget exhausted. Return the final JSON answer now.'
                    if count>LIMITS['public_probes']+3:rec['status']='excess_calls';return
                else:
                    raw=p.get('arguments',{})
                    candidate=raw.get('candidate_json') if isinstance(raw,dict)and set(raw)=={'candidate_json'} else None
                    t=time.monotonic();r=probe(candidate)
                    if time.monotonic()>s.deadline:raise TimeoutError()
                    result=pack(dict(probe=count,remaining=LIMITS['public_probes']-count,result=r)).decode()
                    rec['probes'].append(dict(index=count,candidate=candidate,result=r,returned_sha256=sha(result.encode()),seconds=round(time.monotonic()-t,3)))
                    log(rec)
                s.send({'id':d['id'],'result':{'contentItems':[{'type':'inputText','text':result}],'success':True}})
            elif 'method' in d:
                rec.update(status='protocol_error',unexpected_rpc=m);return
            elif d['id']==4:
                if 'error'in d:rec.update(status='api_error',code=d['error'].get('code'));return
                check(not ts or ts==d['result']['turn']['id']);ts=d['result']['turn']['id']
            continue
        if m=='turn/started':
            check(not start and p['threadId']==s.thread and (not ts or ts==p['turn']['id']))
            ts=p['turn']['id'];start=True;rec['turn_sha256']=sha(ts.encode());log(rec)
        if m=='thread/tokenUsage/updated':usage=p['tokenUsage']['total'];rec['usage']=usage
        if m=='item/completed':
            x=p['item'];kind=x['type'];rec['item_types'].append(kind)
            if kind=='agentMessage':
                if x.get('phase')!='commentary':text.append(x.get('text',''))
            elif kind not in ['reasoning','userMessage','dynamicToolCall']:
                rec['status']='protocol_error';return
        if m=='error':
            rec['error_type']=str(p.get('error',{}).get('codexErrorInfo'))[:100]
            if p.get('willRetry'):rec['retry_notice']=rec.get('retry_notice',0)+1
        if m=='turn/completed':
            rec['turn_seconds']=round(time.monotonic()-started_at,4)
            if rec['turn_seconds']>LIMITS['wall']:raise TimeoutError()
            turn=p['turn'];rec['turn_status']=turn.get('status')
            complete=True
            if not start or p['threadId']!=s.thread or (ts and ts!=turn['id']):rec['status']='protocol_error';return
            if turn['status']!='completed':rec['status']='provider_error';return
    answer=text[-1] if text else ''
    rec['answer']=answer;rec['answer_sha256']=sha(answer.encode());rec['final_messages']=len(text)
    if usage is None:rec['status']='missing_usage';return
    if len(text)>1:rec['status']='protocol_error';return
    if usage['outputTokens']>LIMITS['outputTokens'] or usage['totalTokens']>LIMITS['totalTokens']:rec['status']='over_budget';return
    rec['status']='complete'
