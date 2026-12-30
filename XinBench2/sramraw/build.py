"""Offline generation. Keep facts.json, items.json and diagnostic statistics away from the tested model."""
from pathlib import Path
import sys, itertools as it, collections, json
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from builders.base import rank,read,table,write,summary
from engine.grade import assess

SOURCE='https://github.com/behzadsalami/FPGA-BRAMs-Undervoltig-Study/tree/56b34b8b25097fbe9cbcf58b279a218d37e5362c'
NOTE='实测为 FPGA 片内 SRAM 的降压读回。原文件每 16 位记录的两个字节总相同。仅取首字节，按全 1 预期，每个 0 计 1 个报错，不认为重复字节是独立物理失效。按文件顺序每 1024 条记录划一个窗口。'
ENDING='只输出一维 JSON 整数数组，不附解释。'
def item(name,board,prompt,prov,**kwargs):
    return dict(id='XB2-BRAM-'+name,family='BRAM',tier='P0',kind='blind' if name.startswith('B')else'exact',
                source='Salami et al. MICRO 2018 / '+board,material='silicon_readback',tol=0,prompt=prompt,
                provenance=SOURCE+' | '+board+' | '+prov+'。仅使用实测派生量。文件的 16 位重复字节折叠一次。优化约束和效用为本题设置。',**kwargs)

def sectors(r):
    out=[[0,0]for _ in range(16)]
    for i,c in r['by_segment'].items():
        z=int(i)*16//890;out[z][0]+=c;out[z][1]+=1
    return out
def partition(k):
    # Split replay work into four contiguous lanes. Lanes are NOT interchangeable.
    data=[[i+1,*a,*b] for i,(a,b) in enumerate(zip(*map(sectors,k['calibration'][-2:])))]
    vals={}
    for x in it.combinations(range(1,16),3):
        spans=list(zip((0,*x),(*x,16)))
        if not all(2<=b-a<=6 for a,b in spans):continue
        loads=[]
        for (a,b),speed in zip(spans,[3,4,3,5]):
            f,g,h,j=map(sum,zip(*(r[1:]for r in data[a:b])))
            loads.append(2*(b-a)+(5*f+3*g+2*h+4*j+speed-1)//speed)
        vals[x]=max(loads),sum(t*t for t in loads),sum(loads)
    win=min(vals,key=lambda x:(vals[x],x));obj=vals[win]
    prompt=f"""为 KC705-B 的两次读回安排四路并行故障复核。{NOTE}
890 个窗口从 i=0 开始，区号为 1+floor(16i/890)。表中每行是区号、560 mV 报错数、560 mV 有错窗口数、550 mV 报错数、550 mV 有错窗口数。每个电压分别统计。
{table(data)}
按区号连续分成四段，依次交给 1、2、3、4 号工位，速度分别为 3、4、3、5。各段恰好覆盖 2 至 6 个整区，合起来无缝覆盖全部 16 区且不重复。对任一段，分别累加该段四列读回数据得 F、G、H、J。若该段含 n 区，工位速度为 s，耗时 T=2n+ceil((5F+3G+2H+4J)/s)。只在整段求和后向上取整。
依次最小化四路最大耗时、四路耗时平方和、四路耗时之和。仍并列，取前三段末区号 (a,b,c) 字典序最小者。输出 [合法切法总数,a,b,c,最大耗时,耗时平方和,耗时之和,前三项目标均最优的切法数]。{ENDING}"""
    return item('PIPE','KC705-B',prompt,'560、550 mV 的 16 区聚合，不涉及留出点',
                answer=[len(vals),*win,*obj,sum(v==obj for v in vals.values())])

def interleave(v):
    rows=v['calibration'][-1]['mask204']
    errors=[(r,k)for r,m in rows for k in range(8) if m>>k&1]
    vals={}
    for a,b in it.combinations(range(5),2):
        for s in (1,3):
            d=collections.Counter((r//32,((r>>a)^(r>>b)^(k*s))%4)for r,k in errors)
            vals[a,b,s]=(sum(q for q in d.values() if q>1),sum(q>1 for q in d.values()),max(d.values()))
    w=min(vals,key=lambda x:(vals[x],x)); goal=vals[w]
    prompt=f"""为重放 VC707 降压错误设计四路交织器。{NOTE}
取 560 mV 下从 0 开始的窗口 204。列出全部有错记录，每项 r/m 表示窗内记录号 r（从 0 开始）和十进制错误掩码 m。若 m 的第 k 位为 1，即该处报错，最低位 k=0，最高位 k=7。其余记录全对。
{' '.join(str(i)+'/'+str(mask) for i,mask in rows)}
每 32 条记录独立组成一条带，编号 floor(r/32)。条带内分 4 个纠错组，组号=((r>>a) XOR (r>>b) XOR (k×s)) mod 4，>> 为整数右移，XOR 为按位异或。所有条带共享同一个参数组，0≤a<b≤4，a、b 是整数，s 只能是 1 或 3。条带不同即使组号相同也分别纠错。各组有一个报错可完全修复，同时有两处及以上报错则该组整组放弃，全部错误残留。
依次最小化残留错误总数、放弃组数、任一组纠错前最多报错数。若仍并列，取 (a,b,s) 字典序最小者。请输出 [纠错前总报错数,a,b,s,残留错误总数,放弃组数,单组纠错前最大报错数,前三项目标均最优的参数组数量]。{ENDING}"""
    return item('ECC','VC707',prompt,'560 mV 窗口 204 的记录号与按位取反的首字节，未主张真实芯片采用此纠错方式',
                answer=[len(errors),*w,*goal,sum(v==goal for v in vals.values())])

def finalize(r,u,cal):
    rank(r,u)
    best=min(cal,key=lambda x:(-cal[x],x))
    r['baseline']={'method':'用可见最低电压的负荷直接代替留出负荷。并列取字典序最小解。',
                   'choice':list(best),'result':assess(r,json.dumps(best))}
    return r
def select(k):
    zones=list(map(sectors,k['calibration'][-3:]))
    rows=[[j+1,*x,*y,*z]for j,(x,y,z) in enumerate(zip(*zones))]
    prompt=f"""在同一块 KC705-B 上，降压前要决定五个重点复测区。{NOTE}
890 个窗口从 i=0 开始，区号为 1+floor(16i/890)。每行是区号，之后按 570、560、550 mV 的顺序，每个电压给出两列 F、G，依次为该区总报错数、有错窗口数。
{table(rows)}
隐藏同板 540、530 mV 的实测读回，选区后在两个电压都复测该区。随着电压下降，热点可能延续，也可能转移，个别错误可能消失。用校准数据预估即可。
从 1–16 区中恰选 5 个不同区。为保证覆盖，四个分区 1–4、5–8、9–12、13–16 各至少选一个。每个所选区在电压 v 的收益 B(v)=3×F(v)+5×G(v)。总效用是所选五区的 3×B(540)+B(530) 之和，按隐藏读回数值计。输出 5 个严格升序的区号。"""
    valid=[t for t in it.combinations(range(1,17),5) if len({(j-1)//4 for j in t})==4]
    def utility(a):
        return {t:sum(3*a[j-1][0]+5*a[j-1][1] for j in t)for t in valid}
    h1,h2=map(utility,map(sectors,k['hidden']))
    return finalize(item('B1','KC705-B',prompt,'570–550 mV 校准，540、530 mV 评分。按文件顺序划分 16 区'),
                    {t:3*h1[t]+h2[t]for t in valid},utility(zones[-1]))
def reserve(v):
    a,b,c,d,e=[r['by_segment'] for r in v['calibration'][-3:]+v['hidden']]
    top=[sorted((str(i)for i in range(2060)if i*8//2060==j),
                key=lambda i:(-c.get(i,0),-b.get(i,0),int(i)))[:4]for j in range(8)]
    lines=[' '.join([str(j+1),*['/'.join(map(str,[i,a.get(i,0),b.get(i,0),c.get(i,0)]))for i in group]])for j,group in enumerate(top)]
    prompt=f"""为 VC707 的故障重放分配 12 个重映射名额。{NOTE}
2060 个窗口从 i=0 开始，分区号为 1+floor(8i/2060)。每区仅能重映射一条固定优先队列的前若干项。队列按 560 mV 报错数降序、再按 570 mV 报错数降序、再按窗口号升序取前四项。
每行先给出区号，随后从左到右为这四项，每项用斜线分隔 窗口号/580 mV 报错数/570 mV 报错数/560 mV 报错数。
{chr(10).join(lines)}
每区名额是 0 到 4 的整数，分配 x 个名额则必须取该区队列最左的 x 项，不可跳项。八区名额合计恰为 12，任意两相邻区的名额合计不得超过 6，首尾不相邻。重映射只在题设中消除所选窗口的报错。
以同板更低电压的隐藏读回评分。每个所选窗口贡献 3×该窗在 550 mV 的报错数+该窗在 540 mV 的报错数，效用为所有所选窗口的贡献之和。局部热点可能持续或消退，校准值仅供估计。输出按区号 1 至 8 排列的八个名额数。"""
    valid=[x for x in it.product(range(5),repeat=8) if sum(x)==12 and all(i+j<=6 for i,j in zip(x,x[1:]))]
    def utility(y,z):
        vals=[[0,*it.accumulate(3*y.get(i,0)+z.get(i,0) for i in group)]for group in top]
        return {x:sum(val[n]for val,n in zip(vals,x))for x in valid}
    return finalize(item('B2','VC707',prompt,'580–560 mV 校准，550、540 mV 评分。候选队列仅由校准决定'),
                    utility(d,e),utility(c,c))
def gen():
    d=read(HERE/'facts.json');k=d['KC705-B'];v=d['VC707']
    return [partition(k),interleave(v),select(k),reserve(v)]
if __name__=='__main__':
    rows=gen();write(HERE/'items.json',rows);summary(rows)
