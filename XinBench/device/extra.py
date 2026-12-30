"""Deterministic scoring from saved tool outputs. Run after tools_replay.py."""
import argparse,json,gzip,hashlib,xml.etree.ElementTree as ET
from pathlib import Path
root=Path(__file__).resolve().parent
ap=argparse.ArgumentParser()
ap.add_argument('--write',action='store_true')
ap.add_argument('--evidence',type=Path,default=root/'evidence')
args=ap.parse_args()
ev=args.evidence
load=lambda k:json.loads((ev/(k+'.json')).read_text())
records=[]
def add(code,name,family,problem,answer,note):
    assert all(type(a)==int for a in answer) and len(problem)<4900
    records.append(dict(id='DEV-'+code+'-03',tier='P1',source=name,kind='仿真',family=family,prompt=problem+'\n仅返回一维 JSON 整数数组，不写单位或解释。',answer=answer,tol=0,provenance=note))
def lines(tab):return '\n'.join(' '.join(map(str,t)) for t in tab)
r=load('openram')['measurements']
assert len(r)==21 and all(x['ok'] for x in r)
tab=[]
for width in range(95,216,20):
    row=[width]
    for mode in ['nom','ss','ff']:
        d,=[x for x in r if x['corner']==mode and x['width_nm']==width]
        row.extend([round(d['disturb']*1000),round(d['write_delay']*1e13)])
    tab.append(row)
scores=[]
for i in range(1,6):
    cases=tab[i-1:i+2];d=max(max(t[1::2]) for t in cases);w=max(max(t[2::2]) for t in cases)
    if d<=200 and w<=240:scores.append((min(200-d,240-w),-tab[i][0],d,w))
s,neg,d,w=max(scores)
add('OR','OpenRAM','sram_ngspice_robust',f"""一款6T单元的两个访问管取相同宽度。以下为 ngspice 仿真取整值，左列宽度nm，之后按典型、慢、快三角各列一对 [读期间低节点最高电压mV,写入延迟0.1ps单位]。所有点均已通过读后与写后逻辑检查。
{lines(tab)}
标称宽度只能取115、135、155、175、195之一。每个标称值都必须覆盖实际宽度为标称−20、标称、标称+20这三种情形及全部三个角。D 和 W 分别是该候选九种条件下的最大电压与最大延迟。硬门限 D≤200 且 W≤240。仅按表内整数计算，余量分数为 min(200−D,240−W)。最大化分数，同分取较窄标称值。返回 [可行标称值个数,最佳标称宽度,该宽度的D,W,分数]。""",[len(scores),-neg,d,w,s],'https://github.com/VLSIDA/OpenRAM/tree/2f7b3866418ac1ce17ad959207a1489033d8c577/technology/freepdk45 原 cell_1rw 和 PTM 器件模型，ngspice-47 自建激励与访问管宽度变体，共21点。未做版图验证。')
oy=load('openyield')
tab=[[i,k,l,n,a] for i,(_,k,l,n,a) in enumerate(oy['oy03_points'],1)]
f=[r for r in tab if r[2]<=1000 and r[3]>=140]
front=[r for r in f if not any(l<=r[2] and n>=r[3] and a<=r[4] and [l,n,a]!=r[2:] for _,_,l,n,a in f)]
def cost(x):return (x[2]+x[4]-3*x[3],x[0])
winner=min(front,key=cost)
assert [r[0] for r in front]==oy['oy03_front'] and oy['oy03_winner']==winner[0]
add('OY','OpenYield','sram_cross_topology',f"""比较两类候选。各列为全局编号、类型(1为6T、2为10T)、读写最大延迟L(ps)、读写保持三种静态噪声容限中的最小值S(mV)、宏面积A(千μm²)。只按表中整数计算。
{lines(tab)}
两类合并比较。硬门限 L≤1000 且 S≥140。只考虑可行点，若有另一点L和A都不大于本点、S不小于本点，且至少一项严格占优，则本点被支配。取全部非支配点，再将 L+A−3S 最小者作为投产前仿真复查候选，同分取编号小者。返回 [可行数,非支配6T数,非支配10T数,最优编号,最小分数,按编号升序逐个追加全部可行但被支配点的编号]。""",[len(f),sum(r[1]==1 for r in front),sum(r[1]==2 for r in front),winner[0],cost(winner)[0],*[r[0] for r in f if r not in front]],'https://github.com/ShenShan123/OpenYield/tree/05f34cdb6840a72201be6339323ebac77c876b2d/size_optimization/openyield_v2 两个训练表按 valid_design 且 status=ok 筛选后，各取第21至28条。调用原 feasible_mask 与 pareto_front_from_evaluations，自设门限和代价。')
mq=load('mqsim');tab=[]
for i in range(6):
    a,b=mq['records'][2*i:2*i+2]
    assert a[:2]==b[:2] and a[2]=='tpcc' and b[2]=='wsrch'
    for row in (a,b):
        raw=gzip.decompress((ev/f'mq-{i+1}-{row[2]}.xml.gz').read_bytes())
        assert row[-1]==0 and row[-2]==hashlib.sha256(raw).hexdigest()
        xml=ET.fromstring(raw)
        assert row[3:6]==[int(xml.findtext('.//'+f)) for f in ['Request_Count','End_to_End_Request_Delay','Max_End_to_End_Request_Delay']]
    tab.append([i+1,*a[:2],*a[4:6],*b[4:6]])
possible=[]
for i,n,r,t,tm,q,qm in tab:
    c=100*n+r
    if c<=750 and tm<=40000 and qm<=2300:possible.append((max(3*t,110*q),c,i))
best,costmin,idx=min(possible)
add('MQ','MQSim','ssd_native_policy',f"""离线 NVMe SSD 仿真，同一配置独立回放两条固定轨迹。列为编号、PCIe通道数N、闪存通道传输速率参数R、交易轨迹平均端到端延迟T、交易最大延迟、检索轨迹平均端到端延迟Q、检索最大延迟，四项延迟均为μs。所有行均已完成相同数量的请求。
{lines(tab)}
成本点数C=100N+R，限制C≤750，交易最大延迟≤40000，检索最大延迟≤2300。在所有可行方案里最小化最坏加权延迟 max(3T,110Q)，再以较低成本、较小编号破平。只用表内整数。返回 [可行方案数,最优编号,最小最坏加权延迟,该方案成本,次优可行方案的最坏加权延迟减最优值]。""",[len(possible),idx,best,costmin,sorted(possible)[1][0]-best],'https://github.com/CMU-SAFARI/MQSim/tree/51f0f2d3fed92d88ef4a0fa61a38024b07bf9d16 原自带 tpcc-small、wsrch-small 全轨迹，6配置各跑2条。128块/平面，缓存关闭，单场景结果导出后退出适配，未改仿真逻辑。')
for r in records:print(r['id'],r['answer'])
p=root/'extra.json'
if args.write:p.write_text(json.dumps(records,ensure_ascii=False,indent=2)+'\n')
else:assert records==json.loads(p.read_text())
