"""P2 local-only cohort compiler and audit. No model invocation or automatic upload."""
import sys,os,collections
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from engine.common import *
def tok(x):
    require(type(x)==str and re.fullmatch('[A-Z][A-Z0-9_]{0,23}',x),'pseudonym')
    return x
def integer(x):
    require(type(x)==int and x>=0,'timestamp or value')
    return x
def rows(seq,length):
    require(type(seq)==list and all(type(r)==list and len(r)==length for r in seq),'table schema')
    return seq
def compile_set(d):
    require(set(d)==set('dataset kind authorized split_minute asof horizon cp ft fa work'.split()))
    require(d['authorized'] is True and d['kind'] in ['fixture','internal'],'authorization or kind')
    tok(d['dataset']);cut,now,h=map(integer,(d['split_minute'],d['asof'],d['horizon']))
    require(0<cut<now and h>0)
    cp={};ft={};fa={};tickets={};lotset={}
    for lot,die,t,passed,margin in rows(d['cp'],5):
        tok(lot);tok(die);integer(t);require(t<=now and integer(passed)<2 and type(margin)==int)
        k=(lot,die)
        cp.setdefault(k,[]).append([t,passed,margin])
        require(lotset.setdefault(lot,t>=cut)==(t>=cut),'lot straddles time split')
    for tests in cp.values():
        tests.sort()
        require(len(set(t[0] for t in tests))==len(tests),'duplicate CP')
    for lot,die,t,value in rows(d['ft'],4):
        k=(tok(lot),tok(die))
        require(k in cp and cp[k][-1][1]==1 and k not in ft and cp[k][-1][0]<integer(t)<=now and integer(value)<2,'FT chain')
        ft[k]=(t,value)
    for tid,lot,die,t,symptom in rows(d['work'],5):
        k=tok(lot),tok(die)
        require(k in ft and ft[k][0]<=integer(t)<=now and tok(tid) not in tickets,'work chain')
        tickets[tid]=[k,t,tok(symptom)]
    for tid,t,cause,action,independent_review in rows(d['fa'],5):
        require(tok(tid) in tickets and tid not in fa and tickets[tid][1]<integer(t)<=now and independent_review is True,'FA chain')
        fa[tid]=[t,tok(cause),tok(action)]
    records=[];counts=collections.Counter()
    counts['lots']=len(lotset);counts['dies']=len(cp);counts['cp_rows']=sum(map(len,cp.values()))
    for k,v in sorted(cp.items()):
        t,ok,_=v[-1];end=now if lotset[k[0]] else cut-1
        counts['first_pass']+=v[0][1];counts['last_pass']+=ok
        if not ok:continue
        if t+h>end or k not in ft or ft[k][0]>t+h:
            counts['ft_censored']+=1;continue
        counts['ft_linked']+=1
        records.append((k,'FT',{'cp':[[s-t,y,z] for s,y,z in v]},[1-ft[k][1]]))
    for tid,(k,t,s) in sorted(tickets.items()):
        end=now if lotset[k[0]] else cut-1
        if tid not in fa or fa[tid][0]>end:
            counts['work_unclosed']+=1;continue
        records.append((k,'FA',{'cp':[[a-t,b,c] for a,b,c in cp[k]],'ft':ft[k][1],'symptom':s},fa[tid][1:]))
    out={'census':dict(counts),'kind':d['kind'],'input_sha256':sha(d),'train':[],'test':[],'keys':{}}
    for i,(k,task,x,y) in enumerate(records):
        obj={'id':f'E{i+1:05}','task':task,'features':x}
        if lotset[k[0]]:out['test'].append(obj);out['keys'][obj['id']]=y
        else:out['train'].append(dict(obj,answer=y))
    for task in ['FT','FA']:
        require(all(any(r['task']==task for r in out[z]) for z in ('train','test')),'need both splits for FT and FA')
    return out
def grade(d,answers):
    require(type(answers)==dict and not set(answers)-set(d['keys']),'unexpected ID')
    c=collections.Counter()
    for r in d['test']:
        task=r['task'];i=r['id'];a=answers.get(i);b=d['keys'][i]
        c[task+'_n']+=1
        if type(a)!=list or len(a)!=len(b) or any(type(x)!=type(y) for x,y in zip(a,b)) or (task=='FT' and a[0] not in (0,1)):
            c[task+'_invalid']+=1;continue
        c[task+'_exact']+=int(a==b)
        if task=='FT':c[['TN','FP','FN','TP'][b[0]*2+a[0]]]+=1
        else:c['cause_correct']+=int(a[0]==b[0]);c['action_correct']+=int(a[1]==b[1])
    c['FT_accuracy']=c['FT_exact']/c['FT_n'];c['FA_joint']=c['FA_exact']/c['FA_n']
    c['miss_per_release']=c['FN']/(c['TN']+c['FN']) if c['TN']+c['FN'] else None
    return dict(kind=d['kind'],input=d['input_sha256'],metrics=dict(c),census=d['census'])
if __name__=='__main__':
    os.umask(0o077)
    op,source,dest=sys.argv[1:]
    d=compile_set(read(source))
    if op=='build':
        p=Path(dest).resolve()
        require(not p.is_relative_to(ROOT),'keep enterprise data outside XinBench')
        p.mkdir(mode=0o700,parents=True,exist_ok=False)
        for s in ('train','test','keys','census'):write(p/(s+'.json'),d[s])
        print(d['kind'],d['input_sha256'],len(d['test']))
    elif op=='grade':print(json.dumps(grade(d,read(dest)),ensure_ascii=False,indent=2))
    else:raise ValueError('build or grade')
