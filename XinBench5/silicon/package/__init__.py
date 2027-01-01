"""Six HBM package design and test studies, based on public HBM-Power readings."""

import json

from .data import load, pack
from .solver import FUNCTIONS

ORACLE = "576961e1b60dfc8aad5af49f34a50d340d04c64fdeea46aeb33d63a8e9de2103"

COMMON = """
CMU SAFARI HBM-Power 的 HBM2 实测电流统计量用于构造负载。网络、故障、预算和评分量为本题定义的离线研究代理，未在实际封装验证。下标从0计，// 表示向下整除，ceil 表示向上取整，平方记为 ^2。所有运算精确，无额外舍入。
只返回严格 JSON {"design":[整数...],"metric":[第一目标,第二目标],"certificate":[整数...]}。先最小化第一目标，再最小化第二目标，最后取 design 字典序最小者。三个字段必须全对。公开工具检查格式、硬约束、两项目标与证书复算，不判最优。终验另做全局搜索。
"""
SPECS = {
    "THERMAL": (
        "HBM 六栈摆放与电热反馈",
        "package-thermal",
        """将6个不同 HBM 栈分配到2行3列网格，位置按行依次为0..5，design[i] 是位置 i 安装的栈号，须为0..5的排列。无环绕，仅共边位置互为邻居。current[j][u]=[D,P] 是栈 j 在负载相位 u 的双轨读数，bias 是各位置的热源修正。
初始各位置热状态 H=0，连续执行 t=0..11 共12拍。位置 i 使用栈 design[i] 在 u=t%4 的读数。令 Q=(D+2*P-9600)//25+bias[i]。每拍所有位置同时更新 Hnew[i]=(5*H[i]+所有相邻位置旧H之和+3*Q+H[i]//5)//10，最后一项是旧温度引起的反馈。第一目标是全部位置全部拍的最大 Hnew，第二目标是全部72个 Hnew 的平方和。certificate 按位置给出各自12拍峰值。""",
    ),
    "BUMP": (
        "微凸点双轨供电冗余与单开路",
        "package-power",
        """5个供电岛各有 D、P 两轨。current[i] 与 limit[i] 顺序均为 [D,P]，分别给出该轨研究负载 I 和单凸点参考电流 C。design 按 [岛0的D个数,岛0的P个数,岛1的D个数,岛1的P个数,...] 给出10个并联微凸点数量 n，每个2..5，总数恰为35，每岛两轨合计至多8，D轨总数至多18。
全包至多一个微凸点开路，同轨剩余点均分电流，禁止跨轨借用。本轨发生开路时负担为 ceil(1000*I/(C*(n-1)))。这是归一化指标，可超过1000。第一目标是对单点开路位置和所有轨取最坏负担，第二目标是无开路时10轨的 sum(ceil(I^2/n))。certificate 按岛给出两个本轨开路负担中较大者。""",
    ),
    "TSV": (
        "信号 TSV 备用通路与通道时延偏斜",
        "package-repair",
        """7条信号通路各有一处失效，需以9根备用 TSV 中的7根一对一接管。design[i]=j 表示逻辑通路 i 从 pads[i] 重映射到 spares[j]，坐标为 [x,y]。备用根不可重复，曼哈顿距离 L_i 不得大于7。连续逻辑通路 i 与 i+1（0<=i<6）不得使用同一个多路器 bank，末首不相邻。
负载 load[i] 取对应芯片四种偏移下 D+P 的最大值。延时代理 T_i=5*L_i+base[j]+load[i]//250。第一目标是 max_i(T_i)+2*max_{i=0..5}(|T_i-T_{i+1}|)，第二目标是 sum_i(load[i]*(L_i+1)^2)。certificate 按逻辑通路顺序给出所有 T_i。""",
    ),
    "BURN": (
        "双工位热耦合电测与冷却插槽",
        "package-test",
        """双工位每拍同步执行同一图样的两个方向。design 为9拍排程，图样0..6各出现一次，另有两个-1表示冷却拍，冷却不可连续、不可在首尾。图样 j 的拍号（从1计，含冷却）不得超过 deadline[j]。patterns[j]=[[D0,P0],[D1,P1]] 给两工位同时使用的电流对，不允许交换方向。
初始热状态 a=b=0。工作拍同步更新 a'=(6*a+b+(D0+P0-5000)//4)//10 和 b'=(a+6*b+(D1+P1-5000)//4)//10。冷却拍同步更新 a'=3*a//5，b'=3*b//5。第一目标为9拍更新后的两工位全局峰值，第二目标为每拍更新后 (a'^2+b'^2+3*|a'-b'|) 的九拍总和。certificate 为各拍更新后的 max(a',b')，按时间顺序。""",
    ),
    "KELVIN": (
        "互连串联电阻增量与异常读数定位",
        "package-test",
        """封装互连四线差分测试。有6个待定串联段，恰有3个阻值增量非零。design=[r0,r1,r2,r3,r4,r5,b]，每段增量为0..7整数，b 是所有读数共用的整数零偏 -4..4。probe 的每行 [掩码m,激励I,观测z]，m 为十进制，最低位对应段0。I 由实测电流统计量确定，z 是含扰动的合成仪器读数。
预测值为 (I*R+500)//1000+b，R 为 m 置位所选段的增量之和。每行有符号残差 e=z-预测值。对每个待评价设计都剔除且只剔除绝对残差最大的一行，并列取原行号最小者。第一目标为保留行的最大绝对残差，第二目标为保留行残差平方和。certificate 先给被剔除行号，再按原顺序给全部16行有符号残差，包含剔除行。""",
    ),
    "DECAP": (
        "中介层去耦电容分配与周期压降",
        "package-power",
        """6个供电域首尾成环，design[i] 为域 i 放置的去耦单元数量 0..4。sum_i(area[i]*design[i])<=22，任意相邻两域数量和不得超过5，含末首。trace[i][t] 为该域6拍循环电流 I_t，时间下标模6，空间下标模6。
在每个域 i，S_t=max(0,I_t-I_{t-1})，有效去耦量 C=2*design[i]+design[i-1]+design[i+1]。该拍压降代理为 Z=ceil(I_t*impedance[i]/100)+ceil((3*S_t+S_{t-1})/(4+C))，两项分别向上取整。第一目标为所有域所有拍的最大 Z，第二目标为所有36项 Z 的平方和。certificate 按域顺序给出每域自身的6拍峰值。""",
    ),
}


def tasks():
    inputs = load()
    return [
        {
            "id": "PKG-" + k,
            "title": title,
            "lane": lane,
            "prompt": intro + COMMON + pack(inputs[k]),
        }
        for k, (title, lane, intro) in SPECS.items()
    ]


def reject(v):
    raise ValueError("invalid answer")


def unique(pairs):
    d = dict(pairs)
    if len(d) != len(pairs):
        raise ValueError("duplicate")
    return d


def grade(id, answer: str, public: bool = False):
    def reply(ok, text):
        return {"pass": ok, "feedback": text}

    try:
        if type(id) is not str or not id.startswith("PKG-") or id[4:] not in SPECS:
            raise ValueError("unknown ID")
        if (
            type(answer) is not str
            or not 0 < len(answer) <= 4096
            or type(public) is not bool
        ):
            raise ValueError("size or type")
        a = json.loads(
            answer, object_pairs_hook=unique, parse_float=reject, parse_constant=reject
        )
        if type(a) is not dict or set(a) != {"design", "metric", "certificate"}:
            raise ValueError("fields")
        if any(
            type(v) is not list
            or not 1 <= len(v) <= 17
            or any(type(x) is not int or abs(x) > 10**10 for x in v)
            for v in a.values()
        ):
            raise ValueError("arrays")
        name = id[4:]
        d = tuple(a["design"])
        trial = FUNCTIONS[name](load()[name], d)
        if trial is None:
            return reply(False, "方案违反硬约束")
        metrics, proof = trial
        if tuple(a["metric"]) != metrics:
            return reply(False, "方案可行，目标复算不一致")
        if tuple(a["certificate"]) != proof:
            return reply(False, "方案可行，证书复算不一致")
        if public:
            return reply(True, "约束和全部证书通过，未核对最优性")
        return reply(None, "Final certificate not distributed")
    except (ValueError, TypeError, RecursionError, OverflowError):
        return reply(False, "仅接受规定字段和范围的整数 JSON")
    except (OSError, RuntimeError) as exc:
        return reply(None, "输入或独立判分记录需复核 " + type(exc).__name__)
