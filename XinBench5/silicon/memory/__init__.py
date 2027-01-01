"""Engineering decisions with fully stated objectives and a sealed optimality check."""

from .problems import CASES, D
from pathlib import Path
import json, hashlib


def tasks():
    def prompt(k, body):
        return (
            body
            + "\n全部下标从 0 起，按陈述次序逐级优化，前一项相等时才比较下一项。任一全局最优方案均接受。"
            '只提交严格 JSON 对象 {"x":[整数,...]}，不附推理。公开校验返回可行性与按原目标顺序列出的指标，不披露最优界。'
            "测量表仅供本决策题，方案属于研究模型。\n表="
            + json.dumps(D[k], separators=(",", ":"))
        )

    return [
        dict(id=k, lane=v[0], title=v[1], prompt=prompt(k, v[2]))
        for k, v in CASES.items()
    ]


def unique(pairs):
    if len(dict(pairs)) != len(pairs):
        raise ValueError()
    return dict(pairs)


def grade(id, answer, public=False):
    if id not in CASES:
        raise KeyError(id)
    try:
        if type(answer) != str or len(answer) > 20000:
            raise ValueError()
        r = json.loads(answer, object_pairs_hook=unique)
        if (
            type(r) != dict
            or set(r) != {"x"}
            or type(r["x"]) != list
            or len(r["x"]) > 32
            or any(type(y) != int for y in r["x"])
        ):
            raise ValueError()
        z = CASES[id][4](r["x"], D[id])
    except (TypeError, ValueError, RecursionError):
        return {"pass": False, "feedback": "提交格式不合要求或违反硬约束。"}
    sign = {"D-SENSE": (-1, -1, 1, 1), "SSD-GC": (1, -1, 1)}.get(id, (1,) * len(z))
    natural = [a * b for a, b in zip(z, sign)]
    if public:
        return {
            "pass": True,
            "feedback": "可行，目标向量 " + str(natural) + "，未检验最优性。",
        }
    return {
        "pass": None,
        "feedback": "Official optimization certificate not distributed",
    }
