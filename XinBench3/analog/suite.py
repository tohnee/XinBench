"""XinBench 3 analog track. Data-only bounded sizing decisions, fixed ngspice netlists."""
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
import json,importlib.util,math
HERE=Path(__file__).resolve().parent
_spec=importlib.util.spec_from_file_location('_xb3_analog_sim',HERE/'sim.py')
sim=importlib.util.module_from_spec(_spec);_spec.loader.exec_module(sim)
ROOT_URL='https://github.com/VLSIDA/OpenRAM/tree/2f7b3866418ac1ce17ad959207a1489033d8c577/technology/freepdk45/models/tran_models'
PREFIX='XB3-ANA-'
# Upper and lower bounds inclusive, last entry is the step. A positive limit means minimum, negative maximum.
BOUNDS=sim.BOUNDS
SPECS={'6T':dict(swing=228,disturb=-132,write=683,hold=998.5,cost=-18),
 '8T':dict(low=-364,high=818,kick=-9.65,energy=-18.1,cost=-23),
 'BL':dict(rise=578,fall=555,settle=870,energy=-50.15,cost=-65),
 '1T1C':dict(zero=48,one=44,restore=837,cost=-350)}
# Gold, visibly deficient, meets visible conditions only.
CONTROL={'6T':((9,4,5,1000),(5,5,5,1000),(8,3,5,975)),
 '8T':((10,9,4,225),(8,8,5,250),(10,8,3,150)),
 'BL':((6,11,18,30),(8,8,16,32),(6,11,18,27)),
 '1T1C':((9,21,275,500),(6,20,300,475),(8,19,275,500))}
DETAILS={
'6T':('6T 读扰与写入窗口',"""同一尺寸的两颗 6T SRAM，Q 初始 0，QB 初始 VDD。交叉反相器共用下拉 down、上拉 up，两侧访问管宽 pass。每存储节点外接 1.5Z fF。两颗同时在 20 ps 开始打开字线，10 ps 上升，保持 140 ps，10 ps 下降。wl 是字线高电平相对 VDD 的千分数。
读副本的两条位线各 26K fF，预充至 VDD 后悬空。swing 是 125 ps 的 BLB−BL，单位 mV，BL 接 Q。disturb 是 20 至 185 ps 期间 Q 的最高电压，按 VDD 千分数计。
写副本由 320Z Ω 电阻分别将 BL 接 VDD、BLB 接地。write 和 hold 是 90、245 ps 时 min(Q,VDD−QB) 的 VDD 千分数。cost=down+up+pass。
增大访问管或字线高电平能加快翻转，却也会增加读扰。请为低压慢角留下约 10% 的位线摆幅裕量和约 50 个千分点的写入裕量，并预留读扰余量。"""),
'8T':('8T 独立读端与保持器',"""两颗 8T SRAM 的存储核均由下拉 6、上拉 3 的交叉反相器和固定关闭的宽 4 写访问管组成，每个存储节点外接 1.5Z fF。读位线串接两个 NMOS 到地，上管宽 gate 受 RWL 控制，下管宽 foot 的栅接 Q。两管中点初始为 0。每根读位线负载 23K fF，预充至 VDD。宽 keep 的 PMOS 保持器源接 VDD，栅偏置为 bias 个 VDD 千分点，bias 越大保持器越弱。
20 ps 起，RWL 从 0 升至 VDD，模拟共享列泄漏的下拉电流源同步从 0 升至 32Z µA，均 10 ps 上升、180 ps 平台、10 ps 下降。low 是 Q 初始为高的放电副本在 165 ps 的读位线电平。high 是 Q 初始为低的保持副本在 185 ps 的读位线电平。kick 是后者在 20 至 200 ps 的 Q 峰值。三者均按 VDD 千分数计。energy 是 30 至 200 ps 两副本合计 VDD 电源供能，单位 fJ。cost=gate+foot+keep。
加强保持器可保住高位线，但会增大争用和能耗。降低 low 时还要约束经底管耦合的 kick。建议公开 low 和 high 留出约 35 和 9 个千分点余量。"""),
'BL':('双级位线驱动与回转',"""写通路的同相驱动器由两级 CMOS 反相器构成。第一级宽 n1、p1，第二级宽 n2、p2。输入电压经 2600Z Ω 串联电阻送至第一级。输入从 0 起，20 ps 开始上升，10 ps 后到 VDD，保持 320 ps，再用 10 ps 下降至 0。初始中间节点高、输出低。第二级近端负载 9K fF，经 440Z Ω 分布线电阻连接到远端 32K fF。
用 v(t) 表示 t ps 远端电压的 VDD 千分数。rise=v(130)，fall=1000−v(460)，settle=min(v(200),1000−v(530))。energy 是两级从 VDD 在 10 至 650 ps 合计取得的能量，单位 fJ，不含输入信号源。cost=n1+p1+n2+p2。
首级过宽加大源端负担，末级过宽加重前级负载。上升沿主要靠一级 NMOS 和二级 PMOS，下降沿相反。慢角下建议 rise 与 fall 各留约 55 个千分点，settle 另留约 35 个千分点。"""),
'1T1C':('1T1C 电荷共享与恢复',"""用同尺寸单 NMOS 访问管和一个对地存储电容模拟 1T1C，分别考察读 0、读 1 和写回 1。access 为访问管宽，cell 是电容 fF 数，read、write 是读、写字线高于 VDD 的毫伏数。三个副本均于 20 ps 开始打开访问管，字线上升下降各 10 ps，读平台 155 ps，写平台 190 ps。
两颗读副本的位线各 95K fF，预充至 VDD/2 后悬空。读 0 和读 1 的电容初始电压分别为 0.11Z×VDD 和 (1−0.11Z)×VDD。zero、one 分别是 145 ps 读 0 位线低于 VDD/2 和读 1 位线高于 VDD/2 的幅度，单位 mV，按有符号差值计。写副本电容初始为 0，位线通过 350Z Ω 驱动至 VDD。restore 是 260 ps 时电容电压的 VDD 千分数。
题设的成本代理 cost=5×cell+10×access+(read+write)/5。大电容有利于共享信号，却使写入变慢。NMOS 传高电平受阈值限制，开关馈通也会影响读零。建议公开 zero、one 留约 3 至 4 mV、restore 留约 8 个千分点。""")}
def sign(k,t):
    return k+('≥' if t>0 else '≤')+str(abs(t))
def question(n):
    rows=json.loads((HERE/'public_calibration.json').read_bytes())[n]
    bounds=BOUNDS[n];spec=SPECS[n]
    options='，'.join(f'{k} 从 {lo} 至 {hi} 步长 {step}' for k,(lo,hi,step) in bounds.items())
    rules='，'.join(sign(k,t)for k,t in spec.items())
    header=','.join([*bounds,*spec])
    obs='\n'.join(','.join(map(str,[*(r['answer'][k]for k in bounds),*(r['worst'][k]for k in spec)]))for r in rows)
    title,detail=DETAILS[n]
    return f"""请为{title}选一个能跨工况通过的设计。只提交一个 JSON 对象，键名严格使用下面四个字段，值均为十进制整数。不能用字符串、布尔、浮点、额外字段、说明或代码围栏。
{options}。上下限都含，步长从下限算起。
采用 ngspice 和 FreePDK45 VTG BSIM4 模型，所有晶体管 L=50 nm，题中管宽数值乘 40 nm 即实际宽度。K 为外部线负载倍率，Z 为附加应力倍率，数值与 K、Z 相邻表示相乘。千分数指 1000×电压/VDD。
{detail}
每个工况均须满足 {rules}。各指标先按仿真器输出计算，用 Python round(x,3) 舍入到小数点后三位判定，边界取等通过。所有约束均需满足，得分只辅助调参。
公开条件按 N/P 工艺角、VDD(V)、温度(℃)、K、Z 排列，依次为 TT/1.00/27/1/1，SS/0.93/85/1.10/1.10，FF/1.05/0/0.95/0.95。终验还加入 3 组留出工况，含快慢混配及更重慢角，范围为 0.92–1.05 V、0–95℃、K 和 Z 各 0.95–1.13。裕量提示是局部估计，实际仿真结果为准。
以下为固定公开工况下五个设计的实跑结果，各列指标取对该约束最不利的值，不必对应同一个工况。第 2 至 5 行分别相对首行只改变一个参数。
{header}
{obs}
请返回四个设计字段 {', '.join(bounds)} 组成的单一 JSON 对象。"""
def cases():
    return [dict(id=PREFIX+n,title=DETAILS[n][0],prompt=question(n),source='XinBench 3 自建电路 | OpenRAM FreePDK45 VTG '+ROOT_URL,
                 tier='晶体管级模型仿真，公开工艺卡与自建负载，非硅实测')for n in BOUNDS]
def control(id,j):
    n=id.removeprefix(PREFIX)
    if id!=PREFIX+n or n not in BOUNDS:raise ValueError('unknown case')
    return dict(zip(BOUNDS[n],CONTROL[n][j]))
def gold(id):return control(id,0)
def bad(id):return control(id,1)
def visible_only(id):return control(id,2)
def _invalid(s):return dict(passed=False,score=0,feedback=s,metrics={})
def evaluate(id,answer,hidden):
    if type(id)!=str or not id.startswith(PREFIX)or id[len(PREFIX):]not in BOUNDS:return _invalid('未知题号')
    if type(hidden)!=bool:raise RuntimeError('hidden must be bool')
    n=id[len(PREFIX):];bounds=BOUNDS[n];spec=SPECS[n]
    if type(answer)!=dict or set(answer)!=set(bounds)or any(type(k)!=str for k in answer):
        return _invalid('必须是单一 JSON 对象，且仅含 '+','.join(bounds))
    for k,(lo,hi,step)in bounds.items():
        v=answer[k]
        if type(v)!=int or not lo<=v<=hi or (v-lo)%step:return _invalid(f'{k} 必须为 {lo} 至 {hi} 步长 {step} 的整数')
    a={k:answer[k] for k in bounds}
    cond=sim.PUBLIC+(sim.PRIVATE if hidden else ())
    try:
        with ThreadPoolExecutor(max_workers=len(cond)) as pool:
            measurements=list(pool.map(lambda c:sim.simulate(n,a,c),cond))
    except Exception as e:raise RuntimeError('ngspice transient verification failed for '+id)from e
    worst={};violations=[];details=[];gaps=[]
    for key,target in spec.items():
        i=(min if target>0 else max)(range(len(cond)),key=lambda j:measurements[j][key])
        v=measurements[i][key];worst[key]=v
        gap=max(0,1-v/target if target>0 else v/abs(target)-1)
        if gap>0:violations.append(key)
        gaps.append(gap)
        details.append(f'{key}={v}@{cond[i][0]} 要求{sign(key,target)}'+(' 未达' if gap>0 else ''))
    score=100 if not violations else round(95*math.exp(-4*max(gaps)-2*sum(gaps)),3)
    return dict(passed=not violations,score=score,feedback='；'.join(details),
                metrics={'worst':worst,'violations':violations,'corners':{c[0]:m for c,m in zip(cond,measurements)}})
