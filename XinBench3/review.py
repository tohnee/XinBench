"""Build the two static, offline evidence views without serving any requests."""
from pathlib import Path
import json,csv,io,zipfile,hashlib,sys
from bench import read,pack,ROOT,digest,check,case_track,suite,MODES,sha
from analysis import tab

def legacy():
    archive=ROOT/'archive/XinBench-2.0-Public.zip'
    check(digest(archive)=='7eda0c96ae587c2c257ba860ce79749ceb7867fd0b6c9057a834d716c089afd2')
    with zipfile.ZipFile(archive)as z:
        check(z.testzip()is None)
        def rows(file):return list(csv.DictReader(io.StringIO(z.read('XinBench2/results/'+file+'.csv').decode('utf-8-sig'))))
        check(hashlib.sha256(z.read('XinBench2/archive/XinBench-1.0.zip')).hexdigest()=='1117c476073d0de524672aff095c92e672758a7488115ce46440133129b4c1b6')
        a=rows('new36');check(len(a)==36 and sum(x['passed']=='True'for x in a)==34 and sum(x['strict']=='True'for x in a)==27)
        b=rows('all108');check(len(b)==108 and {x['id']for x in b}==set(read(ROOT/'prior.json')))
        check(all(x['prompt_sha256']==read(ROOT/'prior.json')[x['id']]for x in a))
    print('1.0 & 2.0 public archive IDs and 36 historical scores verified')
def margin(t,key,value,limit):
    slack=value-limit if limit>=0 else abs(limit)-value
    return {'group':t,'metric':key,'value':value,'comparison':'min'if limit>=0 else 'max','limit':abs(limit),'headroom_pct':round(100*slack/abs(limit),6) if limit else None}
def limits(t):
    tr=t['track'];k=t['id'].split('-')[-1];out=[]
    for m in MODES:
        a=t[m];g=a.get('final',{}).get('metrics',{});rows=[]
        if tr=='ANA'and 'worst'in g:
            spec=suite(tr).SPECS[k]
            for f,x in g['worst'].items():rows.append(margin('all',f,x,spec[f]))
        if tr=='DFM'and g.get('geometry_ok'):
            spec=suite(tr).LIMITS[k]
            for split in ('public','hidden'):
                for f,x in g[split+'_metrics'].items():rows.append(margin(split,f,x,spec[f]))
        if tr=='FAB'and g.get('feasible'):
            for split in ('public','hidden'):
                x=g[split];rows.append(margin(split,'loss',x['cost'],-x['limit']))
        if tr=='RTL'and 'wrong'in g:
            rows.append(margin('all','wrong_cycles',g['wrong'],0))
            rows[-1]['comparison']='max'
            rows.append(margin('all','operations',g['operations'],-g['operations_limit']))
            if g['synthesis_run']:rows.append(margin('all','generic_cells',g['generic_cells'],-g['max_cells']))
        for r in rows:out.append({'id':t['id'],'mode':m,'pass':a['passed'],**r})
    return out
def load(base):
    qs=[json.loads(x)for x in (base/'questions.jsonl').read_bytes().splitlines()]
    vs=read(base/'results/verdicts.json');summary=read(base/'results/summary.json')
    check(summary['frozen']==digest(base/'freeze.json'))
    for t in qs:
        i=t['id'];t['track']=case_track(i)
        for mode in MODES:
            v=t[mode]=vs[i][mode]
            f=base/'runs'/i/mode/'receipt.json'
            if f.exists():
                check(digest(f)==v['receipt_sha256'])
                r=read(f);v['answer']=r.get('answer')
                for a,b in zip(v['probes'],r.get('probes',[])):a['candidate']=b['candidate']
    return dict(tasks=qs,summary=summary)
def render(p,base,template=None):
    tpl=template or (ROOT/'dashboard.tpl').read_text()
    if base.name=='stress':
        tpl=tpl.replace('16 道全新工程题','6 道独立压力题').replace('各赛道仅 2–6 题','压力组每个赛道仅 2 题，单独计分').replace('XinBench　3.0','XinBench　3.0　压力组').replace("RTL:'控制 RTL',ANA:'晶体管电路',FAB:'实测决策',DFM:'版图填充'","PVT:'电路校准',LOT:'批次决策',ECO:'逻辑优化'").replace('href="报告.md"','href="../报告.md"').replace('href="README.md"','href="../README.md"')
    else:
        margins=[m for t in p['tasks']for m in limits(t)]
        if margins:(base/'results/headroom.csv').write_bytes(tab(margins))
    payload=pack(p).decode().replace('<',r'\u003c').replace('>',r'\u003e').replace('&',r'\u0026')
    (base/'index.html').write_text(tpl.replace('___PAYLOAD___',payload))
def audit(packages):
    receipts=[];tickets=[];rows=[]
    for path in packages:
        q=load(path);other=read(path/'results/supplement.json')
        for task in q['tasks']:
            for mode in MODES:
                v=task[mode];item=other[task['id']][mode]
                for a,b in zip(v['probes'],item['probe_audits']):a['audit']=b
                v['offline']=item.get('unbudgeted_final')
                v['offpub']=item.get('unbudgeted_public')
        render(q,path)
        for t in q['tasks']:
            for mode in MODES:
                v=t[mode]
                if v.get('turn_sha256'):receipts.append(v['turn_sha256'])
                if v.get('thread_sha256'):tickets.append(v['thread_sha256'])
                d=path/'runs'/t['id']/mode
                a=read(d/'ticket.json');b=read(d/'receipt.json')
                check(a['freeze_sha256']==q['summary']['frozen']and t['prompt_sha256']==a['question_sha256'])
                rows.append(dict(panel='stress'if path!=ROOT else 'main',id=t['id'],mode=mode,cli=a['client'],
                    status=b['status'],frozen=read(path/'freeze.json')['timestamp'],reserved=a['created'],sent=b.get('turn_sent'),completed=b['end'],
                    turns=b.get('events',{}).get('turn/started',0),tools=b.get('tool_requests',0),notices=b.get('retry_notice',0),
                    turn_sha256=b.get('turn_sha256'),thread_sha256=b.get('thread_sha256'),question_sha256=a['question_sha256'],answer_sha256=b.get('answer_sha256'),
                    ticket_sha256=digest(d/'ticket.json'),receipt_sha256=digest(d/'receipt.json')))
    check(len(tickets)==len(set(tickets)) and len(receipts)==len(set(receipts)))
    check(len(rows)==44 and len({(x['id'],x['mode'])for x in rows})==44)
    check(len({x['question_sha256']for x in rows})==22)
    (ROOT/'results/ledger.csv').write_bytes(tab(rows))
    print(len(tickets),'threads',len(receipts),'turns')
if __name__=='__main__':
    legacy()
    audit([ROOT,ROOT/'stress'])
