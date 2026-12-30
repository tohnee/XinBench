"""Validate DDR/HBM traces with the pinned upstream, then solve contest-derived questions."""
import json,tempfile,sys,tarfile,importlib,hashlib,itertools,os
from fractions import Fraction as F
from pathlib import Path
p=Path(__file__).resolve().parent
db='https://github.com/normal-computing-oss/DRAMBench/tree/4ab21b554022d7965ddd722cdcf8976499a81017'
jw='https://users.cs.utah.edu/~rajeev/jwac12/results_table.html'
archive=p/'DRAMBench.tar.gz'
if hashlib.sha256(archive.read_bytes()).hexdigest()!='7518b2ed44fa49001bd8747272102f1d7d72735fb22a284d3516c5e5e17807be':raise ValueError('archive mismatch')
tmp=tempfile.TemporaryDirectory()
with tarfile.open(archive) as f:
    for m in f.getmembers():
        if m.isfile() and m.name.startswith('DRAMBench-HEAD/drampyml/') and m.name.endswith('.py'):
            f.extract(m,path=tmp.name,filter='data')
sys.path.insert(0,str(Path(tmp.name)/'DRAMBench-HEAD'))
items=[]
def add(id,source,family,kind,prompt,answer,url):
    items.append(dict(id=id,tier='P0',source=source,family=family,kind=kind,prompt=prompt+'\n只交一维 JSON 整数数组，不附单位、解释或 Markdown。',answer=list(answer),tol=0,provenance=url))
def native(mod,seq,pred):
    factory=importlib.import_module('drampyml.standards.'+mod).create_standard
    spec=getattr(importlib.import_module('drampyml.memspecs.'+mod),{'ddr3':'DDR3_1600','ddr4':'DDR4_1866','hbm2':'HBM2'}[mod])
    net=factory(dict(spec)).petri_net
    hist=[]
    for op,r in seq:
        options=[i for (c,k),a in net.transitions.items() if str(k)==op and all(v is None or v==0 for v in vars(c).values()) for i in a]
        start=max(r,hist[-1]+1 if hist else 0)
        target=pred[len(hist)]
        for t in sorted(set([target,max(start,target-1)])):
            net.current_time=t;net.evaluate()
            good=[i for i in options if net.can_fire_transition(i)]
            if good:
                if len(good)!=1 or not net.fire_transition(good[0]):raise ValueError(op)
                hist.append(t);break
        else:raise ValueError((op,hist,target))
    return hist
def trace(i,mod,trace,rules):
    seq=[(x.split('@')[0],int(x.split('@')[1])) for x in trace.split()]
    rulemap={(a,b):int(c) for a,b,c in (r.split('-') for r in rules.split())}
    expected=[]
    for n,(op,r) in enumerate(seq):
        expected.append(max([r]+[t+rulemap.get((seq[j][0],op),1) for j,t in enumerate(expected)]))
    actual=native(mod,seq,expected)
    print(mod,i,actual,expected,flush=True)
    if actual!=expected:raise ValueError('independent simulation mismatch')
    prompt=f'在 {mod.upper()} 单 bank 的固定模型片段中，初始空闲。严格依次发命令，X@r 表示最早可在整数 tick r 发 X，相邻至少隔 1 tick。每条都尽早发，必须同时满足所有先前命令的最小间距。规则 A-B-d 表示 B 的时刻减任一先前 A 的时刻至少为 d。以下规则已充分，状态转换均合法，不加其他约束。\n{rules}\n命令为 {trace}\n按顺序给出每条实际发射时刻，最后追加因等待（实际时刻严格大于 r）而延后的命令数。'
    add(f'CORE-TIM-{i:02}','DRAMBench / '+mod,'trace_'+mod,'仿真',prompt,actual+[sum(t>r for t,(_,r) in zip(actual,seq))],db)
base='ACT-RD-10 ACT-WR-10 ACT-PRE-28 ACT-ACT-38 RD-PRE-6 WR-PRE-24 PRE-ACT-10 RD-RD-4 WR-WR-4 RD-WR-8 WR-RD-18'
trace(1,'ddr3','ACT@2 RD@8 RD@18 WR@22 RD@23 PRE@24 ACT@30 WR@66 PRE@71',base)
trace(2,'ddr3','REF@4 ACT@24 WR@114 WR@117 PRE@122 REF@133 REF@227 ACT@300 RD@301',base+' REF-ACT-88 REF-REF-88 PRE-REF-10')
trace(3,'ddr3','SRE@12 SRX@22 ACT@70 RD@90 WR@150 PRE@180 ACT@200 RD@600',base+' SRX-ACT-96 SRX-RD-512 SRX-WR-512')
trace(4,'ddr4','REF@8 ACT@150 RD@253 PRE@270','REF-ACT-243 ACT-RD-13 ACT-PRE-32 RD-PRE-8')
trace(5,'hbm2','REF@5 ACT@299 RD@305 PRE@321','REF-ACT-259 ACT-RD-15 ACT-PRE-29 RD-PRE-6')
trace(6,'hbm2','ACT@13 WR@20 PRE@30','ACT-WR-11 ACT-PRE-29 WR-PRE-24')
c=[574,578,582,583,585,586,596,614];e=[463929,449269,445294,447755,478194,454068,476942,497780]
table='JWAC 历史表摘录，每行依次是队伍编号、总周期数指标和 EDP 指标（各取表中整数刻度），均越小越好。按队伍汇总，允许两个指标来自不同策略，不推断同一硬件配置。\n'+'\n'.join(f'{i} {x} {y}' for i,(x,y) in enumerate(zip(c,e),1))+'\n'
def skyline(ids):return [i for i in ids if not any(c[j]<c[i] and e[j]<e[i] for j in ids)]
front=skyline(range(8)); losses=[max(F(x,min(c))-1,F(y,min(e))-1) for x,y in zip(c,e)]
best=min(range(8),key=lambda i:(losses[i],i))
add('CORE-JW-01','JWAC 2012','jwac_results','历史',table+'A 被支配指另有队伍两项都不差且至少一项严格更优。算每队两项相对损失（各项除该项全场最小值后减1）的最大值，选其最小者，平手取编号小者。输出非支配队伍数、按编号升序逐个列出非支配队伍编号、所选编号及其最大损失乘1000000后四舍五入到整数。',[len(front)]+[i+1 for i in front]+[best+1,int(losses[best]*1000000+F(1,2))],jw)
wins=[0]*8
for w in range(101):
    wins[min(range(8),key=lambda i:(w*F(c[i],min(c))+(100-w)*F(e[i],min(e)),i))]+=1
add('CORE-JW-02','JWAC 2012','jwac_results','历史',table+'遍历权重 w = 0 至 100 的每个整数。取 w×周期指标/全场最低周期指标 + (100−w)×EDP指标/全场最低EDP指标 最小者，平手取编号小者。计算时不舍入。按队伍编号顺序输出各队获选次数。',wins,jw)
def sched(n,jobs):
    def run(order):
        rows=[-1,-1];t=0;f=[]
        for k in order:
            r,b,row=jobs[k-1]
            t=max(t,r)+(2 if rows[b]==row else 5 if rows[b]==-1 else 8)
            rows[b]=row;f.append(t-r)
        return (max(f),sum(f),t,*order)
    ans=min(map(run,itertools.permutations(range(1,len(jobs)+1))))
    prompt='内存控制器离线重排，单服务单元，两个 bank 各自保留打开行，初始全关。按所选排列串行、不可抢占，每项从上项结束和自身到达二者较晚者立即开始，首项不早于0。目标 bank 关行、命中、换行分别耗 5、2、8 tick，结束后目标行打开，另一个 bank 状态不变。响应时间为结束减到达。各行是编号、到达、bank、行号。\n'+'\n'.join(' '.join(map(str,(k,*x))) for k,x in enumerate(jobs,1))+'\n按字典序最小化（最大响应时间、响应时间总和、全部结束时刻、编号排列）。输出前三项再按执行顺序追加所有编号。'
    add(f'CORE-SCH-{n:02}','JWAC 主题改编','scheduling','合成',prompt,ans,jw)
sched(1,[(0,0,1),(2,1,1),(3,0,2),(6,1,3),(8,0,1),(12,1,1),(15,0,2)])
sched(2,[(0,0,2),(0,1,1),(1,1,2),(4,0,1),(7,1,1),(8,0,1),(11,0,2),(16,1,3)])
(p/'items.json').write_text(json.dumps(items,ensure_ascii=False,indent=2)+'\n')
