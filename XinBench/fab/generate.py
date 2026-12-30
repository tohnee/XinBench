"""Deterministic XinBench fab items. Local/offline by default."""
from collections import defaultdict, Counter
from decimal import Decimal, ROUND_HALF_UP
from fractions import Fraction as Fr
from pathlib import Path
import hashlib, math, statistics, csv, json, sys
ROOT=Path(__file__).resolve().parent
items=[]
nbs='https://nbsdc.cn/general/dataDetail?id='
ids={'SEM':'687cedcd195d26269b0d2630','GAA':'6a15c38ef175604afc64c641','NAND':'694c0e15195d261fbbe14dd0','AMR':'69da701bf175606608eb24bf'}
info={k:nbs+v+'&type=1' for k,v in ids.items()}
info.update(PHM16='https://phmsociety.org/wp-content/uploads/2016/05/PHM16DataChallengeCFP.pdf',
            PHM18='https://phmsociety.org/wp-content/uploads/2018/05/PHM-Data-Challenge-2018-vFinal-v2_0.pdf',
            SMAT='https://github.com/kwoo-lee/SMAT2022/tree/6b61c7f9c38c8894f57bacc5e83d119711b6e1e6',
            SECOM='https://archive.ics.uci.edu/dataset/179/secom')
def rnd(x,d=2):
 if isinstance(x,Fr):x=Decimal(x.numerator)/Decimal(x.denominator)
 return float(Decimal(str(x)).quantize(Decimal(1).scaleb(-d),rounding=ROUND_HALF_UP))
def rows(a):return '\n'.join(' '.join(map(str,row)) for row in a)
def add(key,ix,name,quest,ans,prov,kind='合成',tol=0):
 ident=f'FAB-{key}-{ix:02d}'
 desc=('本题为独立合成案例。' if kind=='合成' else '')
 text=desc+quest.strip()+'\n仅输出一个一维 JSON 数组。字符串用双引号，不带单位，不附解释。'
 items.append(dict(id=ident,tier='P0' if key in ('SEM','GAA','NAND') else 'P1',source=name,
                   kind=kind,family='fab_'+key.lower(),prompt=text,answer=ans,tol=tol,
                   provenance=info[key]+' '+prov+(' 所有题面数值由本项目构造，未使用上游原始记录。' if kind=='合成' else '')))
# SEM: transitive duplicate groups, abstention risk and sample selection.
sem='DRAM SEM 缺陷复核'
rs=[('a','K1','h1','P'),('b','K2','h2','S'),('c','K1','h3','P'),('d','K3','h4','B'),
    ('e','K4','h2','S'),('f','K5','h6','P'),('g','K3','h7','S'),('h','K6','h4','B'),
    ('i','K5','h3','P'),('j','K7','h9','B'),('k','K8','h8','S'),('l','K2','h8','P'),
    ('m','K9','h9','B'),('n','K4','h11','B'),('o','K6','h12','P'),('p','K9','h13','S')]
adj={a:{b for b,x,y,_ in rs if x==lot or y==h} for a,lot,h,_ in rs}
clash={h for _,_,h,_ in rs if len({tag for _,_,ss,tag in rs if ss==h})>1}
hold={'f','k'}
while (temp:=set.union(hold,*(adj[z] for z in hold)))!=hold:hold=temp
kept=[(a,t) for a,_,h,t in rs if h not in clash]
test=[(a,t) for a,t in kept if a in hold]
add('SEM',1,sem,f"""DRAM 复查记录列为图号、批次、近重复组、专家缺陷类别。每行是一张图。
{rows(rs)}
在原表上将同批次或同近重复组的图连接，取传递闭包。包含 f 或 k 的整个连通分量划入盲测，其余训练。划分冻结后，凡同一近重复组内部类别冲突，该组全部剔除，不重新分组。其他同组图仍逐图计数。若盲测图号按字典序拼成一个字符串，请依序给出[剔除总图数,有效训练图数,盲测图号字符串,盲测中P数,S数,B数]。""",
 [len(rs)-len(kept),len(kept)-len(test),''.join(a for a,t in test),*[sum(t==z for _,t in test) for z in 'PSB']],
 '长鑫 SEM 公开目录只提示题材。构造 16 行带批次与近重复组的复核记录。')
rp=[('P','P',92),('P','S',83),('B','P',68),('S','S',82),('S','P',80),('B','B',88),
    ('P','P',60),('B','S',72),('P','B',87),('S','S',77),('S','B',66),('B','P',94)]
def cost(t):
 manual=sum(s<t for _,_,s in rp)
 miss=sum(y=='B' and p!='B' and s>=t for y,p,s in rp)
 false=sum(y!='B' and p=='B' and s>=t for y,p,s in rp)
 other=sum('B' not in (y,p) and y!=p and s>=t for y,p,s in rp)
 return [manual*2+miss*24+false*7+other*3,manual,t,miss,false,other]
loss,m,t,n,f,o=min(r for t0 in [60,68,73,78,81,85] if (r:=cost(t0))[1]<=5)
add('SEM',2,sem,f"""对历史 SEM 分类结果回放。三列是真值、预测、置信整数。B 是桥连，P 颗粒，S 划伤。
{rows(rp)}
仅置信度严格小于门限的图转人工，人工必对且每张成本2，最多复核5张。其余图自动判定，漏掉真实B每张成本24，误判为B成本7，P与S互错成本3，对则为0。门限备选 60、68、73、78、81、85。总成本最小优先，平局选复核量较少的，再取较小门限。给出[门限,复核量,自动漏B数,自动误报B数,自动P与S互错数,总成本]。""",[t,m,n,f,o,loss],
 '长鑫 SEM 公开目录仅启发工序。独立构造带置信度记录与损失函数。')
# SRAM margin extraction using a declared rotated-coordinate convention.
gaa='GAA SRAM 噪声裕量'
a=[[179,221,228,171],[232,261,279,250],[156,186,206,182],[191,215,212,174],[212,231,251,200],[163,196,185,150]]
b=[[180,206,212,172],[218,256,249,211],[162,192,168,154],[156,197,189,168],[206,229,250,205],[170,199,187,158]]
data=[[die,mode,*aa,*bb]for (die,mode),aa,bb in zip([(die,mode)for die in ['X','Y']for mode in 'RHW'],a,b)]
margin=[min(max(aa),max(bb)) for aa,bb in zip(a,b)]
add('GAA',1,gaa,f"""某 SRAM 宏在两颗原型裸片上测裕量。R/H/W 对应读、保持、写。左右两瓣的旋转坐标间隙已经投影为等效正方形边长，单位 mV。列为 die、模式、左瓣4个采样点、右瓣4个采样点。
{rows(data)}
每瓣独立取最大边长，模式的裕量取两瓣中较小值，不做插值。R/H/W 下限分别为 205、245、190 mV。给出[X读,X保持,X写,Y读,Y保持,Y写,全部六项中最差的有符号余量,三项均达标的裸片数]，有符号余量为本项裕量减该项下限。""",
 margin+[min(k-v for k,v in zip(margin,[205,245,190]*2)),sum(all(k>=v for k,v in zip(margin[i:i+3],[205,245,190])) for i in [0,3])],
 'GAA SRAM 目录提示三种模式。显式定义简化的离散采样模型，不代表完整蝴蝶曲线提取。')
q=[(500,80,111,48),(550,98,129,41),(600,114,137,29),(650,132,152,23),(700,138,165,11)]
def guard(i,off):return [q[i-1][1]-off,q[i-1][2],q[i+1][3]+off]
feas=[(i,off,g)for i in [1,2,3]for off in [0,8,16]for g in [guard(i,off)] if all(x>=th for x,th in zip(g,[90,125,30]))]
i,off,g=min(feas,key=lambda z:(z[0],z[1]))
add('GAA',2,gaa,f"""供电扫描表列为 VDD、读裕量 R、保持裕量 H、写裕量 W，全部为 mV。
{rows(q)}
候选标称电压限 550、600、650，实际电压可取标称及上下各50。整个宏只能选一个全局写辅助值 a，备选0、8、16。在三个电压点都按 R-a、H、W+a 校正，校正后要求每点分别至少达到90、125、30。按标称电压低优先、再按 a 小优先选方案。输出[可行的标称与辅助组合总数,选中标称,选中a,其最差R,最差H,最差W]。三个最差值分别在所有实际电压点取最小。""",[len(feas),q[i][0],off,*g],
 'GAA SRAM 场景。构造供电扫描及简化写辅助约束。')
# NAND: paired curves on incompatible sampling grids, and block-level retirement.
nand='3D NAND 阵列'
e=[(0,-540),(1,-425),(2,-312),(2,-328),(4,-122),(5,-80)]
p=[(0,1890),(1,1710),(3,1370),(3,1330),(4,1090)]
def interp(dat,t):
 means={q:Fr(sum(x for w,x in dat if w==q),sum(w==q for w,x in dat)) for q,_ in dat}
 if t in means:return means[t]
 lo=max(x for x in means if x<t);hi=min(x for x in means if x>t)
 return means[lo]+(means[hi]-means[lo])*Fr(t-lo,hi-lo)
windows=[interp(p,t)-interp(e,t) for t in range(5)]
add('NAND',1,nand,f"""125°C 保持试验。两列为 x=log10(秒)、阈值电压 mV。
擦除态 ERS
{rows(e)}
编程态 PGM
{rows(p)}
同一状态、同一 x 的重复值先算术平均。在两状态都有覆盖的 x 范围内取所有整数 x，缺点按 x 分段线性插值，禁止外推。窗口为 PGM 减 ERS。依次输出[全部窗口按 x 升序逐项展开,首个窗口严格低于1600mV的采样时间秒数,末窗口相对首窗口损失的百分数]。百分数以 0 到 100 表示，四舍五入到小数点后两位。""",
 [*[int(x)for x in windows],10**next(i for i,w in enumerate(windows) if w<1600),rnd(100*(windows[0]-windows[-1])/windows[0])],
 'NBS 3D NAND 双状态文件名提示题材，构造非同步时间轴及重复测量。')
cycles=[0,100,300,600,1000,2000]
tab={'U':[2440,1950,1580,1470,1440,1300],'V':[2220,1510,1480,1530,1490,1500],
     'W':[2290,1470,1460,1550,1420,1390],'X':[2320,1710,1430,None,1300,1250],
     'Y':[2120,1790,1500,1480,1500,1380]}
fail=[next((j for j in range(1,6) if all(a is not None and a<1500 for a in xs[j-1:j+1])),0)for xs in tab.values()]
add('NAND',2,nand,f"""5 个 NAND 块的状态窗口已按 mV 配对。列对应累积擦写次数 {' '.join(map(str,cycles))}，NA 代表缺测。
{rows([[k,*['NA' if x is None else x for x in v]]for k,v in tab.items()])}
若窗口连续两个相邻计划点均严格小于1500，则在第二个点永久退役。缺测打断连续性。未退役者按右删失处理，退役后的数据忽略。求[U,V,W,X,Y 的退役次数分别逐项列出，无退役用-1,在600次检查结束后尚未退役的块数,截至2000次每块贡献的暴露循环数之和]。暴露从0到首次退役点，未退役截至2000。""",
 [*[cycles[j]if j else -1 for j in fail],sum(not j or j>3 for j in fail),sum(cycles[j or -1]for j in fail)],
 '以耐久试验为背景独立设计退役与右删失规则。')
amr='晶圆厂 AMR 物流'
ledger=[('A','W',-5,18),('B','W',16,45),('A','W',15,30),('A','F',26,34),('A','C',4,11),
        ('B','C',35,61),('B','F',40,49),('B','W',-3,10),('A','W',32,56),('A','C',50,64),('B','W',0,6)]
tally=Counter()
for bot in 'AB':
 for m in range(60):
  state=next((s for s in 'FCW' if any(bot==b and s==k and start<=m<end for b,k,start,end in ledger)),'I')
  tally[bot,state]+=1
wt=sum(tally[b,'W']for b in 'AB');ft=sum(tally[b,'F']for b in 'AB')
add('AMR',1,amr,f"""班次 [0,60) 分钟。字段为车号、状态、开始、结束。区间左闭右开。
{rows(ledger)}
先剪裁到班次。重叠优先级为故障 F 高于充电 C 高于工作 W，同车同态重叠只计一次，无记录的时间视为空闲 I。输出[A的W,C,F,I分钟数分别列出,B的W,C,F,I分钟数分别列出,车队调整稼动率百分数]。末项是两车工作分钟合计除以(120减两车故障分钟合计)，乘100四舍五入两位。""",
 [*[tally[b,k] for b in 'AB' for k in 'WCFI'],rnd(Fr(100*wt,120-ft))],
 'AMR 项目提示状态日志结构。构造跨班次、重叠、冲突片段。')
jobs=[('J1',0,7,15,'L','T'),('J2',1,5,12,'S','L'),('J3',4,6,22,'T','S'),('J4',6,4,14,'L','S'),('J5',13,3,25,'S','T'),('J6',14,8,25,'T','L')]
dist={'S':0,'L':3,'T':8}
def dispatch(seq):
 end=0;pos='S';pending=jobs.copy();total=empty=miss=0;order=''
 while pending:
  end=max(end,min(r[1]for r in pending))
  j=min((a for a in pending if a[1]<=end),key=lambda a:(a[seq],a[0]));pending.remove(j)
  name,r,d,due,start,pos2=j;dead=abs(dist[pos]-dist[start]);empty+=dead;end+=dead+d;pos=pos2
  total+=max(0,end-due);miss+=end>due;order+=name[1:]
 return [order,empty,total,miss,end]
add('AMR',2,amr,f"""单车位于直线上 S=0，L=3，T=8，距离差的绝对值即空驶分钟。车从 S 在0时刻出发。任务列为编号、释放、载货服务分钟数、最晚完成、起站、终站。
{rows(jobs)}
每次车辆空闲只考虑已释放的任务，无任务则原地等下一次释放。先选任务，再空驶到起站，再执行给定的载货服务（包含全部载货行驶和装卸），不可抢占。到达终站即完成。分别用 FCFS（释放最早优先）与 EDD（截止最早优先），并列按编号小优先。每策略给出[按执行顺序拼接的编号数字字符串,总空驶分钟,每单正迟延分钟之和,逾期单数,最后完成时刻]。先FCFS再EDD，拼为10个元素。""",
 dispatch(1)+dispatch(3),'AMR 场景，独立单车调度算例。')
# UCI, reproducible real measurements and labels. No training, no transfer of the full underlying corpus.
facts=json.loads((ROOT/'facts.json').read_text())
s=facts['SECOM'];a=s[:16];b=s[16:]
def score(seq,t):
 t=Decimal(t); y=[(Decimal(d)<t,v==1)for _,d,_,v in seq]
 return [y.count(pair)for pair in [(True,True),(True,False),(False,True),(False,False)]]
options=[]
for t in [2935,2950,2965,2980,2995,3010]:
 tp,fp,fn,tn=score(a[:10],t)
 options.append((5*fn+fp,t))
c,t=min(options);tp,fp,fn,tn=score(a[10:],t)
credit='McCann & Johnston (2008), SECOM, UCI, DOI 10.24432/C54305, CC BY 4.0。节选公开列并按自定义规则构题。'
add('SECOM',1,'SECOM',f"""匿名工艺数据列为记录号、信号1、终检标签(-1通过、1失败)。
{rows([(j,x,y) for j,x,_,y in a])}
只用1至10号定阈值 t，若信号1严格低于 t 则预警失败，反之预测通过。t 在2935,2950,2965,2980,2995,3010中选，训练损失为漏报失败数×5加误报数，平局取较小t。冻结后在11至16号复核。把失败当正类，输出[t,训练损失,复核TP,FP,FN,TN,复核平衡错误率百分数]。平衡错误率是正负两类各自错判率的算术平均，百分数四舍五入至两位。""",
 [t,c,tp,fp,fn,tn,rnd(50*(Fr(fn,tp+fn)+Fr(fp,tn+fp)))],credit+'原始第1–16行第1列与终检。','实测')
med=statistics.median(Decimal(c) for _,_,c,_ in b[:8] if c!='NaN')
assert b[0][0]==227 and b[8][0]==235
ranking=sorted(b[8:],key=lambda z:(abs((med if z[2]=='NaN'else Decimal(z[2]))-med),int(z[2]=='NaN'),-z[0]),reverse=True)
short=ranking[:7];hit=sum(y==1 for *_,y in short)
add('SECOM',2,'SECOM',f"""按时间段冻结复核计划。列为记录号、信号73、事后终检标签(1失败，-1通过)。
{rows([(j,c,y)for j,_,c,y in b])}
仅以227–234号的非缺失值计算固定中位数 m，偶数个取中间两个的均值。对235–244号把NaN填为m。按 |信号-m| 降序复核7条，分数相同时原NaN优先，再按记录号小优先，排序不得使用标签。输出[m,按优先级依次展开7个复核记录号,命中的失败数,剩余未复核的失败数]。中位数保留精确值。""",
 [float(med),*[z[0]for z in short],hit,sum(y==1 for *_,y in b[8:])-hit],credit+'原始第227–244行第73列与终检。','实测')
# SMAT2022: small numeric parameters and local graph only; our transformation is not a simulator run.
length,v,acc,dec,gap=facts['vehicle'];edges=facts['rail']
stop=Fr(v**2,2*dec)
def ceil(x):return math.ceil(x)
capacity=(9000+gap)//(length+gap)
add('SMAT',1,'SMAT2022',f"""搬运车数据以 mm 和 s 为单位。本题把 OHTV0 的 SIZE={length} 视作车长，最高速度={v}，最大加速度={acc}，制动减速度绝对值={dec}，最小净距={gap}。一段直轨长9000，要求每辆车车身完全在轨内，不留端部余量。
静止时前后车身净距至少为最小净距。满速通过时，后车必须能在反应延迟0.18秒后用恒定最大减速度刹停，即使前车瞬间静止也需保留最小净距。动态首尾净距取满足约束的最小整数毫米。车辆由静止匀加速到最高速后立刻最大制动到静止，另算此过程最短总距离，不计反应时长。输出[静止最多车数,满速制动距离上取整,动态首尾净距,全体满速时最多车数,加速再制动总距离上取整]。""",
 [capacity,ceil(stop),ceil(stop+Fr(v*18,100)+gap),(9000+ceil(stop+Fr(v*18,100)+gap))//(length+ceil(stop+Fr(v*18,100)+gap)),ceil(stop+Fr(v**2,2*acc))],
 'SMAT2022 data set 1 HVLM / VehicleType 表 OHTV0 五项参数。直轨、单位约定与安全模型为本题自定义。','仿真')
def graph(closed=False):
 d={33:0,29:0};others=set(range(18,36))
 while any(i in d for i in others):
  u=min((i for i in others if i in d),key=lambda j:d[j]);others.remove(u)
  for x,y,speed in edges:
   if x!=u or (closed and (x,y)==(30,22)):continue
   d[y]=min(d.get(y,999),d[x]+(2 if speed==5 else 7))
 return [d.get(i,-1)for i in (23,28,32,35)]
add('SMAT',2,'SMAT2022',f"""A10 轨道局部有向图。每行为起点 终点 速度档。
{rows(edges)}
只允许沿表中有向边移动。速度5每边耗时2秒，速度1每边7秒，已计弯道损失。时刻0在33和29各停一台搬运车。对每个目的地独立询问两车中最快可达的耗时，不考虑前一个查询，不计拥堵。先算正常情况，再封闭30到22这一条边重算。目的地依次为23、28、32、35，不可达记-1。输出正常四个数后紧接封闭四个数。""",
 graph()+graph(True),'SMAT2022 data set 1 HVLM / Rail 表筛 A10 端点均在18至35之间，提取有向边和速度档。耗时、车辆与封闭情形自拟。','仿真')
# PHM: contest-inspired rule checks, no original records.
cmp='PHM 2016 CMP'
r=[('q','A',0,8,3,5),('p','A',4,6,4,5),('q','B',2,9,2,5),('p','B',2,4,3,8),('p','A',0,4,2,4),
   ('q','B',9,10,9,2),('p','B',0,2,0,3),('q','A',8,10,8,1)]
agg=defaultdict(lambda:[0,0])
for wafer,stage,lo,hi,pressure,speed in r:
 if not pressure:continue
 agg[wafer,stage][0]+=(hi-lo)*pressure*speed;agg[wafer,stage][1]+=hi-lo
rates=[Fr(x,t) for _,(x,t) in sorted(agg.items())]
add('PHM16',1,cmp,f"""CMP 记录字段依次为晶圆、步骤、本步骤起秒、止秒、压力、相对速度。记录顺序打散。
{rows(r)}
各步骤独立计时，区间左闭右开。压力为0的时段不计接触时间。瞬时去除速率按压力×相对速度，先按晶圆和步骤算接触时间加权平均。参考速率按 pA,pB,qA,qB 顺序分别为13、20、15、12。输出[四个平均速率按上述顺序展开,四组等权平均平方误差]。最终结果四舍五入两位，中间不舍入。""",
 [*[rnd(x)for x in rates],rnd(sum((x-y)**2 for x,y in zip(rates,[13,20,15,12]))/4)],
 '2016 规则中的晶圆与步骤分组及 MSE，构造时段，未复原原榜专家项。')
u=[('a',10,12,11),('b',18,15,19),('a',15,18,14),('c',24,22,19),('c',19,18,15),('a',12,15,10),('b',17,16,17),('a',20,22,22)]
def model(k):
 e=defaultdict(list)
 for row in u:e[row[0]].append((row[1]-row[k])**2)
 by={j:Fr(sum(xs),len(xs))for j,xs in e.items()}
 return [rnd(Fr(sum(map(sum,e.values())),len(u))),rnd(sum(by.values())/len(by)),rnd(max(by.values()))]
add('PHM16',2,cmp,f"""历史抛光速率复核。每行是机台、实测去除率、模型A预测、模型B预测，每行代表一个独立晶圆步骤，记录无缺失。
{rows(u)}
对每个模型分别计算全记录等权 MSE、先算各机台 MSE 再按机台等权平均、最差一台的 MSE。上线要求最差一台 MSE 不超过16。在满足条件的模型中选全记录 MSE 最低的，平局选A。输出[A的三个值,B的三个值,入选模型大写字母]，逐项展开，各MSE四舍五入两位。""",
 model(2)+model(3)+[min((model(k)[0],letter)for k,letter in [(2,'A'),(3,'B')]if model(k)[2]<=16)[1]],
 '2016 CMP 参考 MSE；机台等权与最差机台约束是新规则。')
ttf='PHM 2018 离子铣削'
faults=[('A','L',160),('A','H',315),('A','L',390),('B','L',230),('A','K',560),('B','K',395)]
qs=[('A',150),('A',160),('B',230),('A',380)]
add('PHM18',1,ttf,f"""设备故障表，列为机台、故障类型、发生时间秒。L低压、H高压、K泄漏。
{rows(faults)}
查询表列为机台、时刻秒。
{rows(qs)}
逐查询找同一机台各故障类型下一次严格晚于查询时刻的事件。若剩余时间超过180秒或不存在，标记-1。否则给出剩余秒数。按查询表行序，每行 L,H,K 顺序展开，输出12个整数。""",
 [min((z-t for m,e,z in faults if m==u and k==e and 0<z-t<=180),default=-1)for u,t in qs for k in 'LHK'],
 '三类 FlowCool 故障来自赛事设计。180秒为自定截尾。')
pairs=[[(100,200),(None,300),(200,None),(None,None),(50,0),(100,100)],[(None,100),(300,200),(0,40)]]
def pen(a,b):
 v=a if a is not None else b or 0
 return math.exp(-v/1000)*abs((a or 0)-(b or 0))
scores=[sum(pen(a,b)for a,b in q)/len(q)for q in pairs]
add('PHM18',2,ttf,f"""对两个离子铣削机台文件重算故障剩余时间误差，每个单元格以下列真值/预测表示，N代表缺失。
{rows([[label,*[f"{x if x!=None else 'N'}/{y if y!=None else 'N'}"for x,y in r]]for label,r in zip(['A','B'],pairs)])}
每格令 t 为真值，若真值缺失则用预测，均缺失则 t=0。将真值和预测各自缺失项置0，取其绝对差乘以 exp(-t/1000)。文件分是该文件所有格子（含双缺失）的代价均值。最终分是两个文件分相加。指数可用 exp(-0.05)=0.95122942、exp(-0.1)=0.90483742、exp(-0.2)=0.81873075、exp(-0.3)=0.74081822。输出[文件A分,文件B分,最终分]，中间不舍入，最后四舍五入两位。""",
 [*[rnd(x)for x in scores],rnd(sum(scores))],'PHM 2018 公布的分文件 TTF 计分公式，小型独立合成验证向量。')
if __name__=='__main__':
 assert len(items)==len({it["id"]for it in items})==16
 assert all(len(i["prompt"])<5000 and all(type(x)in(int,float,str)for x in i["answer"])for i in items)
 raw=json.dumps(items,ensure_ascii=False,indent=2,allow_nan=False)+'\n'
 if '--verify' in sys.argv: assert raw==(ROOT/'items.json').read_text(encoding='utf8')
 else:(ROOT/'items.json').write_text(raw,encoding='utf8')
 for it in items:print(it['id'],it['answer'])
