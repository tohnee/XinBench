"""Optional discrimination study, registered separately after the short-answer track.
Every optimum is accompanied by an auditable search count or independent replay."""
import csv,hashlib,io,json,sys,itertools,collections
from pathlib import Path
from decimal import Decimal
from functools import lru_cache
P=Path(__file__).resolve().parent
cases=[]; proofs={}
def add(tag,tier,source,kind,prompt,answer,prov,proof):
    i='EXT-'+tag
    cases.append(dict(id=i,tier=tier,kind=kind,source=source,family='extension_'+tag,provenance=prov,prompt=prompt+'\n只输出一个一维 JSON 整数数组，不附解释或单位。',answer=list(answer),tol=0))
    proofs[i]=proof
def table(rows):return '\n'.join(' '.join(map(str,r)) for r in rows)
def optimum(stream):
    a=b=None;n=0
    for item in stream:
        n+=1
        if a is None or item<a:b=a;a=item
        elif b is None or item<b:b=item
    return a,dict(candidates=n,runner_up=b)
keys=json.loads((P.parent/'device/sources.json').read_text())
f='ground_truth_random'
raw=(Path(sys.argv[1] if len(sys.argv)>1 else '/private/tmp/xin-device')/f).read_bytes()
assert hashlib.sha256(raw).hexdigest()==keys[f]['sha256']
measure={(int(r['chip_id']),r['test_name']):int(Decimal(r['power_vdd_avg'])*100) for r in csv.DictReader(io.StringIO(raw.decode()))}
names=['llm_rand','llm_zeros','interleaved_rand','streaming_all_banks_4cyc_rand','streaming_reads_4cyc_rand','wr_rd_turnaround_4cyc_rand','ws_bg0_bg2_rand','ws_bg0_bg2_zeros']
ids=[2,6,10,14,16,18,20,24]
A=[[measure[i,k] for k in names] for i in ids]
def assign(o):
    x=[row[col-1] for row,col in zip(A,o)]
    return (max(a+b for a,b in zip(x,x[1:]+x[:1])),max(x),sum(x),*o)
best,proof=optimum(map(assign,itertools.permutations(range(1,9))))
assert sorted(best[3:])==list(range(1,9))
add('HBM','P0','HBM-Power','实测','八个芯片按表中行序围成一圈，第8行与第1行也相邻。每行八个整数为该芯片独立运行负载1至8的实测功率刻度。每颗恰选一项，负载不得重复。对每对相邻芯片计算二者被选功率之和，最大者为热约束代理量。\n'+table(A)+'\n依次最小化热约束代理量、单芯片最大被选功率、总功率、按行排列的负载编号序列（字典序）。依次输出上述三个数，再逐项追加八个负载编号。',best,dict(sha=keys[f]['sha256'],ids=ids,columns=names,scale=100,url=keys[f]['url']),proof)
# Repair residues in 4-codeword groups, exhaustive search.
faults=[[0,1,4,6,9],[1,3,5,6,10],[2,7,8],[0,1,5,7,10],[4,5,7,8,9],[1,3,6,11],[0,3,8,9],[1,2,7,8,9],[0,1,6,7,10],[0,2,3,5,9],[1,4,8,10,11],[0,3,5,7,9]]
def repair(rc):
    rr,cc=rc
    rem=[len(set(cols)-set(cc)) if r not in rr else 0 for r,cols in enumerate(faults)]
    return (sum(x>2 for x in rem),sum(max(0,x-2) for x in rem),sum(rem),*rr,*cc)
best,proof=optimum(map(repair,itertools.product(itertools.combinations(range(12),3),itertools.combinations(range(12),3))))
add('SRAM','P1','SRAM 冗余修复','合成','每行首项是 SRAM 行号，其余是该行所有故障列号。必须选3条不同的行和3条不同的列进行整行整列替换。任一替换覆盖的故障全部消除，新备件均正常。每个原行各为独立纠错单元，可以容忍最多2个未消除故障。\n'+table([[i,*r] for i,r in enumerate(faults)])+'\n按字典序最小化并输出 [超出容限的行数,各行超出2的部分之和,全部剩余故障数,三个行号升序展开,三个列号升序展开]。',best,'XinBench 独立合成，行内纠错约束不属于 autoMBIST 原规则',proof)
# Discrete read retry calibration with adjacent-state misclassification.
states=[[0,0,0,0,0,0,0,3,6,15,24,48,74,98,105,66,30,19,8,3,1,0,0,0,0,0,0,0],[0,0,0,0,0,0,0,0,0,1,3,6,10,21,39,58,79,94,87,68,36,17,8,3,1,0,0,0]]
rows=[states[0][10:]+[0]*10,states[1][8:]+[0]*8,states[0],states[1]]
rows=[[x+(1 if (i*3+j)%17==0 else 0) for j,x in enumerate(r)] for i,r in enumerate(rows)]
def sense(q):
    a,b,c=q;err=[]
    for delta in [-2,0,1]:
        counts=[0,0]
        for i,r in enumerate(rows):
            for j,n in enumerate(r):
                h=sum(j>=k+delta for k in q);bits=[0,1,3,2]
                mask=bits[h]^bits[i]
                counts[0]+=n*(mask>>1);counts[1]+=n*(mask&1)
        err.append(counts)
    return (max(map(max,err)),sum(map(sum,err)),*q,*sum(err,[]))
best,proof=optimum(sense(x)for x in itertools.combinations(range(1,27),3) if min(x[1]-x[0],x[2]-x[1])>=2)
add('NAND','P0','3D NAND 阈值校准','合成','如下四行依次给出真值为 00、01、11、10 的单元在离散阈值 j=0..27 的计数。\n'+table(rows)+'\n选三个整数读参考 1≤a<b<c≤26，相邻差至少2。三种实际偏移 d 为 -2、0、1，将三个参考都加 d，不裁剪。对 j 数出偏移后小于等于 j 的参考数为0、1、2、3时分别读作00、01、11、10。每个偏移分别统计左、右位的误读单元数。最小化六个数的最大值，其次最小化六数之和，最后取 (a,b,c) 字典序最小。输出最大值、六数之和、a、b、c，再按给定 d 顺序逐对追加左右误读数。',best,'独立合成直方图，不对应任何厂商器件或实测电压',proof)
# DRAM offline scheduling, exact subset DP with explicit row and bus state.
jobs=[(0,0,2,0,11),(0,1,0,1,14),(2,0,3,0,16),(5,1,1,0,17),(6,0,2,1,28),(9,1,0,0,31),(11,0,3,1,27),(13,1,1,1,32),(15,0,2,0,35),(17,1,0,1,39)]
def schedule(jobs):
    @lru_cache(None)
    def dp(mask,t,r0,r1,last):
        if not mask:return 0,0,t
        candidates=[]
        for i,(release,bank,row,write,due) in enumerate(jobs):
            if mask>>i&1:
                old=[r0,r1];s=max(t,release)
                e=s+(5 if old[bank]<0 else 2 if old[bank]==row else 7)+int(last!=-1 and last!=write)*2
                old[bank]=row
                misses,lateness,tail,*order=dp(mask^(1<<i),e,*old,write)
                candidates.append((misses+(e>due),lateness+max(0,e-due),tail,i+1,*order))
        return min(candidates)
    ans=dp((1<<len(jobs))-1,0,-1,-1,-1)
    return ans,dict(states=dp.cache_info().currsize)
best,proof=schedule(jobs)
add('DRAM','P0','DRAM 调度','合成','单服务单元允许重排。每行是编号、到达、bank、行、方向、截止时间。按选定排列串行处理，每次立即从上项结束时间和本项到达时间的较大者开始。两个 bank 各自初始无开行，操作仅改变本 bank 的开行。无开行、行命中、行冲突的耗时依次是5、2、7。若非首项且方向与上项不同，在耗时中再加2，空闲不免。结束恰在截止时算准时。\n'+table([[i+1,*x]for i,x in enumerate(jobs)])+'\n按字典序最小化并输出 [超期数,各单超期时间正部之和,全部完成时刻,按执行顺序追加10个编号]。',best,'独立调度问题，以状态压缩动态规划求解',proof)
jobs=[(0,0,2,13),(0,1,1,15),(2,0,1,20),(4,1,2,18),(5,2,1,20),(7,0,2,29),(8,2,1,23),(10,1,1,31),(13,2,2,35)]
def oven():
    # canonical batches, capacity 3. Start ASAP given the chosen order.
    @lru_cache(None)
    def dp(mask,t,last):
        if not mask:return 0,0,t,0
        ans=[]
        for i,(r,kind,w,due) in enumerate(jobs):
            if mask>>i&1:
                for j in [-1]+[j for j in range(i+1,len(jobs)) if mask>>j&1 and jobs[j][1]==kind and w+jobs[j][2]<=3]:
                    batch=[i] if j<0 else [i,j]
                    end=max(t,*[jobs[z][0] for z in batch])+[5,7,6][kind]+(3 if last!=-1 and last!=kind else 0)
                    n,l,finish,m,*seq=dp(mask^sum(1<<z for z in batch),end,kind)
                    delay=[max(0,end-jobs[z][3]) for z in batch]
                    ans.append((n+sum(x>0 for x in delay),l+sum(delay),finish,m+1,10*(i+1)+j+1,*seq))
        return min(ans)
    ans=dp((1<<len(jobs))-1,0,-1);return ans,dict(states=dp.cache_info().currsize)
best,proof=oven()
add('FAB','P1','晶圆厂批调度','合成','单炉串行，同配方可拼炉，每炉1或2批，总重量不超过3，每批恰好加工一次。行是批号、到达、配方、重量、截止时间。炉开始为上炉完成和本炉最晚到达的较大者，初态时间0。配方0、1、2分别耗时5、7、6；非首炉切换配方再加3，不能提前换型。同炉同时完成。\n'.replace('；','，')+table([[i+1,*x] for i,x in enumerate(jobs)])+'\n单批 i 编码为 10i，双批 i<j 编码为 10i+j。按字典序最小化并输出 [逾期批数,各批逾期时间正部之和,最终完成时刻,炉次数,按加工顺序追加各炉编码]。按批计算逾期，恰好按时不罚。',best,'独立合成生产决策，非 SMAT2022 官方场景',proof)
# Block reclamation. Each step uses one candidate; future epochs only depend on the chosen block.
wear=[97,91,98,93,94,92,97,96]
blocks=[[8,10,6,12],[10,8,9,6],[4,7,5,4],[6,9,7,10],[12,4,9,8],[11,7,11,5],[5,6,8,7],[8,4,7,9]]
needs=[7,11,8,10]
def gc(o):
    after=wear.copy();copied=[];pref=0
    for step,b in enumerate(o):
        c=blocks[b][step];copied.append(c);pref+=16-c-needs[step];after[b]+=1
        if pref<0:return None
    return (max(after),sum(copied),max(copied),sum(x*x for x in after),*o)
best,proof=optimum(y for o in itertools.permutations(range(8),4) if (y:=gc(o)) is not None)
add('SSD','P1','SSD 回收决策','合成','每个块16页。四期各回收一个此前从未选过的块。行中为块编号、初始擦除计数、该块若在第1/2/3/4期被选时的有效页数（互相独立的预测）。回收时搬迁其全部有效页、擦除计数加1，净新增空闲页等于16减当期搬迁页数。有独立搬迁缓冲区。初始可用页0，四期净需求依次为7、11、8、10页。每期回收后再扣本期需求，余额不得负且结转。\n'+table([[i,w,*x] for i,(w,x) in enumerate(zip(wear,blocks))])+'\n按字典序最小化并输出 [最终全体最大擦除计数,总搬迁页数,单期最大搬迁页数,最终八个计数的平方和,按期次追加四个块编号]。',best,'独立合成离线规划，不宣称等同 MQSim',proof)

for name,obj in [('items',cases),('proofs',proofs)]:
    text=json.dumps(obj,ensure_ascii=False,indent=2)+'\n'
    out=P/(name+'.json')
    if out.exists() and (P.parent/"data/06-extra/lock.json").exists():assert out.read_text()==text
    else:out.write_text(text)
for r in cases:print(r['id'],r['answer'],proofs[r['id']])
