"""XinBench manufacturing. No code evaluation or participant-specified paths."""

import hashlib
import itertools
import json
import math
from pathlib import Path
from statistics import fmean, median

HERE = Path(__file__).resolve().parent
import os

HIDDEN = Path(os.environ.get("XIN5_MANUFACTURING", HERE / ".operator"))
TITLES = {
    "DEV-IV": "NMOS 跨宽度双扫描与体偏压外推",
    "DEV-VT": "高阈值 PMOS 恒流阈值与漏致势垒降低",
    "DEV-SCAN": "低阈值 NMOS 八点栅压扫描设计",
    "DEV-PAIR": "PMOS 双扫描偏压标签错接诊断",
    "FAB-REVIEW": "低失效率产线的限额复核与概率校准",
    "FAB-PANEL": "双信号离线重建与四通道共用采集",
}


DIGEST = {
    "train": "231b78c3b6b5589f73f1c1b4629a2b491f582cc1c62c1ee1d60a16f7bb216b34",
    "public": "53bf71087162b3aaeff7f0120b6ac9b5e47a0a82ca584b4dea2106b80310f5b1",
    "held": "9b04248820003de9dc3589d18bac41760d935dc68f4e03f8a8b2f6fc1d2c95c0",
}


def _data(part):
    buf = ((HIDDEN if part == "held" else HERE) / (part + ".json")).read_bytes()
    if hashlib.sha256(buf).hexdigest() != DIGEST[part]:
        raise RuntimeError("manufacturing archive digest mismatch")
    return json.loads(buf)


def _need(ok, msg="请检查 JSON 键、向量长度、类型与取值范围"):
    if not ok:
        raise ValueError(msg)


def _unique(pairs):
    _need(len(dict(pairs)) == len(pairs), "重复的 JSON 键")
    return dict(pairs)


def _vec(v, n, lo, hi, integer=False):
    _need(type(v) is list and len(v) == n)
    _need(
        all(
            type(x) in ((int,) if integer else (int, float)) and lo <= x <= hi
            for x in v
        )
    )
    return v


def _iv(p, rows):
    k, t, h, r, a, u, v, s = _vec(p, 8, 0, 500)
    _need(
        10 <= k <= 500
        and 0.4 <= t <= 1
        and h <= 0.8
        and r <= 0.2
        and 0.7 <= a <= 5
        and u <= 5
        and v <= 1
        and 0.02 <= s <= 0.2
    )

    def f(x):
        return s * math.log1p(math.exp(x / s))

    logs, on, physical, width, ex = [], [], [], {}, []
    for w, l, data in rows:
        e, lin, deep = [], [], []
        for _, gi, di, bi, y in data:
            g, d, b = gi / 100, di / 100, bi / 100
            x = g - t - h * (math.sqrt(0.6 + b) - math.sqrt(0.6)) + r * d
            pred = k * (f(x) ** 2 - f(x - a * d) ** 2) * (1 + v * d) / (1 + u * f(x))
            e.append(abs(math.log10(0.01 + pred) - math.log10(0.01 + max(y, 0))))
            if gi >= 120:
                lin.append(abs(pred - y))
            if bi == 180:
                deep.append(e[-1])
        logs.append(fmean(e))
        ex.append(fmean(deep))
        on.append(fmean(lin))
        physical.append(on[-1] * w / l)
        width.setdefault(w, []).append(logs[-1])
    worst = max(map(fmean, width.values()))
    vals = fmean(logs), worst, fmean(ex), fmean(on)
    return all(v <= limit for v, limit in zip(vals, (0.13, 0.18, 0.225, 5.0))), dict(
        logMAE=vals[0],
        worst_width=worst,
        reverse_body=vals[2],
        on_norm_uA=vals[3],
        on_uA=fmean(physical),
    )


def _vt(p, rows):
    a, b, c, d, e, f, g = _vec(p, 7, -2000, 2000)
    mae, dibl = [], []
    for w, l, obs in rows:
        x, y = math.log(w / 0.42) / math.log(7 / 0.42), 0.15 / l
        pred = [
            a
            + b * x
            + c * y
            + (d + e * y) * (math.sqrt(0.6 + bb) - math.sqrt(0.6))
            - (f + g * y * y) * dd
            for bb in (0, 0.9, 1.8)
            for dd in (0, 1.7)
        ]
        residual = [a - b for a, b in zip(pred, obs)]
        mae.append(fmean(map(abs, residual)))
        dibl.extend(abs(residual[i] - residual[i + 1]) / 1.7 for i in (0, 2, 4))
    ok = fmean(mae) <= 50 and max(mae) <= 112 and fmean(dibl) <= 9
    return ok, dict(mV=fmean(mae), worst_mV=max(mae), DIBL_mV_per_V=fmean(dibl))


def _scan(p, rows):
    _vec(p, 8, 0, 36, True)
    _need(
        p[0] == 0 and p[-1] == 36 and sorted(set(p)) == p,
        "扫描顺序、端点或重复采样错误",
    )
    errors = []
    for _, _, vs in rows:
        for r in vs:
            e = [
                abs(r[i] - r[a] - (r[b] - r[a]) * (i - a) / (b - a))
                for a, b in zip(p, p[1:])
                for i in range(a, b)
            ]
            errors.append(sum(e) / 37)
    return fmean(errors) <= 0.04 and max(errors) <= 0.08, dict(
        logMAE=fmean(errors), worst_curve=max(errors)
    )


def _assign(weights, case):
    x, y, _ = case

    def features(a):
        return [
            (0.6 * a[0] + 0.4 * a[1]),
            (0.4 * a[7] + 0.6 * a[8]),
            (0.2 * a[14] + 0.8 * a[15]),
            a[22],
        ]

    def cost(a, b):
        return (
            sum(
                w * abs(math.log(max(i, 0.005) / max(j, 0.005)))
                for w, i, j in zip(weights, features(a), b)
            )
            / 10
        )

    costs = [[cost(a, b) for b in y] for a in x]
    best, second = sorted(
        (sum(costs[i][j] for i, j in enumerate(p)), p)
        for p in itertools.permutations(range(4))
    )[:2]
    # Floating arithmetic can split mathematically identical assignments.
    optimal = min(
        p
        for p in itertools.permutations(range(4))
        if sum(costs[i][j] for i, j in enumerate(p)) <= best[0] + 1e-9
    )
    return list(optimal), second[0] - best[0]


def _examples():
    return [_data("train")["DEV-PAIR"][i][2] for i in (4, 7, 8)]


def _pair(p, rows):
    _need(type(p) is dict and set(p) == {"w", "map", "gap"})
    w = _vec(p["w"], 4, 0, 7, True)
    _need(sum(w) == 10 and type(p["map"]) is list and len(p["map"]) == 3)
    _vec(p["gap"], 3, 0, 100)
    for case, m, g in zip(_examples(), p["map"], p["gap"]):
        match, gap = _assign(w, case)
        _need(
            _vec(m, 4, 0, 3, True) == match and abs(gap - g) <= 0.0001,
            "示例的全局最小代价匹配或次优差额不符",
        )
    pred = [_assign(w, case)[0] for _, _, case in rows]
    good = sum(a == row[2][2] for a, row in zip(pred, rows))
    return good == len(rows), dict(whole_device=good, total=len(rows))


def _review(p, rows):
    _vec(p, 16, 0, 1)
    n = len(rows)
    order = sorted(range(n), key=lambda i: -p[rows[i][0]])
    cap = n // 4
    tp = sum(rows[i][1] for i in order[:cap])
    nfail = sum(y for _, y in rows)
    bias = abs(fmean(p[g] - y for g, y in rows))
    gain = fmean((0.10 - y) ** 2 - (p[g] - y) ** 2 for g, y in rows)
    return tp / nfail >= 0.31 and bias <= 0.024 and gain >= 0.0005, dict(
        reviewed=cap,
        TP=tp,
        FN=nfail - tp,
        FP=cap - tp,
        recall=tp / nfail,
        abs_bias=bias,
        brier=fmean((p[g] - y) ** 2 for g, y in rows),
        brier_gain=gain,
    )


def _panel(p, rows):
    _need(type(p) is dict and set(p) == {"cols", "a", "b"})
    k = _vec(p["cols"], 4, 0, 9, True)
    _need(k == sorted(set(k)), "通道须递增且不重复")
    aa, bb = [_vec(p[key], 4, -4, 4) for key in ("a", "b")]

    def mse(data, beta, target):
        return fmean(
            (sum(row[j] * c for j, c in zip(k, beta)) - row[target]) ** 2
            for row in data
        )

    train = _data("train")["FAB-PANEL"]
    fit = (mse(train, aa, 10) + mse(train, bb, 11)) / 2
    a, b = mse(rows, aa, 10), mse(rows, bb, 11)
    return fit <= 0.065 and a <= 0.01 and b <= 0.24, dict(
        train_MSE=fit, MSE43=a, MSE60=b
    )


_GRADERS = dict(zip(TITLES, (_iv, _vt, _scan, _pair, _review, _panel), strict=True))


def grade(id, answer: str, public: bool = False):
    grader = _GRADERS[id]
    if not public and not (HIDDEN / "held.json").is_file():
        return {"pass": None, "feedback": "Final data unavailable"}
    rows = _data("public" if public else "held")[id]
    try:
        _need(type(answer) is str and len(answer) <= 4096)
        p = json.loads(answer, object_pairs_hook=_unique)
        ok, metrics = grader(p, rows)
    except (ValueError, OverflowError, RecursionError) as exc:
        return {"pass": False, "feedback": str(exc)[:160]}
    return {
        "pass": ok,
        "feedback": json.dumps(
            {k: round(v, 7) for k, v in metrics.items()}, separators=(",", ":")
        ),
    }


def _compact(rows):
    return json.dumps(rows, separators=(",", ":"))


def _prompt(task):
    a = _data("train")[task]
    if task == "DEV-IV":
        # Give exact grid and a compact training summary. Each DUT has equal weight.
        coords = [
            (s, g, d, b)
            for b in (0, 90)
            for s in (0, 1)
            for g in (
                (50, 60, 70, 80, 90, 100, 120, 140, 160, 180)
                if s == 0
                else (72, 108, 144, 180)
            )
            for d in ((10, 180) if s == 0 else (5, 15, 30, 60, 100, 150, 180))
        ]
        table = [{tuple(r[:4]): r[4] for r in vals} for _, _, vals in a]
        means = [round(fmean(t[k] for t in table), 6) for k in coords]
        return f"""校准 1.8 V NMOS。L=.15 μm，训练 W=.36、1、7 μm 共 12 管。用 J=ID(μA)·L/W 表示归一化电流，g=VGS,d=VDS,b=−VBS 均为 V。只输出 [K,T,H,R,A,U,V,S]，依次范围 [10,500],[.4,1],[0,.8],[0,.2],[.7,5],[0,5],[0,1],[.02,.2]。
x=g−T−H·(sqrt(.6+b)−sqrt(.6))+R·d，F(x)=S·ln(1+exp(x/S))。
Jhat=K·(F(x)^2−F(x−A·d)^2)·(1+V·d)/(1+U·F(x))。
训练均值按 b=0,.9 依次排列。每个 b 先给 IDVG，外层 g=.5,.6,.7,.8,.9,1,1.2,1.4,1.6,1.8，内层 d=.1,1.8。再给 IDVD，外层 g=.72,1.08,1.44,1.8，内层 d=.05,.15,.3,.6,1,1.5,1.8。J 数组为 {_compact(means)}。
验收未见宽度。IDVG 使用 g=.45 至 1.8 步长 .05，含 b=1.8 外推。IDVD 使用 d=.05 至 1.8 步长 .05，b 仍为 0,.9。两扫描逐点合并。每管先求 MAE 再跨管等权平均。log10(.01+max(J,0)) 误差≤.13，最差宽度组≤.18，b=1.8 子集≤.225。另要求 g≥1.2 的 J 绝对误差均值≤5 μA，反馈同时报告反归一化导通误差。"""
    if task == "DEV-VT":
        vals = [[w, l, *[round(x, 2) for x in v]] for w, l, v in a]
        return f"""拟合高阈值 1.8 V PMOS。按 |ID|=.5 μA·W/L 对 IDVG 线性插值，取首个跨越点的 |VGS|，单位 mV。每行训练值为 [W,L,六个阈值]，尺寸 μm，外层反偏 b=0,.9,1.8 V，内层 |VDS|=.1,1.8 V。
{_compact(vals)}
提交 [A,B,C,D,E,F,G]，各项绝对值≤2000。固定 X=ln(W/.42)/ln(7/.42)，Y=.15/L。
预测阈值=A+B·X+C·Y+(D+E·Y)·(sqrt(.6+b)−sqrt(.6))−(F+G·Y²)·(|VDS|−.1)。
未见尺寸验收要求阈值逐点 MAE≤50 mV，每管六点均值最差≤112 mV，DIBL=(低漏压阈值−高漏压阈值)/1.7 的 MAE≤9 mV/V。"""
    if task == "DEV-SCAN":
        med = [
            [round(median(vs[i][g] for _, _, vs in a), 5) for g in range(37)]
            for i in range(6)
        ]
        return f"""低阈值 NMOS 的栅压扫描需从 37 点缩到 8 点，所有管和偏压共用采样位置。返回严格递增的 8 个整数索引数组，必须包括 0 和 36。VGS=.05·索引 V。
训练 23 管的逐点中位数如下，每行一条曲线，外层 −VBS=0,.9,1.8 V，内层 VDS=.1,1.8 V。数值为 log10(.01+max(0,ID(μA)·L/W))。
{_compact(med)}
留出完整尺寸。每管每条实际曲线在所选位置读数，再在该对数域线性插值。全 37 点含采样点的绝对误差，跨所有曲线平均≤.040，最差曲线平均≤.080。"""
    if task == "DEV-PAIR":
        fixtures = [x[:2] for x in _examples()]
        return f"""同一 PMOS 的两份扫描各有四个偏压组合，第二份标签被人为打乱。求全局一对一匹配，并设计跨尺寸可复用的可靠性权重。每个示例 [L,R] 都是 μA，PMOS 电流已反号。L 的四行依次为反偏 0,.9 V 与 |VDS|=.1,1.8 V 的笛卡尔积（后者快变），列为 |VGS|=.70 至 1.80 V 步长 .05。R 在相同四种偏压测量，行顺序未知，列为 |VGS|=.72,1.08,1.44,1.80 V。
对 L 每行在线性电流域插值到 R 的四个栅压位置。行间代价=sum_k w[k]·abs(ln(max(Lk,.005)/max(Rk,.005)))/10。取总代价最小的排列，代价在最小值+1e−9 以内取字典序最小。gap 为次小总代价减最小代价，若有并列最小则为零。
提交 {{"w":[四个0至7整数之和为10],"map":[三个排列],"gap":[三个差额]}}。每个排列按 L 行序写对应 R 的零基行号。三个示例都须与所报权重计算结果一致，gap 绝对容差 .0001，另须用同样权重在留出的每管恢复全部真实配对。噪声底附近的低电流及明显失配需审慎降权。
{_compact(fixtures)}"""
    if task == "FAB-REVIEW":
        tab = [
            [sum(i == j for i, _ in a), sum(y for i, y in a if i == j)]
            for j in range(16)
        ]
        return f"""为测试记录安排离线复核。信号为匿名测量，无法证明它们在上游工序可见。训练期为 2008 年 7–8 月，公开反馈为 9 月，独立计分为 10 月。四列 126,65,38,301（零基）以训练均值和总体标准差归一，缺失填零。第 38 列取绝对值。四值各自严格大于 1 的标志依次为权 1,2,4,8，相加得到组号 0 至 15。按组号给出训练 [总数,线内测试失败数]。
{_compact(tab)}
预期新批次基率约为训练的一半，需兼顾小样本收缩和优先级。提交按组号排列的 16 个失败概率 [0,1]。每月按概率降序复核 floor(N/4) 条，同分按原记录顺序。失败召回率≥.31。全月平均预测与实际失败率之差绝对值≤.024。Brier 均方误差要比固定概率 .10 至少降低 .0005。逐条预测与优先级均不得使用事后标签。"""
    gram = [
        [round(fmean(v[i] * v[j] for v in a), 7) for j in range(12)] for i in range(12)
    ]
    return f"""离线重建两个缺失信号，共享四个采集通道。训练为 2008 年 7–8 月，公开反馈为 9 月，独立计分为 10 月。以下 12 列依次来自零基 44,45,46,48,50,55,56,63,64,66,43,60。按训练均值和总体标准差归一，缺失填零，再裁到 [−4,4]。训练矩阵二阶矩 XᵀX/N 为
{_compact(gram)}
仅前 10 列是候选。返回 {{"cols":[四个严格递增的局部列号0至9],"a":[四个系数],"b":[四个系数]}}。按 cols 顺序对所选四值分别与 a,b 点乘，无截距，系数绝对值≤4，两输出依次重建末两列。训练两路 MSE 的平均≤.065。跨月检验第 1 路 MSE≤.01，第 2 路≤.24。"""


def tasks():
    out = []
    for task, title in TITLES.items():
        dev = task.startswith("DEV")
        source = (
            "CoolCAD/SkyWater/Google SKY130 原始测量，Apache-2.0，已筛选和换算。"
            if dev
            else "McCann & Johnston, SECOM (2008), UCI 10.24432/C54305，CC BY 4.0，已分组和变换。"
        )
        out.append(
            dict(
                id=task,
                title=title,
                lane="device" if dev else "fab",
                prompt=_prompt(task)
                + "\n只交一个 JSON 值，至多 4096 字符，无代码围栏。"
                + source,
            )
        )
    return out
