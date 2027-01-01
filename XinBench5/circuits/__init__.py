"""XinBench 5.0 circuit design. Only the prompt and public feedback go to a solver."""

import hashlib
import json

from . import hierarchy
from .contracts import trials, worst
from .fixtures import PUBLIC, PVT, SPECS
from .spice import HERE, check_sizes, simulate

IDS = {f"XB5-CKT-{i:02d}": i for i in range(1, 11)}
CAL_SHA = "d8ba9478f06329043c76bef293635e9ac2e262d02dc7d40b8714ac628c562a61"


def calibration():
    raw = (HERE / "calibration.json").read_bytes()
    if hashlib.sha256(raw).hexdigest() != CAL_SHA:
        raise RuntimeError("calibration drift")
    return json.loads(raw)


def _prompt(i, rows):
    spec = SPECS[i]
    trials_i = trials(i)
    if [r["design"] for r in rows] != trials_i:
        raise RuntimeError("perturbation drift")
    bounds = "，".join(f"{k}∈[{a},{b}]" for k, (a, b) in spec.sizes.items())
    labels = [
        key + sign + str(bound) for key, sign, bound, *_ in worst(i, rows[0]["public"])
    ]
    lines = []
    for row in rows:
        design = " ".join(str(row["design"][k]) for k in spec.sizes)
        vals = [r[4] for r in worst(i, row["public"])]
        shifted = [r[4] for r in worst(i, {**row["public"], **row["dev"]})]
        fmt = lambda data: " ".join(
            format(x, ".5f").rstrip("0").rstrip(".") for x in data
        )
        lines.append(
            design
            + " | "
            + fmt(vals)
            + " | "
            + fmt([round(x - y, 5) for x, y in zip(shifted, vals)])
        )
    parts = [
        f"XinBench 5.0 · {spec.title}。给出一套能同时通过所有工况的离散设计。同名变量在每个器件和工况取同一值。只交一个扁平 JSON 对象，下面各参数名为全部键，值必须是十进制整数，不加单位、解释、重复键或代码围栏。闭区间步长1。",
        bounds,
        "新编网表，用 ngspice 47 批处理。晶体管采用 OpenRAM FreePDK45 VTG BSIM4 卡。Vrail vdd 0 {vs}，vs 为电源电压（V），k、z 为题设负载和电阻等倍率。SPICE 中 m 表示千分之一，Meg 表示百万。以下工况每行依次为 NMOS/PMOS、供电mV、温度℃、k、z。P 为公开反馈工况，终验从头复跑 P 并追加 H。不得按工况分别选值。",
    ]
    parts.extend(
        f"{name} {n}/{p} {v} {t} {k} {z}"
        for name, (n, p, v, t, k, z) in sorted(PVT.items())
    )
    parts.extend(
        [
            spec.body.strip(),
            spec.analysis
            + " 观测 "
            + spec.outputs
            + ("，另做 op 观测 " + spec.op if spec.op else ""),
            spec.description,
            "瞬态用二阶Gear，定时点及交越线性插值，区间积分用梯形法。交流穿越采用对数频率上dB及相位线性插值。每工况指标按 Python round(x,5) 判定，全部硬约束同时满足即通过，无需证明最优。size是题设资源成本。",
            "验收约束依次为 " + "，".join(labels),
            "以下是逐项改变一个参数的标定实验。每行依次为参数值（"
            + " ".join(spec.sizes)
            + "） | P三角最坏值 | 并入四个邻近开发工况后相对P的最坏值变化量。后两部分的指标列均按上面约束顺序，>=取最小，<=取最大。同一指标有双边界时两列分列。后者用于估计裕量，非H观测或严格保证。",
            *lines,
        ]
    )
    return "\n".join(parts)


def tasks():
    data = calibration()
    return [
        {
            "id": tid,
            "title": SPECS[i].title if i < 10 else hierarchy.TITLE,
            "lane": "circuits",
            "prompt": _prompt(i, data[str(i)]) if i < 10 else hierarchy.PROMPT,
        }
        for tid, i in IDS.items()
    ]


def _unique(pairs):
    obj = dict(pairs)
    if len(obj) != len(pairs):
        raise ValueError("重复键")
    return obj


def _reject(s):
    raise ValueError("只允许整数")


def grade(id, answer: str, public: bool = False):
    """Replay the nine sizing tasks. Question 10 has only a public prompt."""
    i = IDS[id]
    if i == 10:
        return {
            "pass": None,
            "status": "evaluator_only",
            "feedback": "第 10 题仅提供题面",
        }
    if type(answer) is not str or len(answer) > 100000:
        return {"pass": False, "feedback": "invalid submit length"}
    try:
        a = json.loads(
            answer,
            object_pairs_hook=_unique,
            parse_constant=_reject,
            parse_float=_reject,
        )
    except (ValueError, RecursionError, OverflowError):
        return {"pass": False, "feedback": "需要 JSON，对象键唯一，只允许整数数值"}
    try:
        check_sizes(i, a)
    except ValueError as e:
        return {"pass": False, "feedback": str(e)}
    measurements = {c: simulate(i, a, c) for c in (PUBLIC if public else PVT)}
    failed = [
        f"{key}={v}@{c} (需{sign}{bound})"
        for key, sign, bound, c, v, ok in worst(i, measurements)
        if not ok
    ]
    msg = json.dumps(
        {"measured": measurements, "violations": failed},
        ensure_ascii=False,
        separators=(",", ":"),
    )
    return {"pass": not failed, "feedback": msg}
