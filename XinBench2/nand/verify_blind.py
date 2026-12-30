"""Enumerate blind action sets and recheck the score table via a separate implementation."""
from pathlib import Path
from collections import Counter
from itertools import combinations
from statistics import correlation
import json,sys,re,hashlib
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D.parent))
from engine.grade import assess,controls

def require(test,label):
    if not test:raise ValueError(label)
def count_act(k):
    if k==1:
        for ids in combinations(range(1,17),5):
            if ids[1]<=6<ids[2]:yield ids
    if k==2:
        def rec(prefix,left):
            if len(prefix)==9:
                if left==0:yield tuple(prefix)
                return
            for val in range(min(3,left,4-prefix[-1] if prefix else 3)+1):
                yield from rec(prefix+[val],left-val)
        yield from rec([],8)
def panel(k,d,prompt):
    shown=[[int(x) for x in r.split(',')] for r in prompt.splitlines() if re.fullmatch('[0-9,]+',r)]
    a,b=[],[]
    if k==1:
        for idx,start in enumerate([*range(1,37,6),*range(69,129,6)],1):
            for p,rows in ((1,a),(0,b)):
                rows.append([sum(v for l,v in enumerate(d['Layer_Error_Cl_'+m],1) if start<=l<=start+5 and l%2==p) for m in ('SLC','TLC')])
            require(shown[idx-1]==[idx,start,*a[-1]],'calibration panel')
        require(len(shown)==16,'panel size')
    else:
        for p,rows,name in ((0,a,'Bit_Error_Map_Cl_TLC'),(1,b,'Bit_Error_Map_Cl_TLC_1')):
            for idx in range(9):
                rows.append(sum(1 for l,x in d[name] if 14*idx+1<=l<=14*idx+14 and 20000<=x<=47391 and ((x-20000)%256)//128==p))
        require(shown==[[i+1,i*14+1,i*14+14,num] for i,num in enumerate(a)],'cross-figure panel')
    return a,b
def utility(k,obs,x):
    if k==1:
        s=sum(obs[j-1][0] for j in x)*14;t=sum(obs[j-1][1] for j in x)
        return 11*min(s,t)+max(s,t)
    return sum(n*sum([10,8,7][:repeats]) for n,repeats in zip(obs,x))
def ranking_map(values):
    counts=Counter(values);total=0;r={}
    for v in sorted(counts):
        r[v]=total+(1+counts[v])/2;total+=counts[v]
    return [r[x] for x in values]
def check(k,row,d):
    require(row['kind']=='blind' and row['family']=='3D NAND' and row['id']==f'XB2-NAND-B{k}','type')
    a,b=panel(k,d,row['prompt'])
    actions=list(count_act(k));n=len(actions);require(1000<=n<=20000,'roster')
    calib=[utility(k,a,x) for x in actions];held=[utility(k,b,x) for x in actions]
    require({','.join(map(str,x)):v for x,v in zip(actions,held)}==row['utilities'],'util table')
    require(list(actions[held.index(max(held))])==row['answer'],'winner')
    freq=Counter(held);better={};s=0
    for v in sorted(freq,reverse=True):better[v]=s;s+=freq[v]
    best=calib.index(max(calib))
    passing=sum(1 for v in held if better[v]*10<=n)
    require(passing/n==row['random_pass'],'tie policy')
    require(row['optima']==freq[max(held)],'optima')
    random_pair_tie=sum(c*(c-1) for c in freq.values())/(n*(n-1))
    checks=controls(row)
    threshold=min(v for v in held if better[v]*10<=n)
    for value in [max(held),min(held),threshold,max(v for v in held if v<threshold),held[best]]:
        result=assess(row,json.dumps(actions[held.index(value)]))
        require(result['passed']==(better[value]*10<=n) and result['utility']==value,'decision')
    return dict(id=row['id'],actions=n,distinct_utilities=len(freq),best=max(held),optimal_actions=freq[max(held)],
                passing_actions=passing,cutoff=threshold,cutoff_ties=freq[threshold],random_pass=passing/n,
                tie_probability_two_distinct_actions=random_pair_tie,
                calibration_best_action=list(actions[best]),calibration_best_hidden_strictly_better=better[held[best]],
                calibration_best_hidden_percentile=100*(1-better[held[best]]/n),
                pearson_utility=correlation(calib,held),spearman_utility=correlation(ranking_map(calib),ranking_map(held)),
                engine_controls=checks)
def main():
    d=json.loads((D/'observed.json').read_text());raw=(D/'blind.json').read_bytes();rows=json.loads(raw)
    require(len(rows)==2,'roster')
    output=dict(sha256=hashlib.sha256(raw).hexdigest(),tasks=[check(k,row,d) for k,row in enumerate(rows,1)])
    print(json.dumps(output,indent=2))
if __name__=='__main__':main()
