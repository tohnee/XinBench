"""Fixed optimum engineering decisions with a reproducible witness for every answer."""
from .base import *
from .sram import vectors
from functools import lru_cache
def nand():
    d=read(ROOT/'nand/observed.json')
    names=['Bit_Error_Map_Cl_TLC','Bit_Error_Map_Cl_TLC_1']
    arrays=[]
    for name in names:
        ar=[[0]*8 for _ in range(6)]
        for l,c in d[name]:
            if 20000<=c<44576 and 1<=l<=120:ar[(l-1)//20][(c-20000)//3072]+=1
        arrays.append(ar)
    best=None;stats=collections.Counter();eligible=0
    for s in itertools.permutations(range(1,8),5):
        if sum(min(x,8-x)for x in s)>12:continue
        q=(0,)+s;eligible+=1
        loads=[[sum(ar[i][(j+q[i])%8] for i in range(6))for j in range(8)] for ar in arrays]
        peak=max(map(max,loads))
        top=sum(sum(sorted(x,reverse=True)[:2])for x in loads)
        drift=max(abs(a-b) for a,b in zip(*loads));score=(peak,top,drift)
        stats[score]+=1
        best=min(best or (score,q,loads),(score,q,loads))
    score,q,w=best
    prompt=f"""为 YMTC 128 层 TLC 的两幅 Cl 实测错误位图设计同一张交织表。下表为按列带统计的历史错误点数，每幅 6 行 8 列，行号和列号从 0 开始。每行对应 20 层，每列带宽 3072，范围列20000到44575，层1到120。本题的均衡规则只评价聚集程度，不代表实际 ECC 纠错能力。
图甲
{table(arrays[0])}
图乙
{table(arrays[1])}
行 0 移位 s0=0。其余 5 行各选互不相同的 1..7 的整数位移，五个数的 Σmin(s,8-s) 不超过 12。每图独立计算八通道负载，通道 j 接收各行 i 的第 (j+si) mod 8 列并相加。依次最小化两图16个负载的最大值、各图最大两项之和再跨图相加、八个同号通道两图绝对差的最大值。仍平局取 (s1,...,s5) 字典序最小。只交一维 JSON 整数数组 [可行移位方案总数,s1,s2,s3,s4,s5,三项最小化目标的优胜值依序三项,同时达到此三项的方案数,优胜甲图最大负载的最小通道号,优胜乙图最大负载的最小通道号]，共12项。"""
    return dict(id='XB2-X-INTERLEAVE',kind='exact',family='3D NAND',material='embedded_experiment',tier='P0',source='ScienceDB YMTC 128L',provenance='https://doi.org/10.57760/sciencedb.space.02792 | 严强 2025 CC BY 4.0 | '+','.join(names),prompt=prompt,answer=[eligible,*q[1:],*score,stats[score],*[x.index(max(x))for x in w]],matrix=arrays,loads=w)
def sram():
    v=vectors('6t')[180:204]
    cards=[z[2]for z in v]
    # 8 clients with different SNM, speed and footprint budgets.
    req=[[180,320,700,950,750,420],[140,325,900,1250,1140,360],[165,360,690,1100,990,490],[245,370,590,1750,1880,350],[190,340,800,1600,1100,310],[155,345,775,800,650,660],[170,355,810,1400,1200,380],[235,390,690,2100,1370,415]]
    costs=[]
    for z in req:
        costs.append([sum(max(0,(100*(b-a if j<3 else a-b)+b-1)//b)for j,(a,b)in enumerate(zip(y,z)))for y in cards])
    # Assign any one design to at most one client. Determine minimum feasible peak before sum.
    def match(lim):
        dp={0:(0,(),0)};n=8
        # mask of assigned clients, store minimum sum, full indices (99 when unassigned), count
        dp={0:(0,(99,)*n,1)}
        for j in range(len(cards)):
            nxt=dict(dp)
            for mask,(cost,path,num)in dp.items():
                for i in range(n):
                    v=costs[i][j]
                    if v>lim or mask&(1<<i):continue
                    m=mask|(1<<i);p=path[:i]+(j,)+path[i+1:];c=cost+v
                    old=nxt.get(m)
                    if not old or c<old[0]:nxt[m]=(c,p,num)
                    elif old[0]==c:nxt[m]=(c,min(p,old[1]),num+old[2])
            dp=nxt
        return dp.get(255)
    vals=sorted(set(itertools.chain.from_iterable(costs)));lo=-1;hi=len(vals)-1
    while lo+1<hi:
        mid=(lo+hi)//2
        if match(vals[mid]):hi=mid
        else:lo=mid
    peak=vals[hi];total,solution,ties=match(peak)
    prompt=f"""6T SRAM 候选宏只各有一个验证名额。给八个客户端各分配一个，所用宏不能重复。以下是有效 OpenYield 仿真设计取整值。列依次为宏ID、读/保持/写噪声容限(mV)、读/写延迟(ps)、面积(千平方微米)。
{table([[i,*z]for i,z in enumerate(cards)])}
各客户端的门限依次如下，六列同序，无ID，客户端为 0..7。
{table(req)}
每对宏和客户端的代价为六项违约百分点之和。前三项各取 max(0,ceil(100*(门限-实值)/门限))，后三项各取 max(0,ceil(100*(实值-门限)/门限))。先最小化八对代价的最大值，其次最小化总和，最后按客户端顺序选择宏 ID 字典序最小的向量。只返回一维 JSON 整数数组，前8项为客户端0到7依次获配的宏ID，然后依次为最大代价、代价总和、同时达到这两个代价目标的不同分配方案数，共11项。"""
    return dict(id='XB2-X-ASSIGN',kind='exact',family='SRAM',material='simulation',tier='P1',source='OpenYield 6t',provenance=read(ROOT/'sources/hardware.json')['6t']['url'],prompt=prompt,answer=[*solution,peak,total,ties],lines=[i for i,x,y in v],costs=costs)
def sem():
    def preds(model):
        return {r['filename']:r for r in source('phase4_predictions','sem') if r['model']==model and r['variant']=='original' and r['label'] in '1346'}
    a=preds('cnn');b=preds('measurements')
    rows=[]
    for s in ('val','test'):
        # each cell: true class, confidence bin, agreement, count, wrong automatic, missed 1 or 4
        agg=collections.defaultdict(lambda:[0]*3)
        for i,r in a.items():
            if r['split']!=s:continue
            require(r['split']==b[i]['split'] and b[i]['label']==r['label'])
            mx=max(float(r['p_'+str(j)])for j in (1,2,3,4,6))
            conf=sum(mx>=x for x in (.6,.8,.95,.99,.999))
            pred=int(r['pred']);y=int(r['label']);f=agg[pred,conf,int(b[i]['pred']!=r['pred'])]
            f[0]+=1;f[1]+=y!=pred;f[2]+=y in (1,4) and y!=pred
        rows.append([[*k,*v] for k,v in sorted(agg.items())])
    def evaluate(z,params):
        *ts,extra=params
        n=e=m=0
        for p,c,d,a,b,f in z:
            if c<ts[[1,2,3,4,6].index(p)]+extra*d:n+=a
            else:e+=b;m+=f
        return n,e,m,2*n+9*e+21*m
    scores=[]
    for x in itertools.product(range(7),range(7),range(7),range(7),range(7),range(4)):
        v=evaluate(rows[0],x)
        if v[0]<=55:scores.append((v[3],v[2],v[0],sum(x),x))
    best=min(scores);x=best[-1];v=evaluate(rows[1],x)
    prompt=f"""为晶圆 SEM 分类复核设定离散门限。历史结果按专家真类 1、3、4、6 筛选，每行是 CNN 预测类 p、置信档 c、与形貌分类器是否分歧 d、该格总张数、CNN 错误数、其中真类 1 或 4 的错误数。数据来自 Carinthia-S 的外部分类结果。
验证表
{table(rows[0])}
回放表
{table(rows[1])}
为预测类 1,2,3,4,6 分配各自 0..6 的整数阈值，再给一个全局整数附加量 b=0..3；当且仅当 c < 阈值[p]+b*d 时整格人工复核，复核纠正该格全部错判。记 R 为复核张数，E 为未复核的错误总数，M 为未复核且真类1或4的错误数，代价 C=2R+9E+21M。只用验证表选参数，验证 R≤55，按 (C,M,R,六个参数之和,阈值1,阈值2,阈值3,阈值4,阈值6,b) 字典序最小。用同一参数在回放表上计算，无须重调或执行55张限制。只交一维 JSON 整数数组 [阈值1,阈值2,阈值3,阈值4,阈值6,b,验证C,验证M,验证R,回放R,回放E,回放M,回放C]。"""
    return dict(id='XB2-X-REVIEW',kind='exact',family='SEM',tier='P0',material='derived_measurements',source='Carinthia-S / Jing Shi',provenance=read(ROOT/'sources/sem.json')['phase4_predictions']['url'],prompt=prompt,answer=[*x,*best[:3],*v],tables=rows)
def hbm():
    D=collections.defaultdict(list)
    for r in source('bank_group_measurements'):
        # steady-state median of last 60 samples, integral current rounded in trace units.
        if int(r['sample_id'])>=31:D[int(r['chip_id']),r['bankgroup_0']+r['bankgroup_1']].append(round(float(r['idd'])))
    require(len(D)==216 and all(len(z)==60 for z in D.values()))
    roles=['01','02','03','12','13','23']
    a=[[int(statistics.median_low(D[i,j])) for j in roles]for i in range(36)]
    def eval_pair(t):
        # Estimate max of all six by envelope of two trimmed sensors.
        i,j,b,c=t
        r=[max(v[i]+b,v[j]+c)-max(v)for v in a]
        costs=[3*max(0,-x)+max(0,x) for x in r]
        return (max(sum(costs[q:q+6])for q in range(0,36,6)),max(costs),sum(costs),sum(x<0 for x in r)),r
    opts=[]
    for i,j in itertools.combinations(range(6),2):
        if set(roles[i])&set(roles[j]):continue
        for b,c in itertools.product(range(0,41,2),repeat=2):
            key,err=eval_pair((i,j,b,c));opts.append((key,b+c,i,j,b,c,err))
    best=min(opts);key,_,i,j,b,c,err=best
    prompt=f"""HBM 电流快筛。每行是一颗独立芯片在 01、02、03、12、13、23 六种 bank group 对下的 IDD 末60样本下中位数，列号0..5，采用原表数值单位取整。行号0..35，按顺序每连续6行为一组，共六组。组是题设划分。
{table(a)}
选两列 i<j，其 bank group 对互不重合，例如 01 与 23。偏置 b、c 各从0..40的偶数中选。每行以 max(列i+b,列j+c) 估计该行六列最大值，误差 e=估计-真值，损失为低估量乘3加高估量。依次最小化最大组内损失总和、最坏单行损失、全表总损失、低估行数、b+c、i、j、b、c。只返回一维 JSON 整数数组 [i,j,b,c,最大组内损失总和,最坏单行损失,全表总损失,低估行数,同时达到前四个损失和低估目标的方案总数,绝对误差最大的最小行号]。"""
    return dict(id='XB2-X-MONITOR',kind='exact',family='HBM',material='hardware_measurement',tier='P0',source='HBM-Power',provenance=read(ROOT/'sources/hardware.json')['bank_group_measurements']['url'],prompt=prompt,answer=[i,j,b,c,*key,sum(v[0]==key for v in opts),max(range(36),key=lambda z:abs(err[z]))],samples=a)
def gen():return [nand(),sram(),sem(),hbm()]
if __name__=='__main__':
    rows=gen();summary(rows);freeze(rows,'07-expert')
