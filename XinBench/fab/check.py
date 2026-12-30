"""Offline regression checks including independent oracles for numeric corner cases."""
import json, hashlib, sys, math
from pathlib import Path
from collections import Counter
from decimal import Decimal as D
import generate as gen
p=Path(__file__).resolve().parent
raw=(p/'items.json').read_bytes()
assert hashlib.sha256(raw).hexdigest()=='c4a68cd27a41a8779cd2327169db40cbf085b8e4d2e3226f9582debf657b63be'
items=json.loads(raw)
assert items==gen.items
assert Counter((r['tier'],r['kind'])for r in items)=={('P0','合成'):6,('P1','合成'):6,('P1','实测'):2,('P1','仿真'):2}
assert len({r['prompt']for r in items})==len({r['id']for r in items})==16
assert len({r['family'] for r in items})==8
assert all((r['kind']=='合成')==r['prompt'].startswith('本题为独立合成案例。') for r in items)
assert max(len(r['prompt']) for r in items)<5000
answers={r['id'][4:]:r['answer'] for r in items}
# Enforce frozen synthetic boundary cases.
assert answers['SEM-01']==[2,7,'abcefin',4,2,1]
assert answers['SEM-02']==[73,4,1,1,2,45]
assert answers['GAA-01']==[212,256,192,197,250,196,-8,1]
# All operating points tested independently instead of relying on monotonicity.
ok=[]
for i in range(1,4):
 for a in (0,8,16):
  allpoints=[[r-a,h,w+a] for _,r,h,w in gen.q[i-1:i+2]]
  if all(x>=90 and y>=125 and z>=30 for x,y,z in allpoints):
   ok.append([gen.q[i][0],a,*map(min,zip(*allpoints))])
assert answers['GAA-02']==[len(ok),*min(ok)]
assert answers['NAND-01']==[2430,2135,1850,1571,1212,1000,50.12]
assert answers['NAND-02']==[1000,-1,300,2000,-1,4,7300]
assert sum(answers['AMR-01'][:4])==sum(answers['AMR-01'][4:8])==60
assert answers['AMR-02']==['123456',19,96,5,52,'124356',19,89,5,52]
assert answers['SECOM-01']==[2935,0,1,1,2,2,50]
assert answers['SECOM-02']==[150.63345,236,244,241,240,235,237,238,4,2]
assert answers['SMAT-01']==[10,3572,4597,2,9822]
# Independent shortest paths by repeated relaxation.
for off,skip in [(0,False),(4,True)]:
 d={u:(0 if u in (29,33) else 1e6)for u in range(18,36)}
 for _ in range(17):
  for u,v,t in gen.edges:
   if skip and (u,v)==(30,22):continue
   d[v]=min(d[v],d[u]+{5:2,1:7}[t])
 assert answers['SMAT-02'][off:off+4]==[d[j]for j in [23,28,32,35]]
assert answers['PHM16-01']==[12,24,13.6,11,4.99]
assert answers['PHM16-02']==[5.13,4.67,6.5,6.5,7.83,20.5,'A']
assert answers['PHM18-01']==[10,165,-1,-1,155,-1,-1,-1,165,10,-1,180]
x=(100*.90483742+300*.74081822+200*.81873075+50*.95122942)/6
y=(100*.90483742+100*.74081822+40)/3
assert answers['PHM18-02']==[round(z,2)for z in [x,y,x+y]]
# Read-only use of central grader if available.
if (p.parent/'engine'/'grade.py').is_file():
 sys.path.insert(0,str(p.parent))
 from engine.grade import controls
 print('negative controls rejected',sum(controls(i)for i in items))
print('OK',len(items),'max chars',max(len(r['prompt'])for r in items))
