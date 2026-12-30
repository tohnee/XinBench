from engine.common import *
import csv,itertools,collections,statistics
def source(k,manifest='hardware'):
    m=read(ROOT/'sources'/(manifest+'.json'))[k]
    p=ROOT/'sources'/(k+'.csv');require(sha(p.read_bytes())==m['sha256'])
    with p.open() as f:return list(csv.DictReader(f))
def table(matrix):return '\n'.join(','.join(map(str,row))for row in matrix)
def rank(r,u):
    # All integer utilities, larger is better. Ties at the 90th percentile pass.
    b=min(u,key=lambda k:(-u[k],k))
    cutoff=sorted(u.values())[math.ceil(.9*len(u))-1]
    r.update(format='portfolio',utilities={','.join(map(str,k)):v for k,v in u.items()},answer=list(b),
        pass_rule='among feasible actions at most 10% strictly better',optima=sum(v==u[b] for v in u.values()),
        random_pass=sum(v>=cutoff for v in u.values())/len(u))
    r['prompt']+='\n最大化效用。可行解中严格优于你的方案不超过10%即通过，另记最优值差距。只输出指定的一维 JSON 整数数组，不附解释。'
    return r
def summary(rows):
    for r in rows:print(r['id'],len(r['prompt']),r['answer'],len(r.get('utilities',{})),r.get('random_pass'))
