"""Six deterministic engineering decisions on measured YMTC 128-layer NAND data."""
from pathlib import Path
from itertools import combinations
from collections import Counter
from decimal import Decimal, ROUND_HALF_UP
import json
ROOT=Path(__file__).resolve().parent
d=json.loads((ROOT/'observed.json').read_text())
source='https://doi.org/10.57760/sciencedb.space.02792 | 严强，YMTC 128 Layer 3D NAND Flash Single Event Effect Data，Science Data Bank V1，2025-05-12，CC BY 4.0。直接读取 FIG 内数值，题设判据为 XinBench 设计。'
items=[]
def table(rows):return '\n'.join(' '.join(map(str,r)) for r in rows)
def add(family,prompt,a,selector):
    assert all(type(x)==int for x in a)
    items.append(dict(id=f'XB2-NAND-{len(items)+1:02}',tier='P0',source='ScienceDB YMTC 128L',kind='实测',family=family,
                      prompt='YMTC 128 层 3D NAND 单粒子效应实测。以下分析规则由本题规定。\n'+prompt+'\n仅返回一个一维 JSON 整数数组，不附单位、解释或其他文字。',
                      answer=list(a),tol=0,provenance=source+selector))

def coverage():
    rows=[(i,d['Layer_Error_Cl_SLC'][i-1],d['Layer_Error_Cl_TLC'][i-1]) for i in range(41,69)]
    s,t=(sum(r[j] for r in rows) for j in (1,2))
    opts=[]
    for i,j in combinations(range(41,66),2):
        if not 6<=j-i<=14:continue
        x,y=(sum(r[k] for r in rows if i<=r[0]<i+4 or j<=r[0]<j+4) for k in (1,2))
        opts.append((-min(x*t,y*s),-(x*t+y*s),i,j,x,y))
    low,both,i,j,x,y=min(opts)
    add('nand_balanced_coverage',f"""Cl 辐照后的层错误位计数如下，每行依次为层号、SLC 计数、TLC 计数。无位数分母，不能将其当作误码率。
{table(rows)}
为安排切片复查，在表内选两个各含连续四层的窗口，起点为 i<j，两个窗口之间未选层数为 2 至 10，含两端。只在表内分别求 SLC 和 TLC 总计 S、T，记两窗口覆盖的相应计数之和为 x、y。首先最大化两种模式中较低的覆盖比例 min(x/S,y/T)，再最大化覆盖比例之和。比较均使用精确分数，仍相同按 (i,j) 字典序最小。依次返回 S、T、i、j、x、y、min(x*T,y*S)、满足窗口位置限制的起点对总数。""",
        [s,t,i,j,x,y,-low,len(opts)],'Layer_Error_Cl_SLC 和 TLC 的第 41–68 层。')
def pattern():
    def scale(x,n):return int((Decimal(str(x))*n).to_integral_value(rounding=ROUND_HALF_UP))
    rows=[(i+1,'TLC' if i<9 else 'SLC',a[0],scale(a[1],10**9),scale(b[1],10**7))
          for i,(a,b) in enumerate(zip(d['Data_Pattern_Cl'],d['Data_Pattern_Ta']))]
    opts=[]
    for centers in combinations(range(1,14),4):
        if centers[0]>9 or centers[-1]<10:continue
        ds=[];own=[]
        for _,m,_,x,y in rows:
            dist,j=min((max(abs(x-u),abs(y-v)),j) for j,q,_,u,v in rows if m==q and j in centers)
            ds.append(dist);own.append(j)
        opts.append((max(ds),sum(ds),centers,own,ds))
    r,s,c,o,w=min(opts)
    add('nand_pattern_panel',f"""两种离子下按写入图样测得的翻转截面，按行给出编号、模式、图样、C、T。C 和 T 为 Cl、Ta 截面（cm²/bit）分别乘 10^9 和 10^7 后四舍五入到整数，以下仅用表中整数。random 也是一个可选图样。
{table(rows)}
复测预算恰好能选 4 个代表编号，必须同时涵盖两种模式。每行只能映射到同模式代表。两行的距离为 max(|ΔC|,|ΔT|)，各行映射到距离最小的代表，等距取较小编号。先使全部 13 行映射距离的最大值最小，再使距离总和最小，最后取升序代表编号四元组字典序最小。返回 4 个升序代表编号、最大距离、距离总和、按该四元组顺序逐个代表的映射行数（含自身）、达到最大距离的最小原行编号。""",
        [*c,r,s,*(o.count(k) for k in c),w.index(r)+1],'Data_Pattern_Cl、Ta 两图的全部 13 个图样及两列截面值。')
def current():
    y=d['YMTC_Fluent_Ta'][93:187]
    runs=[];i=0
    while i<len(y):
        if y[i]>=220 and i+1<len(y) and y[i+1]>=220:
            a=i;i+=2
            while i<len(y) and not (i+2<len(y) and max(y[i:i+3])<=100):i+=1
            b=i-1;runs.append((a+94,b+94,sum(max(0,v-210) for v in y[a:b+1])));i+=3
        else:i+=1
    add('nand_current_hysteresis',f"""Ta 辐照的电流变化量 ΔI，单位 mA。以下为 1 秒间隔的实测连续采样，各行第一列为该行起始秒，后面每个数按时间顺序占一秒，末行可不足 10 点。
{table([[94+j,*y[j:j+10]] for j in range(0,len(y),10)])}
在第 94 秒前复位为关闭，连续两点均 ≥220 时触发，起点回溯到这两点的第一点。触发后直到出现连续三点均 ≤100 才关闭，事件终点为这三点之前的最后一秒，这三个低点均不计入。遇未关闭的事件按最后一秒截尾。关闭后继续扫描，不重复计数。每段的超额电荷按该段首尾均含的所有秒累加 max(ΔI−210,0)，数值单位 mC，不插值。依时间顺序返回事件数、随后每段依次的起点秒、终点秒、超额电荷三项，最后追加所有事件总持续秒数和总超额电荷。""",
        [len(runs),*(v for t in runs for v in t),sum(b-a+1 for a,b,_ in runs),sum(w for _,_,w in runs)],'YMTC_Fluent_Ta 的 94–187 s，源图纵轴标明 ΔI(A)，换算为 mA 并四舍五入。')
def clusters():
    q=sorted((l,x-22720) for l,x in d['Bit_Error_Map_Cl_TLC'] if 22720<=x<22880)
    todo=set(q);comps=[]
    while todo:
        g=[todo.pop()]
        for a,b in g:
            ne={r for r in todo if abs(r[0]-a)<=3 and abs(r[1]-b)<=2}
            todo-=ne;g.extend(ne)
        comps.append(g)
    big=max(comps,key=len); group=lambda l,c:((l-1)//16,c//32)
    def fails(skip):return sum(n>=3 for n in Counter(group(l,c) for l,c in q if c!=skip).values())
    f,k,b=min((fails(b),-sum(c==b for _,c in q),b) for _,b in q)
    add('nand_spatial_burst',f"""Cl 辐照后 TLC 图的一个完整矩形观察区。每行是一处标记点 (层号 L, 相对列 C)，实际列地址为 22720+C，区内层为 1–128，C 为 0–159。
{table(q)}
先统计聚簇。若两个点的层差绝对值 ≤3 且列差绝对值 ≤2，则连边。用无向传递闭包划分簇，孤点自成一簇。另外用题设的虚拟纠错分组 (floor((L−1)/16),floor(C/32))，同组至少 3 个标记点即超限。只允许屏蔽一列，删除该列全部点，不改变其余点分组。选择屏蔽后超限组最少的列，再选删除点最多者，仍并列取最小 C。按顺序返回原点数、原簇数、原孤点数、最大簇点数、原超限组数、所选 C、删除点数、屏蔽后的超限组数。""",
        [len(q),len(comps),sum(len(g)==1 for g in comps),len(big),fails(None),b,-k,f],'Bit_Error_Map_Cl_TLC 中列 22720–22879 的所有有限坐标，按层和列升序。')
def partition():
    a,b,p=[set(map(tuple,d['Bit_Error_Map_'+s])) for s in ('Cl_TLC','Cl_TLC_1','TLC_Before')]
    bins=[Counter((x-20000)//1024 for _,x in v) for v in (p,a,b,a&b)]
    rows=[[i,*[r[i] for r in bins]] for i in range(26)]
    w=[c+e-h+3*r for _,r,c,e,h in rows]
    plans=[]
    for cuts in combinations(range(1,26),3):
        spans=list(zip((0,)+cuts,cuts+(26,)))
        if any(not 4<=j-i<=9 for i,j in spans):continue
        jobs=[sum(w[i:j]) for i,j in spans]
        plans.append((max(jobs),sum(v*v for v in jobs),cuts,jobs))
    mx,v,z,work=min(plans)
    add('nand_map_sharding',f"""TLC 观测图按物理列从 20000 开始，每 1024 列为一带。仅取前 26 个整带，覆盖 128 层。下表每行是带号 i、照前图点数 P、两张 Cl 照后图的点数 A 和 B，以及两张照后图按 (层号,物理列) 交集的点数 H。这里只做坐标复核排班，不能据此断言相同单元被重复翻转。
{table(rows)}
每带两个照后图坐标合并去重，每个不同坐标复核成本 1。照前图单独复核，每点成本 3，独立计费。四台设备依次取互不交叠的连续带，完整覆盖 0–25，每台至少 4 带、至多 9 带。先使四台工作量的最大值最小，再使工作量平方和最小，再使第 2、3、4 台各自起始带号组成的三元组字典序最小。依次返回这三个起始带号、四台各自的工作量、达到最小最大值的分法数（仅考虑第一目标）、符合带数限制的分法总数。""",
        [*z,*work,sum(t[0]==mx for t in plans),len(plans)],'Bit_Error_Map_TLC_Before、Bit_Error_Map_Cl_TLC、Bit_Error_Map_Cl_TLC_1 取前 26 个完整的 1024 列带，以坐标集合计数。')
def simplify():
    y=d['YMTC_Fluent_Cl']
    rows=[(i,y[i-1]) for i in [*range(20,1101,40),1134]]
    opt=[(1,[20],1)];valid=0
    for j,(u,v) in enumerate(rows[1:],1):
        plans=[]
        for i,(a,b) in enumerate(rows[:j]):
            if all(2*abs((c-b)*(u-a)-(t-a)*(v-b))<=u-a for t,c in rows[i+1:j]):
                valid+=1
                cnt,path,ways=opt[i];plans.append((cnt+1,path+[u],ways))
        cnt,path,_=min(plans);opt.append((cnt,path,sum(w for k,p,w in plans if k==cnt)))
    cnt,path,ways=opt[-1]
    add('nand_trace_simplification',f"""Cl 辐照实测电流变化 ΔI 的抽样记录。每行是秒数 t 及毫安值 y，仅这些行参与检验。注意最后一个采样间隔。
{table(rows)}
需压缩遥测日志，必须保留首末点，并且只能原样保留表中点。两个相邻保留点间按真实时间线性插值，在被删记录的时刻，预测值与原值绝对误差均不得超过 0.5 mA。恰好等于上限可接受，不得预先舍入插值。称表中任意两点构成的片段“合法”，当且仅当该段之间的全部记录满足该条件，相邻点也计入。求全表合法片段总数、全程最少保留点数、达到最少点数的不同保留方案数，最后追加其中按时间序列字典序最小的方案的全部保留秒数（升序且含端点）。""",
        [valid,cnt,ways,*path],'YMTC_Fluent_Cl 从 20 至 1100 s 每 40 s 取一点，再取最后一秒，ΔI(A) 换算为毫安并四舍五入。')

coverage();pattern();current();clusters();partition();simplify()
if __name__=='__main__':
    for k in items:print(k['id'],len(k['prompt']),k['answer'])
    (ROOT/'items.json').write_text(json.dumps(items,ensure_ascii=False,indent=2)+'\n')
