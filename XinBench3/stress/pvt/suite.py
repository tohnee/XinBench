"""XinBench 3 supplementary stress suite. Never reads model submissions."""
from pathlib import Path
import importlib.util,math,json,statistics
HERE=Path(__file__).resolve().parent
_spec=importlib.util.spec_from_file_location('_xb3pvt',HERE/'circuits.py')
sim=importlib.util.module_from_spec(_spec);_spec.loader.exec_module(sim)
PREFIX='XB3-PVT-'
URL='https://github.com/VLSIDA/OpenRAM/tree/2f7b3866418ac1ce17ad959207a1489033d8c577/technology/freepdk45/models/tran_models'
# Positive values specify a minimum, negative a maximum. Bin order is A, B, C.
LIMITS={'EQ':dict(ready=[947]*3,skew=[-13.8]*3,signal=[935,573,285],disturb=[-137.1]*3),
        'SA':dict(seed=[60,59,50],zero=[971,890,720],one=[971,890,720],restore=[780]*3)}
GLOBAL={'EQ':(31,59.6),'SA':(70,309)}
# First two controls are independent feasible vectors. Next is a defect, last a transfer miss.
VECTORS={'EQ':[(11,9,65,40),(11,9,70,35),(8,6,100,50),(10,10,70,40)],
         'SA':[(32,36,105,-15,-15,15),(34,36,120,-15,-15,20),(28,36,120,0,0,0),(32,36,120,-15,-15,15)]}
DESC={'EQ':('三档 SRAM 预充恢复与读出预算',"""为不同负载的 SRAM 列设计一个共用 PMOS 预充网络和一条仿射时序表。pre 是左右预充管各自的宽度码，eq 是连接两条位线的均衡 PMOS 宽度码。三档均用同一尺寸。base 和 step 单位 ps。A/B/C 档的预充平台长度 T 依次为 base、base+step、base+2×step。T 不得超过 220 ps。
位线 L、R 初始为 0.08 和 0.92 倍 VDD。L 负载按 A/B/C 分别为 16/22/29 fF 再乘 K，R 为 L 的 90%。20 ps 时三个 PMOS 栅极开始由 VDD 降至 0，边沿 8 ps，平台 T，再用 8 ps 恢复。T+42 ps 测 ready=1000×min(L,R)/VDD 和 skew=|L−R| 的毫伏数。关断馈通可能造成 ready 大于 1000。T+46 ps 时开始打开下一次读的字线，8 ps 升至 VDD，访问管宽度码 5，交叉反相器上拉 3、下拉 8，Q 初始高接 L，QB 初始低接 R，两存储节点各 1.5Z fF。signal 是固定 300 ps 时 L−R 的毫伏数，disturb 是 15–310 ps 的最大 QB 电压相对 VDD 千分数。
设计必须满足 2×pre+eq≤31。各档 ready≥947、skew≤13.8、disturb≤137.1。A/B/C 的 signal 分别至少 935、573、285。10–310 ps 三档 VDD 供能之和≤59.6 fJ。加长预充可减小残差，却会压缩下一次读的放电时间。"""),
'SA':('双码参考与跨档再生读放',"""为 3 个带系统偏移的 1T1C 存储列档位共用一个再生式差分读放。n、p 是两侧交叉耦合 NMOS、PMOS 的宽度码，fire 是共用触发时间 ps。a、b、c 分别是 A/B/C 的参考微调 mV，三者至多有两个不同值，可只用一个值。每档参考电压为 VDD/2 加上（该档固有偏差+该档微调）mV。固有偏差依次为 +20、+9、−20 mV。
每档有读 0 和读 1 两个副本。数据线 D 初始 VDD/2，参考线 R 初始为上述参考电压。两根线的电容每根按 A/B/C 分别为 76/86/96 fF 再乘 K。21 fF 存储电容的初始电压按读 0 或读 1 为 0.11Z 或 1−0.11Z 倍 VDD。20 ps 时字线经 8 ps 升至 VDD+330 mV，通过宽度码 10 的 NMOS 共享电荷，此后保持到测量结束。读放尾管和顶管的宽度码为 48、56，公共源节点初始 VDD/2。尾管在 fire 开始导通，顶管在 fire+8 ps 开始导通，均用 8 ps 边沿。
读 0 的有符号差为 R−D，读 1 为 D−R。seed 是 fire−2 ps 时两个差值的较小值，单位 mV。zero 和 one 是 440 ps 两种差值各自相对 VDD 的千分数。restore 是 600 ps 时 min(VDD−读0存储电压,读1存储电压) 相对 VDD 的千分数。
要求 n+p≤70。A/B/C 的 seed 至少为 60、59、50。zero 和 one 在各档都至少为 971、890、720。所有档 restore≥780。每档含两副本，10–605 ps 三档 VDD 供能之和≤309 fJ。推迟 fire 会增加初始差分但缩短再生时间，调高参考会改变两种读值的均衡。""")}
def control(cid,index):
    n=cid.removeprefix(PREFIX)
    if cid!=PREFIX+n or n not in VECTORS:raise ValueError('unknown PVT id')
    return dict(zip(sim.RANGES[n],VECTORS[n][index]))
def gold(id):return control(id,0)
def alternate(id):return control(id,1)
def bad(id):return control(id,2)
def visible_only(id):return control(id,3)
def cal(n):
    rows=json.loads((HERE/'training.json').read_bytes())[n]
    keys=list(sim.RANGES[n]);metrics=list(LIMITS[n])
    lines=[','.join(keys)+' | A | B | C | 三档总能量']
    drift={k:[[]for j in range(3)]for k in metrics}
    echange=[]
    for row in rows:
        d=row['measurement'];line=','.join(str(row['z'][k])for k in keys)
        for j,b in enumerate('ABC'):
            x=d['P'+b];y=d['X'+b]
            line+=' | '+','.join(f'{x[k]:.2f}'for k in metrics)
            for k in metrics:drift[k][j].append(y[k]-x[k])
        v,w=[sum(d[p+b]['energy']for b in 'ABC')for p in 'PX']
        echange.append(w-v);lines.append(line+' | '+format(v,'.2f'))
    delta='，'.join(k+' '+ '/'.join(f'{statistics.median(a):+.2f}'for a in l)for k,l in drift.items())
    return '\n'.join(lines),delta+'，三档能量和 '+format(statistics.median(echange),'+.2f')
def prompt(n):
    lines,delta=cal(n);bounds=sim.RANGES[n]
    interval='，'.join(f'{k}={lo}至{hi}步长{s}' for k,(lo,hi,s) in bounds.items())
    return f"""只交一个 JSON 对象，不附文字。键为 {', '.join(bounds)}，值只接受整数，顺序不限，不能含额外键、布尔、浮点或字符串。{interval}。上下限都含，从下限算步长。FreePDK45 VTG 的晶体管均为 L=50 nm，管宽等于宽度码乘 40 nm。K、Z 是倍率，紧邻数值表示乘法。
{DESC[n][1]}
公开档位 A/B/C 的 NMOS 和 PMOS 卡分别为 标称/标称、慢/标称、慢/慢，VDD 分别为 1000/980/960 mV，温度 40/60/70℃，K=Z=1。终验除公开三档外，另把每档电源各降 4 mV、温度各升 4℃，K=1.03、Z=1.01，工艺卡和提交参数不变。两套条件须分别满足全部门槛，总能量各自在同一套三档内求和。只计 VDD 供能，不含外部控制源。各档测量由 ngspice 输出求得，按 Python round(x,3) 舍入后判定和相加，等号算通过。
下表给出公开校准。每行竖线前为设计参数，随后 A、B、C 三段各依次列 {','.join(LIMITS[n])}，最后为三档能量和 fJ。表内近似到两位，仅供推算。
{lines}
另用相同各行做邻近应力标定，电压各降 5 mV，温度各升 5℃，K=1.03，Z=1.02。标定相对公开的指标增量中位数按 A/B/C 列出，{delta}。这组应力略有不同，增量不保证恒定。公开试算可获得逐档测量和违规项。只提交本题规定的 {len(bounds)} 个整数设计字段。"""
def cases():
    return [dict(id=PREFIX+n,title=DESC[n][0],prompt=prompt(n),tier='独立压力组，晶体管级仿真，非硅实测',
                 source='XinBench 3 supplemental PVT | '+URL)for n in DESC]
def _fail(s):return dict(passed=False,score=0,metrics={},feedback=s)
def evaluate(id,answer,hidden):
    if type(id)!=str or not id.startswith(PREFIX)or id[len(PREFIX):]not in DESC:return _fail('题号无效')
    if type(hidden)!=bool:raise RuntimeError('hidden must be bool')
    n=id[len(PREFIX):];err=sim.validate(n,answer)
    if err:return _fail(err)
    z={k:answer[k]for k in sim.RANGES[n]}
    r=sim.batch(n,z,sim.VISIBLE+(sim.FINAL if hidden else ()))
    if any(not math.isfinite(v) for b in r.values() for v in b.values()):raise RuntimeError('nonfinite measurements')
    width=(z['pre']*2+z['eq'])if n=='EQ'else z['n']+z['p']
    total,energy=GLOBAL[n];gaps=[];violations=[];report=[];sums={}
    def check(tag,v,t):
        gap=max(0,1-v/t if t>0 else v/(-t)-1)
        gaps.append(gap)
        if gap:violations.append(tag)
    check('width',width,-total)
    for batch in ('PH'if hidden else'P'):
        for i,letter in enumerate('ABC'):
            name=batch+letter;t=r[name]
            for k,v in LIMITS[n].items():check(name+'.'+k,t[k],v[i])
            report.append(name+' '+','.join(k+'='+str(x)for k,x in t.items()))
        e=round(sum(r[batch+i]['energy'] for i in 'ABC'),3);sums[batch]=e
        check(batch+'.energy',e,-energy);report.append(batch+' 合计 '+str(e)+'fJ')
    passed=not violations
    return dict(passed=passed,score=100 if passed else round(95*math.exp(-5*max(gaps)-2*sum(gaps)),3),
                feedback='宽度成本 '+str(width)+'。'+'；'.join(report)+'。未达 '+(','.join(violations)or'无'),
                metrics=dict(width=width,bins=r,energy=sums,violations=violations))
