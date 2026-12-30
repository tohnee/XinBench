"""LOT is independently frozen. The public evaluator reads only the two visible scenarios."""
from pathlib import Path
from hashlib import sha256
import json
if __package__:from .policy import issue,loss
else:from policy import issue,loss
ROOT=Path(__file__).resolve().parent
HASH={'public':'8af654bc9f3b584af550472f881f47e7fd9517be87be48a2ff1aa2b0d151bfd6',
      'hidden':'f7524290aebba425798018c7495762e15461a081636482d67edf64e3c62e1dc9',
      'oracles':'9e7f9786566fa90808435664705982b7e20f7034732b9e132b9ee00eb26b2189'}
PREFIX='XB3-LOT-'
# Minimum A+B and cap, minimum C and cap, publicly weighted reference.
RULE={'BEAT':(4159,4200,2087,2140,'310'),'GRID':(298,312,109,240,'130')}
def read(name):
    try:
        b=(ROOT/(name+'.json')).read_bytes()
        if sha256(b).hexdigest()!=HASH[name]:raise RuntimeError('LOT digest mismatch '+name)
        return json.loads(b)
    except (ValueError,OSError)as e:raise RuntimeError('LOT data unavailable '+name)from e
def key(i):
    if type(i)!=str or not i.startswith(PREFIX) or i[len(PREFIX):]not in RULE:raise RuntimeError('unknown LOT task')
    return i[len(PREFIX):]
def gold(id):
    c=key(id)
    return read('oracles')[c][RULE[c][4]]['answer']
def visible_only(id):
    return read('oracles')[key(id)]['110']['answer']
def bad(id):
    if key(id)=='BEAT':return dict(order=list(range(12)),rev=[0,1]*5+[0,0])
    return dict(knots=[0,4,8,12,16,20,25,31],d=[0]*7,p=[0]*7)
def evaluate(id,answer,hidden):
    c=key(id)
    if type(hidden)!=bool:raise RuntimeError('LOT mode must be boolean')
    tables=read('public')
    if hidden:tables.append(read('hidden'))
    issue_text=issue(c,answer)
    if issue_text:return dict(passed=False,score=0,feedback=issue_text,metrics=dict(feasible=False))
    low,cap,hmin,hcap,_=RULE[c]
    try:
        items=[loss(c,answer,v[c])for v in tables]
    except Exception as ex:raise RuntimeError('LOT replay failed')from ex
    a,b=items[0][0],items[1][0];z=a+b
    if z<low:raise RuntimeError('LOT public optimum drift')
    pub=dict(A=a,B=b,cost=z,optimum=low,gap=z-low,limit=cap,parts_A=items[0][1],parts_B=items[1][1])
    m=dict(feasible=True,public=pub);ok=z<=cap
    worst=(z-low)/(cap-low)
    f=f"A={a}, B={b}, 合计 {z}/{cap}，分项 A {items[0][1]}，B {items[1][1]}"
    if hidden:
        x,parts=items[2]
        if x<hmin:raise RuntimeError('LOT hidden optimum drift')
        ok=ok and x<=hcap
        m['hidden']=dict(cost=x,optimum=hmin,gap=x-hmin,limit=hcap,parts=parts)
        worst=max(worst,(x-hmin)/(hcap-hmin))
        f+=f"。C={x}/{hcap}"
    return dict(passed=ok,score=round(100/(1+worst/4),6),feedback=f,metrics=m)
def cases():
    a,b=read('public');out=[]
    for c in RULE:
        title,file,desc,hold=(
        ('反相测试对循环排程','beat_pattern_combined_measurements',
        """12 个测试对依次对应二进制 beat_pattern 的十进制值 0、1、2、3、4、5、7、8、9、10、11、12。表的下标是对编号 0..11。每对必须连续测 col1_inverted=0 与 1 两种状态。每行中的两个 [D,P] 按状态 0、1 排列。
输出 order 和 rev 各 12 项。order 是以 0 开头的 0..11 排列。rev[i] 对应第 i 个位置，0 表示该测试对先测 0 后测 1，1 表示先测 1 后测 0。rev[0]=0，恰好 5 项等于 1，两个 1 不能相邻。
同一对内固定成本忽略。离开某对的末态读数为 [d,p]，下一对首态为 [x,y]，切换损失为 |d−x|+6|p−y|+4×max(0,x−d−250)+20×max(0,y−p−12)。含末对回到首对的边，12 条边之和为该场景损失。分项按离开的位置排列。
A、B、C 都用芯片 ID 4..19。相同图样下 IPP 波动会改变超限代价，后窗不保证更像 B，可优先减少对单个窗局部最优边的依赖。""",'同芯片晚窗') if c=='BEAT' else
        ('有限电测点双轨校准','bitflip_measurements',
        """max_power 扫描 32 个点，下标 k 对应 num_bitflips=2k+2。拟在每组只测 8 个锚点，以线性插值估计另 24 点，低估风险重于高估。输出 knots、d、p。knots 为 8 个严格递增的下标，首为 0、末为 31，任意相邻节点之差为 2..7。d、p 各 7 项，值域 0..3。每段 d[i]+p[i]≤4，所有 14 项之和≤15。
第 i 段首尾下标 l、r 取相邻两个节点。对段内 l<k<r 的每个点，按同场景锚点测量值计算预测 D'=floor(((r−k)D[l]+(k−l)D[r])/(r−l))+2d[i]，P' 同理改用 P 和 p[i]。令 u=D[k]−D'，v=P[k]−P'。点损失为 |u|+|v|+3×max(0,u)+4×max(0,v)，若 max(u,v)≥5 再加 30（只加一次）。锚点零损失，24 点损失相加，分项按段返回。
A、B、C 分别是芯片 ID 0..11、12..23、24..35。C 使用本组实测锚点，冻结的是位置和偏置。B 的测量时段更接近 C，兼顾两组时可提高 B 的权重。""",'另 12 颗芯片晚窗'))
        low,cap,_,hc,_=RULE[c]
        text=f"""{title}。只返回一个 JSON 对象，不要增加字段、说明或代码块，字段值全是一维 JSON 整数数组。下标从 0 开始，区间含两端。下表为 HBM2 实测电流派生量，D 和 P 对应 IDD、IPP，沿用原表数值单位。每芯片分别取样本区间的中位数并就近取整，再跨芯片求平均向下取整。A、B、C 的 sample_id 依次为 10..30、38..58、70..90。成本和约束为测试练习设定。
{desc}
同一方案用于三场景。公开 A+B 的可行最小损失为 {low}，要求 A+B≤{cap}。还须在未给出的 C 上损失≤{hc}，两关同时满足才通过。公开回放只显示 A 和 B。辅助分取 100/(1+R/4)，R 为各已测关卡的 (损失−该关最小值)/(该关上限−该关最小值) 之最大值，非法方案 0 分。
每行依次给下标、场景 A 与场景 B 数据。
"""
        pack=lambda x:json.dumps(x,separators=(',',':'))
        text+='\n'.join(f'{i} {pack(x)} {pack(y)}'for i,(x,y)in enumerate(zip(a[c],b[c],strict=True)))
        out.append(dict(id=PREFIX+c,title=title,source='CMU SAFARI HBM-Power 4642c61f · '+file+'.csv',
                        tier='HBM2 实测电流派生测试决策，'+hold+'留出',prompt=text))
    return out
