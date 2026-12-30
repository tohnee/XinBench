"""Generate independent XinBench device problems from pinned CSV, log, Liberty and algorithm sources."""
import sys, csv, re, io, zipfile, json, hashlib, itertools, collections, argparse, statistics
from pathlib import Path
from datetime import datetime
from urllib.request import urlopen
from concurrent.futures import ThreadPoolExecutor
from decimal import Decimal, ROUND_HALF_UP
import xml.etree.ElementTree as ET

ROOT=Path(__file__).resolve().parent
ap=argparse.ArgumentParser()
ap.add_argument('--cache',type=Path,default=Path('/private/tmp/xin-device'))
ap.add_argument('--fetch',action='store_true')
ap.add_argument('--write',action='store_true')
args=ap.parse_args()
files=json.loads((ROOT/'sources.json').read_text())
def load(k):
    p=args.cache/k
    if args.fetch and not p.exists():
        p.parent.mkdir(parents=True,exist_ok=True)
        with urlopen(files[k]['url'],timeout=180) as resp: b=resp.read()
        if hashlib.sha256(b).hexdigest()!=files[k]['sha256']: raise ValueError(k)
        p.write_bytes(b)
    b=p.read_bytes()
    assert hashlib.sha256(b).hexdigest()==files[k]['sha256'], k
    return k,b
with ThreadPoolExecutor(4) as pool: data=dict(pool.map(load,files))

def table(k):
    b=data[k]
    if k=='fail': b=zipfile.ZipFile(io.BytesIO(b)).read('ssd_failure_tag.csv')
    return list(csv.DictReader(io.StringIO(b.decode('utf-8-sig'))))
def text(k):return data[k].decode()
def lines(rows):return '\n'.join(' '.join(map(str,r)) for r in rows)
def rnd(s,f=1):return int((Decimal(s)*f).to_integral_value(rounding=ROUND_HALF_UP))
items=[]
def add(tag,num,family,keys,note,problem,answer):
    tier,source,kind={
      'HBM':('P0','HBM-Power','实测'),'CAL':('P0','Calchas','实测'),'SSD':('P0','Alibaba FAST SSD','实测'),
      'OY':('P1','OpenYield','仿真'),'OR':('P1','OpenRAM','仿真'),
      'MB':('P1','autoMBIST','合成'),'MQ':('P1','MQSim','仿真')}[tag]
    prompt=problem+'\n仅输出一个一维 JSON 整数数组，不附解释或单位。'
    assert 0<len(prompt)<5000 and answer and all(type(v)==int for v in answer)
    items.append(dict(id='DEV-%s-%02d'%(tag,num),tier=tier,source=source,kind=kind,family=family,
                      prompt=prompt,answer=answer,tol=0,provenance=' '.join(files[k]['url'] for k in keys.split())+' '+note))
# HBM post-measurement choices
p={(int(r['chip_id']),r['test_name']):rnd(r['power_vdd_avg'],100) for r in table('ground_truth_random')}
work=['llm_rand','interleaved_rand','streaming_reads_4cyc_rand','wr_rd_turnaround_4cyc_rand']
ids=[0,4,8,12]
tab=[[p[i,k] for k in work] for i in ids]
def score(plan):
    a=[tab[i][j-1] for i,j in enumerate(plan)]
    return max(a),sum(a),plan
peak,total,order=min(map(score,itertools.permutations(range(1,5))))
add('HBM',1,'hbm_assignment','ground_truth_random','芯片 0/4/8/12 的 llm、interleaved、streaming_reads_4cyc 和 wr_rd_turnaround_4cyc 四种 rand 测量。自定静态分配。',f"""四个独立芯片各跑一种负载，每种负载恰好分配一次。提供同口径 VDD 平均功率实测表，原数值乘100后四舍五入到整数，所有目标只使用表中整数。第一列为芯片编号，后四列依次是负载1、2、3、4的功率。
{lines([[i]+r for i,r in zip(ids,tab)])}
先使四个被选功率中的最大值最小，再最小化总和，最后取负载编号序列字典序最小。返回按表中芯片顺序的四个负载编号、最大功率、总和。""",[*order,peak,total])
ids=sorted({i for i,k in p}-set(ids))[:9]
tab=[[i]+[p[i,'llama8Bshort_runner_pc0_bs%d_ctx1024_data_rand1'%bs] for bs in (1,8,32,128)] for i in ids]
d=[r[4]-r[1] for r in tab]
m=statistics.median(d)
mad=statistics.median(abs(t-m) for t in d)
flag=[r[0] for r,t in zip(tab,d) if 2*abs(t-m)>3*mad]
add('HBM',2,'hbm_batch_shift','ground_truth_random','Llama8B ctx1024，选定9颗芯片及4档 batch，同芯片配对。自定 MAD 门限。',f"""做批大小变化的异常筛查。芯片ID后四列是同上下文、同数据模式的 batch 1、8、32、128 实测平均功率，各自乘100四舍五入取整。仅使用这些整数。
{lines(tab)}
逐芯片计算 D=功率128−功率1，求全组 D 的中位数 M 和绝对偏差中位数 A=median(|D−M|)，不加比例因子。若 2|D−M|>3A 则标记。另在所有芯片中统计四档功率从左至右非递减的芯片数。返回 [M,A,非递减芯片数,标记数量,按升序逐个追加标记芯片ID]，没有标记则只返回前四项。""",[m,mad,sum(r[1:]==sorted(r[1:]) for r in tab),len(flag),*flag])
# Calchas
groups=collections.defaultdict(set)
for r in table('cal'):
    groups[tuple(r[k] for k in ('Datacenter','Server','Name','Stack','SID'))].add((int(r['Time']),r['EccType']))
G=list(groups.values())
def ev(i):
    start=min(G[i])[0]
    return sorted((t-start,k) for t,k in G[i])
ids=[5,7,10,11,20,28]
tab=[[i]+[t for t,k in ev(i) if k=='UER'] for i in ids]
res=[]
for i,*ts in tab:
    runs=[]
    for t in ts:
        if not runs or t-runs[-1][-1]>3600:runs.append([])
        runs[-1].append(t)
    res.extend(runs)
add('CAL',1,'calchas_episodes','cal','按 Datacenter/Server/Name/Stack/SID 首现从0编号，选 5,7,10,11,20,28，组内时刻类型去重，仅 UER。',f"""做现场 HBM 重复上报归并。每行第一个整数为设备组代号，其余整数为该组 UER 去重上报秒数，时钟各自从组首事件归零，禁止跨组归并。
{lines(tab)}
相邻上报间隔≤3600秒就连续归入同一事件，按相邻间隔传递合并。持续时间为组内该事件最后减首次上报。返回 [事件总数,含至少两次上报的事件数,合并掉的冗余上报数,最长事件持续秒数,所有事件持续秒数之和]。""",[len(res),sum(len(r)>1 for r in res),sum(len(r)-1 for r in res),max(r[-1]-r[0] for r in res),sum(r[-1]-r[0] for r in res)])
ids=[8,9,22,29,38,47]
tab=[];ans=[0]*8
for i in ids:
    seq=ev(i); ts=sorted({t for t,k in seq}); errs={t for t,k in seq if k=='UER'}
    tab.append([i]+[str(t)+'/'+','.join(k for q,k in seq if q==t) for t in ts])
    end=-1
    for t in ts:
        if t<=end:continue
        end=t+3600
        j=4*int(any(u<=t for u in errs))
        cand=[u for u in errs if t<u<=end]
        ans[j]+=1
        if cand:
            ans[j+1]+=1
            ans[j+3]+=int(min(cand)>=t+1800)
        elif max(ts)<end:ans[j+2]+=1
add('CAL',2,'calchas_censoring','cal','相同五元组首现编号，选 8,9,22,29,38,47，保留全部时刻类型。自定义 3600 秒窗口。',f"""现场错误回放，每行一个设备组，首列是组号，后续为相对秒数/错误类别集合。同秒多类以逗号合并。只将 UER 作为目标。
{lines(tab)}
每组从最早事件时间 t 开窗 (t,t+3600]。下一窗口从严格大于上一个右端点的第一个事件开始。只要有 t 就开窗，包括最后一个孤立事件。根据 t 及以前是否出现过 UER 分为未见组与已见组，每窗独立分组。窗内有 UER 即阳性，若无且本设备末条事件早于窗右端则删失，否则阴性。分别统计两组的 [总窗数,阳性数,删失数,首个窗内UER距t至少1800秒的阳性数]，未见在前，已见在后，拼成8个整数。""",ans)
# Alibaba SSD: anonymize topology before prompt generation.
R=table('fail')
assert len(R)==18387 and {r['failure'] for r in R}=={'1'}
def moment(r):return datetime.fromisoformat(r['failure_time'])
subset=sorted([r for r in R if r['rack_id']=='7144'],key=moment)[:22]
node={}
tab=[[int((moment(r)-moment(subset[0])).total_seconds()),node.setdefault(r['node_id'],len(node)+1)] for r in subset]
def burst(t):
    w=[n for a,n in tab if t<=a<t+20]
    return len(set(w)),len(w),-t,max(collections.Counter(w).values())
num,disks,neg_t,maxnode=max(burst(t) for t,n in tab)
add('SSD',1,'ssd_topology_burst','fail','FAST 2021 故障工单，架号7144最早22条，节点按出现顺序重编码，时钟归零。',f"""某机架故障工单节选，每行两个整数是相对秒数与节点代号。一行一块不同的故障盘，同一节点可有多块。只分析这段记录。
{lines(tab)}
从任一工单秒数 t 开始，统计半开窗 [t,t+20) 内受影响的不同节点数。先使该数最大，再使窗内故障盘数最大，仍平局取最早 t。返回 [t,不同节点数,故障盘数,该窗单一节点最大故障盘数,该窗内跨节点的无序故障盘对数]。""",[-neg_t,num,disks,maxnode,sum(a!=b for a,b in itertools.combinations([n for t,n in tab if -neg_t<=t<20-neg_t],2))])
sub=[]
for code in ['A3','B3','C1']:
    rs=[r for r in R if r['model']==code]
    for fn in [lambda r:not r['r_erase'],lambda r:r['r_erase'] and float(r['r_erase'])>0,lambda r:r['r_program'] and float(r['r_program'])>0,lambda r:r['r_program'] and r['r_erase'] and float(r['r_program'])==0 and float(r['r_erase'])==0]:
        sub.extend([r for r in rs if fn(r) and r not in sub][:2])
a=[];tab=[]
for i,code in enumerate(['A3','B3','C1'],1):
    samples=[[i,r['r_program'] or '-',r['r_erase'] or '-'] for r in sub if r['model']==code]
    tab+=samples
    available=[int(float(x)>0 or float(y)>0) for _,x,y in samples if '-' not in (x,y)]
    a+=[len(samples)-len(available),sum(available),len(available)]
add('SSD',2,'ssd_smart_missingness','fail','工单按 A3/B3/C1 分层，每型号按擦除缺失、擦除非零、编程非零、双零顺序各取最先2条未选记录，不足则全取。刻意偏采样。',f"""从故障工单偏采样的节选，每行是型号代号、原始编程失败计数、原始擦除失败计数。横线代表缺失。不可由本样本推断硬盘总体失效率。
{lines(tab)}
只在两项计数齐全的工单中，任一项大于0就标为异常，一行最多算一次。对每个型号依次返回 [排除行数,异常行数,计数齐全行数]，按型号1、2、3拼接。最后再追加两个整数，假设每个缺失项独立为任一非负数，在所有工单（含缺失行）中异常总行数的下界和上界。""",a+[sum(any(x!='-' and float(x)>0 for x in r[1:]) for r in tab),sum(any(x=='-' or float(x)>0 for x in r[1:]) for r in tab)])
# SRAM macro sizing. Ignore failed simulations entirely.
def design(k):
    out=[]
    for i,r in enumerate(table(k),1):
        if r['valid_design']=='True' and r['status']=='ok':
            out.append([i,rnd(r['raw_read_delay'],10**12),rnd(r['raw_write_delay'],10**12),rnd(r['read_snm'],1000),rnd(r['area_um2'])])
    return out[:16]
tab=design('6t')
valid=[r for r in tab if r[3]>=135 and r[1]<=770 and r[2]<=610]
front=[r for r in valid if not any(a<=r[4] and rd<=r[1] and (a<r[4] or rd<r[1]) for _,rd,wr,sn,a in valid)]
add('OY',1,'sram_pareto','6t','train_6t.csv 前16个状态ok且valid_design为真的仿真点，编号为从1计数的文件数据行。',f"""SRAM 6T 仿真候选，列为编号、读延迟ps、写延迟ps、读噪声容限mV、宏面积μm²。均已四舍五入，只用表中整数。
{lines(tab)}
要求读延迟≤770、写延迟≤610、读噪声容限≥135。仅在满足要求的方案中比较读延迟与面积，二者都不大于另一方案且至少一项更小时才支配它。返回 [可行数,非支配数,按编号递增逐个追加所有非支配编号]。""",[len(valid),len(front),*[r[0] for r in front]])
tab=design('10t')
pairs=[]
for r,s in itertools.permutations(tab,2):
    i,x,y,n,a=r;j,u,v,m,b=s
    if n>=240 and m>=250 and a+b<=1790000:
        pairs.append((max(4*x+y,u+4*v),4*x+y+u+4*v,a+b,i,j))
score,total,area,i,j=min(pairs)
add('OY',2,'sram_two_banks','10t','train_10t.csv 前16个状态ok且valid_design为真的仿真点，两组约束为新设。',f"""SRAM 10T，列为编号、读延迟ps、写延迟ps、读噪声容限mV、宏面积μm²。只使用取整后的表。
{lines(tab)}
为读密集模块A和写密集模块B分配不同编号，面积和≤1790000，噪声容限A≥240且B≥250。A的服务时间为4读加1写，B为1读加4写，各自串行，两模块并行。按下列优先级最小化：两者较慢的服务时间、两者时间和、总面积、A编号、B编号。返回 [A编号,B编号,较慢时间,时间和,总面积,可行有序对数量]。""",[i,j,score,total,area,len(pairs)])
# Golden FreePDK45 Liberty, extract submatrix and solve at synthetic operating points.
def libtable(name,which=0):
    vals=re.findall(r'\b'+name+r'\([^)]*\)\s*\{\s*values\((.*?)\);',text('lib'),re.S)[which]
    return [[rnd(x.strip(),1000) for x in row.split(',')] for row in re.findall('"([^"]+)"',vals)]
tab=libtable('cell_rise')
def interp(i,j,a,b):
    return (tab[i][j]*(4-a)*(4-b)+tab[i+1][j]*a*(4-b)+tab[i][j+1]*(4-a)*b+tab[i+1][j+1]*a*b)
jobs=[[0,0,1,3,234],[1,0,3,1,236],[0,1,2,3,236],[1,1,3,2,240],[1,1,1,3,239]]
slack=[16*(budget-5)-interp(i,j,a,b) for i,j,a,b,budget in jobs]
add('OR',1,'sram_liberty_lookup','lib','OpenRAM FreePDK45 2x16 TT 1V 25°C 非 analytical golden Liberty 第一张 cell_rise，插值点和预算为自建。',f"""宏读出 cell_rise 表，行按输入转换时间递增，列按输出电容递增，均从0编号。单元为 ps。
{lines(tab)}
工作点按 i j a b 时延预算ps 列示，(i,j) 是插值矩形左上，沿行号增加方向走一格的 a/4，沿列号增加方向走一格的 b/4。按双线性插值求每点时延。
{lines(jobs)}
额外固定代价5 ps。裕量=预算−插值时延−5。不做中途舍入，返回五点裕量各乘16的整数（按工作点顺序），最后追加使所有点裕量非负所需统一追加预算的最小非负整 ps 数。""",slack+[max(0,(-min(slack)+15)//16)])
arrays=[libtable(name,i)[0] for i in (0,1) for name in ('rise_constraint','fall_constraint')]
cases=[[1,0,38,6],[1,2,49,19],[0,1,34,-4],[0,0,30,-5],[1,1,40,-1]]
bounds=[(arrays[1-r][c]-before,after-arrays[3-r][c]) for r,c,before,after in cases]
f=lambda x:[min(x-lo,hi-x) for lo,hi in bounds]
x=min(range(-15,16),key=lambda x:(-min(f(x)),abs(x),x))
add('OR',2,'sram_clock_skew','lib','OpenRAM 同一 Liberty 首个 setup_rising、hold_rising 约束表的第一行，带符号保持时间。自建观测。',f"""SRAM 输入时序筛查，固定参考时钟转换时间，三列是数据转换档位0、1、2。四行依次为数据上升建立、下降建立、上升保持、下降保持要求，均为ps，负值保留。
{lines(arrays)}
下面每行是数据方向(1升0降)、档位、相对理想时钟的建立可用时间B、保持可用时间H，单位ps。
{lines(cases)}
统一把捕获时钟推迟 x ps，x 为−15至15间整数。建立裕量=B+x−建立要求，保持裕量=H−x−保持要求。最大化全部裕量中的最小值，平局取绝对值小的x，再平局取x小者。返回 [x,最小裕量,严格负裕量的工作点数,按表顺序逐个追加各点两种裕量的较小值]。""",[x,min(f(x)),sum(t<0 for t in f(x)),*f(x)])
# Reuse unmodified BIRA and data classes after verifying their pinned source hashes.
import types, importlib.util, importlib.machinery
pkg=types.ModuleType('xin_bira'); pkg.__path__=[];sys.modules[pkg.__name__]=pkg
def module(alias,key):
    name=pkg.__name__+'.'+alias
    loader=importlib.machinery.SourceFileLoader(name,str(args.cache/key))
    spec=importlib.util.spec_from_loader(name,loader)
    mod=importlib.util.module_from_spec(spec); sys.modules[name]=mod
    exec(compile(data[key],str(args.cache/key),'exec'),mod.__dict__)
    return mod
bt=module('types','btypes');bira=module('bira','bira')
cells={(0,3),(1,2),(1,4),(1,6),(2,3),(3,2),(4,2),(4,5),(4,7),(5,3),(6,2),(6,3)}
geo=bt.SpareGeometry(8,8,2,2)
sol=bira.analyze(cells,geo)
assert isinstance(sol,bt.RepairSolution) and not bira.verify_solution(cells,geo,sol)
winners=[list(rr+cc) for rr in itertools.combinations(range(8),2) for cc in itertools.combinations(range(8),2) if all(i in rr or j in cc for i,j in cells)]
assert winners==[sorted(sol.row_map)+sorted(sol.col_map)]
pairs=[(2,2),(1,3),(3,1),(0,4),(4,0),(4,1)]
ok=[]
for r,c in pairs:
    g=bt.SpareGeometry(8,8,r,c);z=bira.analyze(cells,g)
    ok.append(int(isinstance(z,bt.RepairSolution)))
    if ok[-1]:assert not bira.verify_solution(cells,g,z)
add('MB',1,'sram_bira_exact','bira btypes','autoMBIST 原始 analyze 与 verify_solution 交叉核查，自建8×8失效图，独立枚举验证首个解唯一。',f"""8×8 SRAM 故障表，每行是故障行号和位列号。每条行备件覆盖一整行，每条列备件覆盖一整列，备件完好。各地址一行，无折叠。
{lines(sorted(cells))}
先求恰用2行和2列备件覆盖全部故障的唯一解。然后对六个独立预算(行上限,列上限)判断能否完全修复，能记1，否则0，预算依次为 (2,2),(1,3),(3,1),(0,4),(4,0),(4,1)。返回 [两行号升序展开,两列号升序展开,六个可修复标记依次展开]，一共10个整数。""",winners[0]+ok)
march=[x.split() for x in text('march').splitlines() if x.strip() and not x.startswith('#')]
A=[0]*5;log=[];count=0
for direct,*ops in march:
    for a in (range(4,-1,-1) if direct=='down' else range(5)):
        for op in ops:
            count+=1;v=int(op[1])
            if op[0]=='r':
                if A[a]!=v:log.append((count,a))
            else:
                old=A[a]
                A[a]=0 if a==3 else v
                if a==1 and old==0 and v==1:A[4]^=1
add('MB',2,'sram_march_diagnosis','march','解析项目 march_c.alg 的6个元素，五个地址和两种注入故障由 XinBench 独立定义，非 RTL。',f"""一位宽、地址0到4的存储器初态全0。依次运行以下 March C- 元素，每一行完整遍历一次地址。up 与 either 都按升序，down 按降序，在同一个地址执行完该行所有操作再移动。w 表示写入，r 表示读并与后面的数字比较。每个单独的读或写占一步，全程从1连续编号。
{lines(march)}
地址3固定为0。每当地址1实际从0写成1，地址4立即翻转一次。无其它故障，读不改变数据，出错继续。返回 [总操作步数,读失败次数,按发生顺序逐项追加每次失败的步号和地址]，例如两次失败需返回6个整数。""",[count,len(log),*itertools.chain.from_iterable(log)])
# Trace slices: derived arithmetic models, no hardware IO and no claims of native MQSim execution.
cfg=ET.fromstring(data['cfg'])
page=int(cfg.findtext('.//Page_Capacity'))//512
tr=[list(map(int,s.split())) for s in text('tr').splitlines() if s.strip()]
assert page==16
tab=[[addr%page,n,op] for t,dev,addr,n,op in tr[29:42]]
reads=programs=sectors=partial=0
for offset,n,op in tab:
    touches=(offset+n+page-1)//page
    full=max(0,(offset+n)//page-int(offset>0))
    if op: reads+=touches
    else:
        programs+=touches;sectors+=n;partial+=touches-full
add('MQ',1,'ssd_page_split','tr cfg','MQSim 自带 tpcc-small.trace 第30至42条，起始扇区对页取余。页大小来自 ssdconfig.xml。独立页级成本模型。',f"""离线分析 SSD 访问，页长16个扇区。每行是起始页内偏移(从0开始)、扇区数、方向(0写1读)。请求连续跨页，逐行独立处理，不做缓存、跨请求合并或垃圾回收。
{lines(tab)}
读请求触及每页计一次物理页读。写请求触及每页计一次整页编程，其中未覆盖整页的每页另需一次先读后改。返回 [读请求产生的物理页读数,写请求引起的额外页读数,编程页数,主机写入扇区总数,编程扇区总数减主机写入扇区数]。""",[reads,partial,programs,sectors,page*programs-sectors])
rd,wr=[int(cfg.findtext('.//Page_'+s+'_Latency_LSB'))//1000 for s in ('Read','Program')]
tab=[[i,(t-tr[48][0])//1000,op] for i,(t,dev,addr,n,op) in enumerate(tr[48:58],1)]
def simulate(prio):
    queue=list(tab);now=0;lat=[];order=[]
    while queue:
        now=max(now,queue[0][1])
        i,t,o=min((x for x in queue if x[1]<=now),key=lambda x:(-prio*x[2],x[0]))
        queue.remove([i,t,o]);order.append(i)
        now+=rd if o else wr
        lat.append([o,now-t])
    return [sum(y for o,y in lat if o),max(y for o,y in lat if not o),now],order
a,_=simulate(0);b,order=simulate(1)
add('MQ',2,'ssd_queue_policy','tr cfg','tpcc-small.trace 第49至58条，时间除1000并归零。使用原配置LSB读写延迟，在自建单队列中将每条请求视为一个服务单元。',f"""离线比较单通道调度。每行是编号、到达时刻μs、类型(1读0写)。抽象为每请求仅一次固定服务，读{rd}μs，写{wr}μs。初态空闲，服务不可抢占。
{lines(tab)}
完成时先接收同刻到达的请求再调度。队列非空不能空等，空队列跳到下一次到达。策略A严格先到先服务，策略B优先选所有已到达读请求中最早者，否则选最早写请求。到达同时按编号小者优先。响应时间=完成时刻−到达时刻。先按A、再按B各写 [读请求响应时间总和,写请求最大响应时间,全体完成时刻]，最后追加B的全部服务编号序列。""",a+b+order)
assert len(set(r['id'] for r in items))==len(items)
dest=ROOT/'items.json'
for item in items: print(item['id'],item['answer'])
if args.write:dest.write_text(json.dumps(items,ensure_ascii=False,indent=2)+'\n')
else:assert json.loads(dest.read_text())==items
