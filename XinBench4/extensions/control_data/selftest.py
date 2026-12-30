"""Offline conformance tests. Never submits an answer to a model."""
from pathlib import Path
import copy, hashlib, importlib.util, json, sys
sys.dont_write_bytecode=True
folder=Path(__file__).resolve().parent
spec=importlib.util.spec_from_file_location('xb4control',folder.parent/'control.py')
c=importlib.util.module_from_spec(spec)
spec.loader.exec_module(c)

def reference(k):
    if k=='CTL-OPENHBM':
        return {'B133':'r&t&~(d|w)','B145':'r&t&~d&~w','P36':'a|b&v','R92':'~f|p&~e','R105':'~f|p'}
    if k=='CTL-LITEDRAM':
        return {'slot':2,'module':'max(ck,(ps+period-1)//period)','init':'min(8,max(4,n if n!=-1 else t*ph))','decode':'4+((mr6>>10)&7)','slack':'ph*t-decoded'}
    if k=='CTL-DREAM':
        return {'orders':[[39,42,50,1148392],[18,19,39,1909176],[21,22,50,2048000],None,[22,49,50,2296784]]}
    if k not in c.SNAP:raise ValueError('unknown task')
    obj=c.SNAP[k]
    # Recover unknown fields only from the public calibration examples.
    m=obj['profile']['ticks_per_ck']
    one,two,three=[x[1] for x in obj['calibration'][:3]]
    ck=dict(nRCD=(one[1]-m+1)//m,nRCDRD=(one[1]-m+1)//m,nRCDWR=(two[1]-m+1)//m,
            nRP=(one[3]-one[2]+m)//m,nWTRL=(two[2]-two[1])//m-obj['profile']['ck']['nCWL']-obj['profile']['ck']['nBL'],
            nRTW=(two[3]-two[2])//m,nRFC=(three[1]+m)//m)
    engine=c._load('v24test',c.verify_file('tools/v24/timing.py'))
    p=copy.deepcopy(obj['profile'])
    answer=[ck[x] for x in obj['fields']]
    p['ck'].update(dict(zip(obj['fields'],answer)))
    traces=[]
    for stream,stalls in obj['target']:
        requests=[]
        for i,word in enumerate(stream.split()):
            requests.append([2*i,'REFab','*',0] if word=='F' else [2*i,dict(R='RD',W='WR')[word[0]],word[1],int(word[2])])
        traces.append([a[0] for a in engine.schedule(p,{'requests':requests,'blocked':stalls})])
    return {'ck':answer,'traces':traces}

def run():
    for rel in c.EVIDENCE['sha256']: c.verify_file(rel)
    results={}
    for row in c.tasks():
        k=row['id']
        checks={}
        def case(label,a,expected,public=False):
            text=a if isinstance(a,str) else c.compact(a)
            actual=c.grade(k,text,public)
            if actual['pass'] is not expected:raise AssertionError((k,label,actual,expected))
            checks[label]='ok'
        a=reference(k)
        case('reference_public',a,True,True)
        case('reference_final',a,True)
        case('duplicate_key','{"slot":1,"slot":2}',False)
        case('non_object','[]',False)
        case('malformed','{',False)
        if k=='CTL-OPENHBM':
            case('untouched RTL',{},False)
            for module,pos in [('ras','R92'),('bank','B145'),('pmu','P36')]:
                case(f'revert {module}',{i:j for i,j in a.items() if i!=pos},False)
            case('waiver or code injection',a|dict(R92="p; $display(1)"),False)
            case('mutation invisible to visible tests',a|dict(B133='r'),False)
            case('different equivalent edit',a|dict(P36='(v&b)|a'),True)
        elif k=='CTL-LITEDRAM':
            for field,mutation in [('module','max(ck,ps//period)'),('init','4'),('decode','mr6>>10'),('slack','decoded-t*ph'),('slot',0)]:
                case('mutate '+field,a|{field:mutation},False)
            case('reject bool slot',a|dict(slot=True),False)
            case('attribute access',a|dict(init='n.__class__'),False)
            case('unsafe call',a|dict(init='open("abc")'),False)
            case('shift bound',a|dict(init='n>>17'),False)
            case('ignore missing historical tCCD',a|dict(init='max(4,min(8,n))'),False)
        elif k=='CTL-DREAM':
            case('empty plan',dict(orders=[None]*5),False)
            x=copy.deepcopy(a);x['orders'][4]=None
            case('public no optimality oracle',x,True,True)
            case('invalid infeasibility',x,False)
            x=copy.deepcopy(a);x['orders'][0][-1]-=1
            case('bad certificate',x,False)
            x=copy.deepcopy(a);x['orders'][0][0]=x['orders'][0][1]
            case('duplicate device',x,False)
        else:
            x=copy.deepcopy(a);x['traces'][1][-1]+=1
            case('pipeline public leakage check',x,True,True)
            case('off by one trace',x,False)
            for i,f in enumerate(c.SNAP[k]['fields']):
                x=copy.deepcopy(a);x['ck'][i]+=1
                case(f'perturb {f}',x,False)
                case(f'visible sensitivity {f}',x,False,True)
            x=copy.deepcopy(a);x['ck'][0]=True
            case('reject bool',x,False)
        results[k]=checks
    files=[folder.parent/'control.py',folder/'rtl.py',folder/'build.py',folder/'inputs.json',folder/'evidence.json',Path(__file__)]
    return dict(scope='offline validation only, zero model calls',tests=sum(map(len,results.values())),checks=results,
                sha256={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in files})
if __name__=='__main__':
    print(json.dumps(run(),indent=2,sort_keys=True))
