"""Twelve independent policy and design contracts. Exact integer metrics, no submitted code."""

from itertools import combinations, permutations, product
from collections import Counter
from pathlib import Path
import json, hashlib
from math import comb
from functools import lru_cache

raw = Path(__file__).with_name("inputs.json").read_bytes()
if (
    hashlib.sha256(raw).hexdigest()
    != "5c3b2c33a357e3cc720625e01fe2230ab290232e9c08a3bfef31161a93ea5ee2"
):
    raise RuntimeError("public input drift")
D = json.loads(raw)
D["D-ACT"] = [
    [0, 0, 7],
    [0, 1, 3],
    [2, 0, 1],
    [3, 2, 4],
    [7, 1, 5],
    [7, 3, 6],
    [9, 0, 3],
    [10, 2, 2],
    [12, 3, 4],
]
D["D-SENSE"] = [
    [960, 27, 158, 132, 112, 14],
    [1050, 23, 174, 150, 102, 18],
    [915, 25, 168, 120, 128, 16],
    [990, 22, 189, 135, 118, 20],
]
CASES = {}


def spec(k, lane, name, text, universe):
    def wrap(fn):
        if k in D:
            CASES[k] = (lane, name, text, universe, fn)
        return fn

    return wrap


def need(condition):
    if not condition:
        raise ValueError("infeasible")


def vec(x, n, lo, hi):
    need(len(x) == n and all(lo <= i <= hi for i in x))


def subseq(x, n, l, h):
    vec(x, n, l, h)
    need(all(a < b for a, b in zip(x, x[1:])))


def perm(x, n):
    need(sorted(x) == list(range(n)))


def runs(x):
    return sum(a != b for a, b in zip(x, x[1:]))


def groups(n, m):
    return combinations(range(n), m)


@spec(
    "D-BIN",
    "dram-device",
    "双模组 tRCD 受限分档",
    """两条真实 DDR3 模组各 8 个 bank。表的前八行属模组 A，后八行属模组 B。这里的 A/B 仅为本题编号，与厂商掩码无关。每行是 70°C 下 tRCD 取 5、7.5、10 ns 时四种图样和重复测量里的峰值 BER 乘十亿取整。紧时序仅用于表征。控制器的 8 个寄存器以同一 bank 编号跨模组共享；x[i] 取 0,1,2，指定两模组 bank i 的列号。偶数寄存器之和≤5，奇数之和≤4，相邻值改变至多 4 次（不闭环）。硬约束与第三目标只检查正常配置。允许一次寄存器写失败，该寄存器退回 0。依次最小化无失败或任意一次失败时的最大两模组合计风险、正常时两模组中较大的一条风险、相邻切换数。风险为对应表项之和。""",
    lambda: product(range(3), repeat=8),
)
def binning(x, a):
    vec(x, 8, 0, 2)
    need(sum(x[::2]) <= 5 and sum(x[1::2]) <= 4 and runs(x) <= 4)
    sub = [sum(a[i + j][c] for i, c in enumerate(x)) for j in (0, 8)]
    delta = max(sum(a[i + j][0] - a[i + j][c] for j in (0, 8)) for i, c in enumerate(x))
    return (sum(sub) + max(0, delta), max(sub), runs(x))


pat_cost = [1, 3, 4, 2, 2, 1, 3, 2, 4, 2, 2, 1, 1, 4, 2, 3]


@spec(
    "D-PAT",
    "dram-device",
    "扫描失效时的双轴诊断图样压缩",
    """从 CMU tRCD、tRP 扫描得到的不同 16 位 bank 签名如下，最左侧为第 0 列，每位为该条件 BER 是否严格超过列中位数。选 7 个不同测试列，升序提交。列成本为 [1,3,4,2,2,1,3,2,4,2,2,1,1,4,2,3]，总额≤16；两轴各 8 列，每轴至少 3 列。任一已选列可能掉线。对每种掉线，把只看其余六列仍相同的无序签名对数记作碰撞数。依次最小化最坏掉线碰撞数、七种掉线碰撞数之和、总成本。原表已去重，不按原频率加权。""",
    lambda: groups(16, 7),
)
def patterns(x, a):
    subseq(x, 7, 0, 15)
    c = sum(pat_cost[i] for i in x)
    need(c <= 16 and 3 <= sum(i < 8 for i in x) <= 4)
    mask = sum(1 << (15 - i) for i in x)
    losses = []
    for i in x:
        left = mask ^ (1 << (15 - i))
        counts = Counter(int(s, 2) & left for s in a)
        losses.append(sum(n * (n - 1) // 2 for n in counts.values()))
    return max(losses), sum(losses), c


@spec(
    "D-VDD",
    "dram-device",
    "低压保持与共轨供电选择",
    """70°C、1536 ms 表征数据，8 条真实模组，各列为 1.15/1.20/1.35V。每个风险值为八个 bank 位错中位数之和的两倍。x 长度 8，按模组顺序选择列号。每相邻对 (0,1),(2,3),(4,5),(6,7) 的两档差至多 1。电源代价按档为 [0,2,5]，总和≤15。若任意一对出现供电扰动，该对两条各降一档，最低保持 0，其他不变。依次最小化正常与任意单对扰动中的最大总风险、正常总风险、正常总电源代价。只用实测表项，不假设单调性。""",
    lambda: product(range(3), repeat=8),
)
def voltage(x, a):
    vec(x, 8, 0, 2)
    cost = sum((0, 2, 5)[c] for c in x)
    need(cost <= 15 and all(abs(x[i] - x[i + 1]) <= 1 for i in range(0, 8, 2)))
    risk = sum(r[c] for r, c in zip(a, x))
    worst = max(
        sum(a[j][max(0, x[j] - 1)] - a[j][x[j]] for j in (i, i + 1))
        for i in range(0, 8, 2)
    )
    return risk + max(0, worst), risk, cost


@spec(
    "D-RET",
    "dram-device",
    "弱行聚类与分段刷新表",
    """90°C 实测 2048 行按报告行号每 128 行合并。表的每行对应一个区，列为等待 32、64、128 秒时的翻转计数总和。这是加速表征数据，所列秒数不代表工作刷新周期。控制表必须按原顺序把 16 区切成连续 4 段，每段 2 至 7 区。x=[b1,b2,b3,c0,c1,c2,c3]，前三项为后三段起点，后四项为各段的列号（0..2），相邻段不得同档。每区按列耗费 [4,2,1] 单位，合计≤34。依次最小化 16 区总翻转、单区翻转最大值、实际耗费。""",
    lambda: (
        a + b
        for a in combinations(range(2, 15), 3)
        for b in product(range(3), repeat=4)
    ),
)
def refresh(x, a):
    need(len(x) == 7)
    subseq(x[:3], 3, 2, 14)
    vec(x[3:], 4, 0, 2)
    need(runs(x[3:]) == 3)
    b = [0, *x[:3], 16]
    lens = [j - i for i, j in zip(b, b[1:])]
    need(min(lens) >= 2 and max(lens) <= 7)
    c = [v for n, v in zip(lens, x[3:]) for _ in range(n)]
    s = sum((4, 2, 1)[i] for i in c)
    need(s <= 34)
    y = [row[i] for row, i in zip(a, c)]
    return sum(y), max(y), s


@spec(
    "D-ACT",
    "dram-control",
    "带刷新禁发窗的多组 ACT 排程",
    """九条独立 bank 的 ACT 请求，每行 [到达周期,bank组,权重]。提交全部请求编号的一个排列。按此顺序每条都发在满足所有约束的最早整数周期：不早于到达，不早于上条发令后 3 周期，不早于同组上次发令后 6 周期；任意 16 个连续周期最多 4 次发令。禁发窗内禁止发令，跨窗不清空计时器。控制器必须共用同一排列应付两个场景，场景 A 禁发 12..17，场景 B 禁发 18..23，端点包含。每个场景代价是 Σ权重×(发令−到达)。依次最小化两场景较大代价、代价之和、两场景最晚发令周期。此为研究合同，未声明 JEDEC 全协议。""",
    lambda: permutations(range(9)),
)
def act(x, a):
    perm(x, 9)

    def sim(b):
        last = [-20] * 4
        t = []
        cost = 0
        for j in x:
            r, g, w = a[j]
            z = max(
                r, t[-1] + 3 if t else 0, last[g] + 6, t[-4] + 16 if len(t) >= 4 else 0
            )
            if b <= z < b + 6:
                z = b + 6
            last[g] = z
            t.append(z)
            cost += w * (z - r)
        return cost, t[-1]

    (u, e), (v, f) = map(sim, (12, 18))
    return max(u, v), u + v, max(e, f)


@spec(
    "D-SENSE",
    "dram-device",
    "1T1C 电荷共享、偏移与读出补偿",
    """一阶整数研究模型。四个角 [VDD mV,初始单元电容 fF,位线电容 fF,高态损失 mV,低态抬升 mV,最坏失调 mV]。x=[k,w,b0,b1,b2,b3]。全局增容 k=0..9 fF，放大器档 w=0..5；四角预充校准偏置 b 各从 −4..4 选，最多用两种值。面积预算 3k+5w≤35。每角 C=初始电容+k，P=floor(VDD/2)+4b；理想最弱摆幅 A=floor(min(VDD−高态损失−P,P−低态抬升)×C/(C+位线电容+3w))。裕量为 A−max(4,最坏失调−3w)−abs(b)。首先最大化最差角裕量，再最大化四角裕量之和，再最小化面积，最后最小化 Σabs(b)。""",
    lambda: (
        (k, w, *b)
        for k in range(10)
        for w in range(6)
        if 3 * k + 5 * w <= 35
        for b in product(range(-4, 5), repeat=4)
        if len(set(b)) <= 2
    ),
)
def sense(x, a):
    need(len(x) == 6)
    k, w, *b = x
    vec(b, 4, -4, 4)
    cost = 3 * k + 5 * w
    need(0 <= k <= 9 and 0 <= w <= 5 and cost <= 35 and len(set(b)) <= 2)
    margins = []
    for t, (v, q, l, h, r, o) in zip(b, a):
        c = q + k
        p = v // 2 + 4 * t
        margins.append(
            min(v - h - p, p - r) * c // (c + l + 3 * w) - max(4, o - 3 * w) - abs(t)
        )
    return -min(margins), -sum(margins), cost, sum(map(abs, b))


@spec(
    "N-LAYER",
    "nand",
    "TLC 垂直分层与校准窗口",
    """YMTC 128 层 TLC 辐照逐层错误量按连续四层求和，表含 32 项。读参考校准表只能划分 5 个连续区域，每区 3 至 10 项。x 是后四区起始下标。每区用该区数值的下中位数作常数预测（偶数个时取排序后中间两个的较小者）。代价为每项绝对残差，低估项的绝对残差按三倍计。先最小化所有项中最大代价，再最小化代价和，再最小化相邻区预测值变化绝对值之和。区间不重叠，完整覆盖。""",
    lambda: combinations(range(3, 30), 4),
)
def layer(x, a):
    subseq(x, 4, 3, 29)
    edges = [0, *x, 32]
    loss = []
    pred = []
    for i, j in zip(edges, edges[1:]):
        need(3 <= j - i <= 10)
        b = sorted(a[i:j])
        q = b[(len(b) - 1) // 2]
        pred.append(q)
        loss.extend(max(3 * (z - q), q - z) for z in b)
    return max(loss), sum(loss), sum(abs(i - j) for i, j in zip(pred, pred[1:]))


@spec(
    "N-STRIPE",
    "nand",
    "数据条带与纠错交织",
    """辐照位图按 16 层和 3500 列聚合为 8×8 标记数。每行分配一个不同循环偏移 0..7，第一行固定 0；x 按行记录。偏移 s 让原列 j 进入条带 (j+s) mod 8。任意相邻两行的偏移环距至少为 2，不检查首尾两行。各条带负担为收到的所有标记之和。考虑正常以及任意一行的旋转寄存器旁路（该行偏移变为 0，唯一性和环距仅检查初始配置）。依次最小化所有场景所有条带的最大负担、正常场景最大负担、正常场景八个负担的平方和。仅作交织代理。""",
    lambda: ((0, *x) for x in permutations(range(1, 8))),
)
def stripe(x, a):
    perm(x, 8)
    need(x[0] == 0 and all(2 <= abs(i - j) <= 6 for i, j in zip(x, x[1:])))
    z = [sum(r[(j - s) % 8] for r, s in zip(a, x)) for j in range(8)]
    w = max(z[j] - r[(j - s) % 8] + r[j] for r, s in zip(a, x) for j in range(8))
    return w, max(z), sum(v * v for v in z)


@spec(
    "SSD-GC",
    "ssd",
    "垃圾回收选择与并行迁移",
    """16 个块，各 [风险权重,有效页数,通道]。权重为 TLC 辐照位图按层折叠的标记数，页数与通道为仿真条件。每块 64 页。选 6 个不同块，升序提交，覆盖全部四通道，每通道最多 2 个，回收空闲页 Σ(64−有效页数)≥205。通道内顺序执行，每块耗时 5+有效页数；通道 0、1 共用一条链路，2、3 共用另一条，各链路额外下界为所辖块的有效页数之和。先最小化四通道耗时与两链路下界这六项的最大值，再最大化优先迁出的风险权重总和，最后最小化复制页总数。""",
    lambda: groups(16, 6),
)
def gc(x, a):
    subseq(x, 6, 0, 15)
    n = [0] * 4
    t = [0] * 4
    bus = [0, 0]
    risk = 0
    for j in x:
        r, c, k = a[j]
        n[k] += 1
        t[k] += 5 + c
        bus[k // 2] += c
        risk += r
    need(min(n) > 0 and max(n) <= 2 and sum(bus) <= 179)
    return max(t + bus), -risk, sum(bus)


@spec(
    "CP-SEQ",
    "production-test",
    "多工位早停测试排序",
    """历史时序扫描按列中位数二值化，下表为 [8 位失败签名,件数]，最左侧为第 0 项。一次完整测试须覆盖八个项目，提交项目编号的排列。两工位锁步，每批装两件；将表按给出顺序逐行按件数展开，连续两件为一批，末尾单件也单列一批。每件在第一次遇到 1 时停止，批内两件都停才换批，未失败的件须跑到底。每批启动计时为 0。项目时长 [5,4,7,2,3,8,2,6]；前四项属 A 类，其余 B 类，每批内相邻执行的两项类别不同则额外花 3，首项无切换。最小化总批耗时，再最小化按单件独跑的总耗时，最后最小化整张排列的换类次数。该排程为量测代理。""",
    lambda: permutations(range(8)),
)
def sequence(x, a):
    perm(x, 8)
    total = 0
    elapsed = {}
    changes = 0
    for i, c in enumerate(x):
        diff = int(i > 0 and x[i - 1] // 4 != c // 4)
        changes += diff
        total += (5, 4, 7, 2, 3, 8, 2, 6)[c] + 3 * diff
        for s, _ in a:
            if s[c] == "1" and s not in elapsed:
                elapsed[s] = total
    times = [elapsed.get(s, total) for s, n in a for _ in range(n)]
    return (
        sum(max(times[j : j + 2]) for j in range(0, len(times), 2)),
        sum(times),
        changes,
    )


@spec(
    "FT-RISK",
    "production-test",
    "成测复检预算与漏检分层",
    """以下是 18 个模组、每个连续 8 个 bank 的历史重放记录 [a,b,y]。a,b 分别是 70°C、1024 ms 的 1.35V、1.15V 位错中位数乘二；y 为 1536 ms、1.15V 复测中位数乘二，y≥150 为不合格。只能使用 a,b 选复检对象，判分用 y。x=[u,v,w,k]，0..6 的整数 u,v 不同时为零，w 在 −4..4；每个模组按 u*a+v*b+w*abs(a-b) 降序，平局 bank 号小者先，先取前 k（k=1..6），汇合后按同一分数全局降序，平局原表下标小者先，取前 36 条（不足全取）。依次最小化未入选的不合格数、任一模组未选不合格数的最大值、所有未选条目 Σmax(y−149,0)、入选合格数。此为回顾性复检，不估计量产逃逸率。""",
    lambda: product(range(7), range(7), range(-4, 5), range(1, 7)),
)
def risk(x, a):
    need(len(x) == 4)
    u, v, w, k = x
    vec([u, v], 2, 0, 6)
    need(u + v and -4 <= w <= 4 and 1 <= k <= 6)
    order = sorted(
        range(len(a)),
        key=lambda j: -(u * a[j][0] + v * a[j][1] + w * abs(a[j][0] - a[j][1])),
    )
    n = Counter()
    kept = set()
    for i in order:
        if n[i // 8] < k and len(kept) < 36:
            n[i // 8] += 1
            kept.add(i)
    missed = [i for i, r in enumerate(a) if r[2] >= 150 and i not in kept]
    return (
        len(missed),
        max(Counter(i // 8 for i in missed).values(), default=0),
        sum(a[i][2] - 149 for i in missed),
        sum(a[i][2] < 150 for i in kept),
    )


@spec(
    "CP-REPAIR",
    "production-test",
    "折叠失效阵列的冗余与修复验收",
    """高温保持 256 秒测得翻转最多的 64 行，按行号整除 128 及模 16 折成 16×16 诊断图，表项为翻转计数和。工程代理只允许替换两行和两列。x=[r0,r1,c0,c1]，行、列各严格升序；同一类两条线不可共用驱动组（编号整除 4 的商不同）。替换行或列覆盖的单元计数清零，交点只计一次。先最小化剩余各行总量的最大值，再最小化剩余各列总量的最大值，再最小化总残留。""",
    lambda: (r + c for r in groups(16, 2) for c in groups(16, 2)),
)
def repair(x, a):
    need(len(x) == 4)
    subseq(x[:2], 2, 0, 15)
    subseq(x[2:], 2, 0, 15)
    need(x[0] // 4 != x[1] // 4 and x[2] // 4 != x[3] // 4)
    rows = [r for i, r in enumerate(a) if i not in x[:2]]
    net = [sum(r) - r[x[2]] - r[x[3]] for r in rows]
    return (
        max(net),
        max(sum(c) for i, c in enumerate(zip(*rows)) if i not in x[2:]),
        sum(net),
    )
