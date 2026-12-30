"""Post-hoc paired diagnostics. Frozen evaluation and original pass gates are read-only."""
import statistics
from engine.common import require
def curve(cs,keys):
    blind=[x for x in cs if x['kind']=='blind']
    require(len(blind)==11 and len(cs)==13)
    sorted_tables={}
    for c in cs:
        table=keys[c['id']]['utilities']
        values=sorted(table.values(),reverse=True)
        sorted_tables[c['id']]=values
        m=statistics.median(values);n=len(values)
        require(c['n']==n and c['optimal']==values[0])
        require(c['rank_min']==1+sum(v>c['model_utility'] for v in values))
        require(c['rank_max']==sum(v>=c['model_utility'] for v in values))
        c.update(unique_utilities=len(set(values)),median=m,random_optimal=values.count(values[0])/n,
                 normalized_loss=round(c['model_regret']/(values[0]-m),6)if m!=values[0]else None)
        if c['kind']!='blind':continue
        b=c['baseline_utility']
        require(table[','.join(map(str,c['baseline_choice']))]==b)
        a=sum(v>b for v in values)
        require(c['baseline_pass']==(10*a<=n))
        c.update(baseline_rank_min=a+1,baseline_rank_max=a+values.count(b),baseline_regret=values[0]-b,
                 baseline_normalized_loss=round((values[0]-b)/(values[0]-m),6) if m!=values[0]else None)
    result=[]
    for bp,label in [(1000,'前 10%'),(500,'前 5%'),(100,'前 1%'),(50,'前 0.5%'),(10,'前 0.1%'),(0,'全局最优')]:
        model=[];base=[];expected=0
        for c in blind:
            values=sorted_tables[c['id']]
            n=len(values);cut=values[n*bp//10000]
            expected+=sum(z>=cut for z in values)/n
            for col,rank,v in [(model,'rank_min','model_utility'),(base,'baseline_rank_min','baseline_utility')]:
                hit=10000*(c[rank]-1)<=bp*n
                require(hit==(c[v]>=cut))
                if hit:col.append(c['id'])
        result.append(dict(gate=label,basis_points=bp,n=len(blind),model=len(model),baseline=len(base),expected_uniform=round(expected,5),
             model_only=sorted(set(model)-set(base)),baseline_only=sorted(set(base)-set(model))))
    return result
