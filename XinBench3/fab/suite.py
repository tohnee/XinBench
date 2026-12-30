"""Public replay never opens controls or holdout. Offline final grading never runs submitted code."""
from pathlib import Path
import hashlib,json
if __package__:
    from .model import CODES,illegal,loss
else:
    from model import CODES,illegal,loss

ROOT=Path(__file__).resolve().parent
PREFIX='XB3-FAB-'
PINS={'public':'71cc7e52afd40a2bfbc9500a0916c6249e2153e1dd657cad219a75f092be60d4',
      'holdout':'3fa57ac98e17d1aa365e9b8017913b58133673cd159877aabede8a0cbbae283c',
      'controls':'3633ef3c392f2bc7f8d830b1fe3339e90bad22fedca3a171f0835c2de09eac33'}
# Public optimum, and integer tolerances in percentage points of optimum (public, hidden)
LIMITS={'BIRA':(619,3,12),'PAIR':(1081,2,9),'CODE':(14435,1,3),
        'SPARE':(100,2,10),'RAIL':(3302,3,8),'TRIM':(5990,2,14)}
BR='Salami 等，FPGA BRAM 低压读回，DOI 10.1109/MICRO.2018.00064'
NAND='严强，YMTC 128 Layer 3D NAND Flash Single Event Effect Data，DOI 10.57760/sciencedb.space.02792，CC BY 4.0'
HBM='CMU SAFARI HBM-Power，版本 4642c61f'
META={
    'BIRA':('BRAM 共享备行备列规划',BR,'实测 VC707 低压读回，逻辑修复代理'),
    'PAIR':('BRAM 双端口码组配对',BR,'实测 KC705-B 低压读回，交织纠错代理'),
    'CODE':('TLC 分段纠错资源编排',NAND,'器件辐照实测图，分段 ECC 代理'),
    'SPARE':('SLC 双向备用通路',NAND,'器件辐照实测图，区域替换代理'),
    'RAIL':('HBM 四工位错峰排程',HBM+'，bank_offset_measurements','芯片实测电流，工位负荷代理'),
    'TRIM':('HBM 双电流轨快速校准',HBM+'，bank_group_measurements','芯片实测电流，跨芯片快筛代理'),
}
def data(name):
    try:
        b=(ROOT/(name+'.json')).read_bytes()
        if hashlib.sha256(b).hexdigest()!=PINS[name]:raise RuntimeError('FAB data digest mismatch: '+name)
        return json.loads(b)
    except (OSError,ValueError)as e:raise RuntimeError('FAB data unavailable: '+name)from e
def identify(i):
    if type(i)!=str or not i.startswith(PREFIX)or i[len(PREFIX):]not in CODES:
        raise RuntimeError('unknown FAB case')
    return i[len(PREFIX):]
def gold(id):
    return data('controls')[identify(id)]['gold']
def bad(id):
    return {
        'BIRA':{'rows':[0]*10,'cols':[0]*10},
        'PAIR':{'mate':list(range(8)),'phase':[0]*8},
        'CODE':{'mode':[0]*16},
        'SPARE':{'word':[3]*4,'bit':[3]*4},
        'RAIL':{'b':[0,1,2,3],'c':[0,1,2,3],'d':[0,1,2,3],'phase':[0]*3},
        'TRIM':{'global':[0]*4,'d':[1]*6,'p':[1]*6}}[identify(id)]

def evaluate(id,answer,hidden):
    code=identify(id)
    if type(hidden)!=bool:raise RuntimeError('FAB requires a boolean mode')
    public=data('public')[code]
    if hidden:
        test=data('holdout')[code]
        ref=data('controls')[code]
    reason=illegal(code,answer)
    if reason:return dict(passed=False,score=0,feedback=reason,metrics={'feasible':False})
    best,p,h=LIMITS[code]
    metrics={'feasible':True}
    worst=0
    for name,t,minimum,margin in [('public',public,best,p)]+([('hidden',test,ref['hidden'],h)]if hidden else []):
        try:
            cost,terms=loss(code,answer,t,name=='hidden')
        except Exception as e:raise RuntimeError('FAB objective computation failed')from e
        if not cost>=minimum>0:raise RuntimeError('FAB optimum inconsistent')
        cap=minimum*(100+margin)//100
        metrics[name]={'cost':cost,'limit':cap,'optimum':minimum,'gap':cost-minimum,
                       'gap_pct':round(100*(cost-minimum)/minimum,5),'parts':terms}
        worst=max(worst,100*(cost-minimum)/(margin*minimum))
    ok=all(m['cost']<=m['limit']for m in metrics.values()if type(m)==dict)
    score=round(100/(1+0.25*worst),6)
    s=metrics['public']
    f=f"公开损失 {s['cost']}，上限 {s['limit']}，距最优 +{s['gap']}，分项 {s['parts']}"
    if hidden:
        s=metrics['hidden'];f+=f"。留出损失 {s['cost']}，上限 {s['limit']}，距最优 +{s['gap']}"
    return dict(passed=ok,score=score,feedback=f,metrics=metrics)

def fmt(t):
    return '\n'.join(f'{i} '+json.dumps(x,separators=(',',':'))for i,x in enumerate(t))
def prompt(code,t):
    head=META[code][0]+'。只提交一个 JSON 对象，字段必须完全相符，字段值均为一维 JSON 整数数组，禁止小数、布尔值和解释。下标从 0 开始，区间含两端。数据来自实际量测，资源、损失和修复动作均为本题假设。\n'
    floor,p,h=LIMITS[code]
    tail=f"""
硬约束不满足计 0。提交同一方案，分别最小化公开损失和留出损失。每份上按全部合法方案的独立最小损失 L* 计算差率 g=100×(损失−L*)/L*，用未舍入值判断。公开 L*={floor}，要求 g≤{p}（损失≤{floor*(100+p)//100}）。另需留出 g≤{h}。留出数据不可见，以公开数据估计。公开回放仅返回公开判定和分项。最终两份都过才算通过，连续分为 100/(1+0.25×max(公开g/{p},留出g/{h}))。公开回放计算分数时只取公开项。"""
    if code=='BIRA':
        body="""VC707 实测电压 550 mV，按报错量降序取前 10 窗。首字节与次字节重复，每条记录只计首字节相对全 1 的报错位。把窗口内 1024 条记录每 32 条并为一个逻辑行组，每个位道为一列。分配行列名额后，测试器在当前电压按报错图重新选具体覆盖线，使未覆盖位数最少。只冻结名额。留出用同窗 540 mV 独立读回。
输出 rows 和 cols，按窗口顺序各 10 个，rows[i] 属 0..4，cols[i] 属 0..2。全体行名额合计≤18、列≤9。前五和后五窗口各自列合计≤6。相邻窗口不能同时取 2 列，9 与 0 不相邻。
表给窗口序号和 15 个最小未覆盖位数，取下标 rows[i]+5×cols[i] 得 n。该窗损失为 3n+10×max(0,n−T)+45×I(n>T)，I 为条件真记 1，假记 0。公开 T=18，留出 T=50。总损失为十窗之和。\n"""+fmt(t)
    elif code=='PAIR':
        body="""KC705-B 的 540 mV 报错量前 16 窗按排名交替放入 A、B 两端，各 8 个。窗口每记录的两个字节相同，只按首字节相对全 1 的报错重放。每个报错按 (记录号整除64) XOR ((3×位号) mod 16) 分配给 16 个码组，记录号 0..1023，最低位为 0。B 侧可循环平移组号再合并，组内报错数 m≤2 损失为 0，否则为 24+3m+2(m−2)²。留出为相同窗 530 mV 的另一份读回。
提交 mate 和 phase，各 8 项，A 端 i 固定配 B 端 mate[i]。mate 是 0..7 的排列。phase[i] 取 0..3，分别将该 B 窗组号循环加 0、3、7、11。四档开销依次 0、1、1、2，八项合计≤5。相邻 A 端不可采用相同的非零相位档，首尾不相邻。
表中每行先给 i，后按 B 端 0..7 给 8 个子数组，子数组已按相位档列出 16 码组损失之和。总损失是各 i 所选配对的表值之和。\n"""+fmt(t)
    elif code=='CODE':
        body="""128 层 TLC 辐照位图，每连续 8 层为一区，层号 1..128。一区中自列 20000 起每连续 256 列组成一个逻辑码字，尾段保留。仅计图中有限标记，不把未标处当作物理无错。公开用 Cl_TLC，留出用另一幅 Cl_TLC_1，不假设同片或时间顺序。
输出 mode 共 16 项，每区一项，档位 0..3 的纠错能力 t 分别为 2、4、6、9，资源开销依次为 0、1、3、6。开销总和≤34，分成 0..3、4..7、8..11、12..15 四组后各组≤13。控制器循环扫描，档位变更边数（相邻档位不同，含 15→0）≤6。
码字有 n 个标记，若 n≤t 则损失为 0，否则为 40+4(n−t)²+n。表中每行先给区号，再给四档已算好的区内总损失，目标为全部区损失之和。\n"""+fmt(t)
    elif code=='SPARE':
        body="""两幅 SLC 辐照位图只比较共同窗口 10000..47456 列。128 层从 1 起每 8 层为一行区，列区号为 floor((列号−10000)×16/37457)。表内给每行区编号和按列区顺序的有限标记数。未标处不代表器件无错。公开用 Cl_SLC，留出用 Cl_SLC_1，不假设同片或时间顺序。
输出 word 和 bit，各 4 项，各项 0..3。控制器要求每 4 个连续行区中替换恰好 1 个，每 4 个连续列区亦恰好替换 1 个。替换的行区为 4i+word[i]，替换的列区为 4i+bit[i]，i=0..3。被任一替换覆盖的表格元素都被清零，每处只清一次。
清零后逐行求和，某行有 n 个剩余标记则损失为 n+2×max(0,n−22)。目标为 16 行损失之和。\n"""+fmt(t)
    elif code=='RAIL':
        body="""16 颗 HBM 芯片按表中顺序每 4 颗固定在一条通道，通道 A、B、C、D。要排 4 个并测时隙，每隙同测每通道的 1 颗，每颗必须恰测一次。输出 b、c、d 各为 0..3 的排列，phase 为 3 项 0..3，且 phase 各项和须为 4 的倍数。隙 i 选取的芯片表行号分别为 i、4+b[i]、8+c[i]、12+d[i]。通道 A 的相位恒为 0，B、C、D 相位依次取 phase，所有时隙共用。
每隙有 4 个节拍 j=0..3，通道相位为 k 的芯片运行 bank offset (j+k) mod 4。表中每行先给芯片序号，再按 offset 0..3 列出四对 [IDD,IPP]，取原表 sample_id 11..39 的逐列中位数后就近取整。留出同批芯片另一时间窗 sample_id 62..90。
逐隙逐拍求四颗芯片 IDD 总和减 18400 为 x，IPP 总和减 12980 为 y。该拍损失为 |x|+2|y|+5×max(0,x−160)+6×max(0,y−110)。总损失为 16 个隙拍之和，回放按隙返回分项。\n"""+fmt(t)
    else:
        body="""为 HBM 快速电测固化两条电流轨的偏差补偿表。每颗芯片测 6 种 bank group 对，依次是 01、02、03、12、13、23，对应 g=0..5。公开 24 颗，留出另 12 颗。每行先给芯片序号，后按 g 列 6 个 [H,S,X,Y]。H 表示早期温度中位数≥75，S 表示 IDD 样本 6 减样本 1 小于 75。X 和 Y 各为对应 IDD、IPP 晚期样本 61..90 升序第 27 个读数减样本 4..8 的中位数，四舍到最近整数，中点取偶。H、S 是已知特征，X、Y 是校准目标。
输出 global、d、p。global=[A,B,C,T] 四项各取 0..4。d、p 各 6 项，每项取 0..2，所有 12 项偏离 1 的绝对值之和≤7。
对每个芯片和 g 预测 D=53+5A+10(d[g]−1)−10C×S+4(T−2)×H，P=70+7B+14(p[g]−1)+8C×S−4(T−2)×H。该记录损失为 |D−X|+2×max(0,X−D)+|P−Y|+3×max(0,Y−P)，若 X>D+20 或 Y>P+28 再加 60（至多加一次）。总损失为所有记录损失之和，回放按 g 汇总分项。\n"""+fmt([t[j:j+6]for j in range(0,len(t),6)])
    return head+body+tail
def cases():
    t=data('public')
    return [dict(id=PREFIX+c,title=META[c][0],source=META[c][1],tier=META[c][2],
                 prompt=prompt(c,t[c]))for c in CODES]
