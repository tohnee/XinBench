"""Verify offline evidence; produce independent student and examiner archives. No network calls."""
import csv,hashlib,io,json,os,sys,tempfile,zipfile
from pathlib import Path
from collections import Counter
ROOT=Path(__file__).resolve().parent
def H(data):return hashlib.sha256(data).hexdigest()
def enc(x):return json.dumps(x,ensure_ascii=False,sort_keys=True,separators=(',',':'),allow_nan=False).encode()
def load(f):return json.loads(f.read_bytes())
def need(x,name='invariant'):
    if not x:raise ValueError(name)
def paths():
    for x in ROOT.rglob('*'):
        rel=x.relative_to(ROOT)
        if not x.is_file() or any(c.startswith('.')or c=='__pycache__'for c in rel.parts)or x.suffix in ('.pyc','.tmp'):continue
        if x==ROOT/'SHA256SUMS':continue
        need(not x.is_symlink()and x.name!='checkpoint.json',str(rel))
        yield x
def check_evidence():
    history=set(load(ROOT/'prior.json').values());threads=set();turns=set();new=set()
    ledger=list(csv.DictReader(io.StringIO((ROOT/'results'/'ledger.csv').read_bytes().decode('utf-8-sig'))))
    need(len(ledger)==44)
    for b,n in [(ROOT,16),(ROOT/'stress',6)]:
        fr=load(b/'freeze.json');fh=H((b/'freeze.json').read_bytes())
        for name,h in fr['hashes'].items():need(H((b/name).read_bytes())==h,'changed '+name)
        q={x['id']:x for x in (json.loads(s)for s in (b/'questions.jsonl').read_bytes().splitlines())}
        need(len(q)==n and len(fr['schedule'])==2*n)
        need(len(list((b/'runs').glob('*/*/ticket.json')))==len(list((b/'runs').glob('*/*/receipt.json')))==2*n)
        summary=load(b/'results/summary.json');outcomes=load(b/'results/verdicts.json')
        need(summary['frozen']==fh and summary['plan']==fr['plan'])
        for i,x in q.items():
            h=H(x['prompt'].encode())
            need(h==x['prompt_sha256']==fr['prompt_hashes'][i] and h not in history|new)
            new.add(h)
        for m in ('closed','agent'):
            vals=[];calls=0
            for i,x in q.items():
                d=b/'runs'/i/m;t=load(d/'ticket.json');r=load(d/'receipt.json');v=outcomes[i][m]
                need(t['mode']==r['mode']==v['mode']==m and t['id']==r['id']==v['id']==i)
                need(t['question_sha256']==x['prompt_sha256'] and t['freeze_sha256']==fh and t['limits']==fr['plan']['limits'])
                need(t['created']>=fr['timestamp'] and t['ordinary'] is True)
                row=next(z for z in ledger if z['id']==i and z['mode']==m)
                need(H((d/'ticket.json').read_bytes())==r['ticket_sha256']==v['ticket_sha256']==row['ticket_sha256'])
                need(H((d/'receipt.json').read_bytes())==v['receipt_sha256']==row['receipt_sha256'])
                need(r['status']==v['status']==row['status'])
                if r.get('turn_sha256'):
                    need(r['thread_sha256'] not in threads and r['turn_sha256'] not in turns)
                    threads.add(r['thread_sha256']);turns.add(r['turn_sha256'])
                if 'setup'in r:
                    a=r['setup'];need(a['model']=='gpt-6.3-astra'and a['effort']=='max'and a['mcp_tools']==0 and a['ephemeral']and a['sandbox']=='readOnly')
                if 'answer'in r:need(H(r['answer'].encode())==r['answer_sha256'])
                if r['status']=='complete':
                    need(r['events']['turn/started']==r['events']['turn/completed']==1)
                    need(r['turn_status']=='completed' and len(r['probes'])==len(v['probes']))
                    need(r['usage']['totalTokens']<=196608 and r['usage']['outputTokens']<=65536 and r['turn_seconds']<=1800)
                    need(v['passed']==v['final']['passed'] and v['score']==v['final']['score'])
                probes=r.get('probes',[]);need(len(probes)<=(0 if m=='closed'else 6))
                for j,z in enumerate(probes,1):
                    need(z['index']==j and z['returned_sha256']==H(enc({'probe':j,'remaining':6-j,'result':z['result']})))
                calls+=len(probes);vals.append(v['passed'])
            a=summary['all'][m]
            need((a['n'],a['passed'],a['failed'],a['unknown'])==(n,vals.count(True),vals.count(False),vals.count(None)))
            need(a['pass_at_1']==(None if None in vals else vals.count(True)/n))
            need(a['calls']==calls)
        print(b.name,n,'paired cases reconciled')
    need(len(new)==22)
    print('Observed',len(threads),'unique threads and',len(turns),'unique turns')
def filesum(files):return ''.join(H(v)+'  '+k+'\n'for k,v in sorted(files.items())).encode()
def paper():
    result={}
    for path,key in [(ROOT,'main'),(ROOT/'stress','stress')]:
        f=load(path/'freeze.json')
        items=[json.loads(x)for x in (path/'questions.jsonl').read_bytes().splitlines()]
        result[key+'/exam.jsonl']=b''.join(enc({k:v[k]for k in ('id','title','prompt','prompt_sha256')})+b'\n' for v in items)
        result[key+'/protocol.json']=enc({k:f[k]for k in ('plan','base','style','tool','timestamp','prompt_hashes')})+b'\n'
    result['README.md']=('''# XinBench 3.0 题面包

主榜 main 有 16 道，另有 stress 独立压力组 6 道。每行一个 JSON 对象。按 protocol.json 固定顺序政策、同题面和两种指令。每个任务使用全新上下文，只把该条 prompt 交给受测模型，题号和摘要用于对账。两组分开计分。

闭卷禁用所有工具。Agent 只接收评测方托管的 test_candidate，参数 candidate_json 为字符串，编码一份 JSON 答卷。每题最多六次，仅返回公开试验。最终只交一份 JSON 对象。不得将评测包、判分代码、控制样例、旧版题库或任何历史答案提供给模型。公开试验与终验均需评测方完整包，终验结果仅在交卷后记录。

可用 shasum -a 256 -c SHA256SUMS 校验文件。题库为研究用自编任务，采用实测数据派生量、公开器件模型与设计仿真。测试目标和阈值不构成制造商规格。
''').encode()
    result['SHA256SUMS']=filesum(result)
    return result
def package(name,top,payload):
    out=ROOT.parent/'output';out.mkdir(exist_ok=True)
    dest=out/name
    tmp=dest.with_suffix('.part')
    with zipfile.ZipFile(tmp,'w')as z:
        for rel,b in sorted(payload.items()):
            info=zipfile.ZipInfo(top+'/'+rel,(2026,12,30,0,0,0));info.external_attr=0o100644<<16;info.create_system=3
            z.writestr(info,b,compress_type=zipfile.ZIP_STORED if rel.endswith('.zip')else zipfile.ZIP_DEFLATED,compresslevel=6)
    with zipfile.ZipFile(tmp)as z:
        need(len(z.namelist())==len(payload)and z.testzip()is None)
        for rel,b in payload.items():need(z.read(top+'/'+rel)==b,rel)
    tmp.replace(dest);h=H(dest.read_bytes())
    (out/(name+'.sha256')).write_text(h+'  '+name+'\n')
    print(dest.name,len(payload),'files',dest.stat().st_size,'bytes',h)
def main():
    check_evidence()
    items={p.relative_to(ROOT).as_posix():p.read_bytes()for p in paths()};manifest=filesum(items);sf=ROOT/'SHA256SUMS'
    if sys.argv[1:]==['--package']:
        sf.write_bytes(manifest);items['SHA256SUMS']=manifest
        package('XinBench-3.0-Astra63-Max.zip','XinBench3',items)
        package('XinBench-3.0-Exam22.zip','XinBench3-Exam22',paper())
    else:need(sf.read_bytes()==manifest,'package checksum list or file set changed');print('Verified',len(items),'files')
if __name__=='__main__':main()
