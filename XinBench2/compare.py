"""Descriptive secondary analyses only. Never changes frozen pass/fail."""
from registry import *
from engine.grade import assess
from nand.blind import zone_case,stripe_case
from builders.sram import vectors
import statistics
def nearest(t):
    # 5-NN, features only, transfer a design utility. Hyperparameters chosen offline.
    v=vectors(t);train=v[24:144];test=v[144:167]
    X=[[math.log2(pt[1][j])if j<2 else pt[1][j]for j in range(6)]for pt in train+test]
    scale=[statistics.pstdev(col) or 1 for col in zip(*X[:120])]
    def distance(i,j):
        return sum(((x-y)/z)**2 for x,y,z in zip(X[i],X[j],scale))+sum(a!=b for a,b in zip(train[i][1][-1],test[j-120][1][-1]))
    limit=(145,308,610,1200,860,420) if t=='6t'else (215,388,680,1380,980,750)
    def util(y):
        z=[100*(a-b if i<3 else b-a)//b for i,(a,b) in enumerate(zip(y,limit))]
        return 80*int(min(z)>=0)+max(-60,min(z))+sum(max(-20,min(20,x))for x in z)
    s=[sum(util(train[i][2]) for i in sorted(range(120),key=lambda i:distance(i,j))[:5])for j in range(120,143)]
    return sorted(sorted(range(23),key=lambda k:-s[k])[:3])
def analyze(rows):
    res=[];ref=read(ROOT/'nand/observed.json')
    for _,cases in registry().values():
        for r in cases:
            if r['kind']=='exact':continue
            i=r['id'];scores=sorted(r['utilities'].values());best=max(scores);median=statistics.median(scores)
            raw=next(z for z in rows if z['id']==i)
            v=dict(id=i,kind=r['kind'],n=len(scores),unique_utilities=len(set(scores)),median=median,optimal=best,random_pass=raw['random_pass'],random_optimal=raw['random_optimal'])
            if r['kind']=='blind':
                if r['family']=='SRAM':
                    action=nearest(i.split('-')[2]);v['baseline']='5-NN'
                elif i.startswith('XB2-NAND-B'):
                    f=zone_case if i.endswith('1') else stripe_case
                    x=f(ref)[1];action=list(min(x,key=lambda z:(-x[z],z)));v['baseline']='calibration'
                else:
                    action=r['calibration_best'];v['baseline']='calibration'
                s=assess(r,pack(action))
                v.update(baseline_choice=action,baseline_pass=s['passed'],baseline_utility=s['utility'],baseline_regret=s['regret'])
            if 'utility'in raw:
                v.update(model_utility=raw['utility'],model_regret=raw['regret'],rank_min=1+raw['strictly_better'],rank_max=raw['strictly_better']+raw['tied'],
                         normalized_loss=round(raw['regret']/(best-median),6)if best!=median else None)
                if 'baseline_utility'in v:v['vs_baseline']='win'if v['model_utility']>v['baseline_utility']else 'tie' if v['model_utility']==v['baseline_utility']else 'loss'
            res.append(v)
    return res
if __name__=='__main__':
    t=analyze(read(ROOT/'results/verdicts.json'))
    for v in t:print(v['id'],v.get('model_utility'),v.get('baseline_utility'),v.get('vs_baseline'),v.get('normalized_loss'))
