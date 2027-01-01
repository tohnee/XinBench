"""Spatial and lot-level measurement decisions. Only bounded JSON arrays accepted."""

import hashlib
import itertools
import json
import math
from pathlib import Path
from statistics import fmean

import os

RAW = Path(os.environ.get("XIN5_WAFER", Path(__file__).with_name(".operator")))
SITES = [
    (0, 0),
    (-3, -2),
    (2, -3),
    (-3, 3),
    (1, -3),
    (-4, 0),
    (0, -4),
    (0, 4),
    (4, 0),
    (4, -1),
    (-4, 2),
    (-4, -1),
    (-4, 1),
]
ORIENT = [
    (1, 3),
    (0, 3),
    (-2, -3),
    (-3, 1),
    (1, 5),
    (4, 0),
    (0, -4),
    (2, -1),
    (3, -2),
    (3, 1),
    (-3, -3),
    (-1, -3),
    (1, 1),
    (-2, -1),
]

DIGEST = {
    "train": "1837052e233bc0c1a728f59d1087d0090c18b887f97608f88e8408e485afd834",
    "public": "3eff8f827acccd7a7aa793e9f04916d477c2a568efef6a4ef8e1425c8c4b776c",
    "held": "ae1c35266f69e9940b08b7460e3fff06547d8ed0c2c4cb09e83361c07e851eac",
}
TITLES = {
    "WFR-MASK": "残余氧化层最薄点与探针行程",
    "WFR-ALIGN": "单点失效下的晶圆方位辨识",
    "WFR-BIN": "棋盘格抽测与五级失效概率表",
    "WFR-LOT": "整批复核的序贯停测策略",
}
ALPHABET = "0123456789ABCDEFGHIJKLMNOPQRSTU"


def read(part):
    raw = (RAW / (part + ".json")).read_bytes()
    if hashlib.sha256(raw).hexdigest() != DIGEST[part]:
        raise RuntimeError("Wafer input changed")
    return json.loads(raw)


def check(ok, msg="请核对整数数组的长度、范围和顺序"):
    if not ok:
        raise ValueError(msg)


def measure(p, train, rows):
    check(len(p) == 4 and len(set(p)) == 4 and min(p) >= 0 and max(p) < len(SITES))
    route = [(0, 0)] + [SITES[k] for k in p] + [(0, 0)]
    distance = sum(abs(x - u) + abs(y - v) for (x, y), (u, v) in zip(route, route[1:]))
    e = [min(r[j] for j in p) for r in train]
    score = fmean(e) + max(e) / 4
    d = [min(r[j] for j in p) for r in rows]
    return distance <= 24 and score <= 2.05 and fmean(d) <= 3.3 and max(d) <= 15, dict(
        steps=distance, train_score=score, mean_nm=fmean(d), worst_nm=max(d)
    )


def centered(a, b, cols):
    deltas = [a[i] - b[i] for i in cols]
    mu = fmean(deltas)
    return math.sqrt(fmean((x - mu) ** 2 for x in deltas))


def align(p, template, rows):
    check(len(p) == 4 and sorted(set(p)) == p and min(p) >= 0 and max(p) < len(ORIENT))
    triples = list(itertools.combinations(p, 3))
    margin = min(
        centered(a, b, k)
        for k in triples
        for a, b in itertools.combinations(template, 2)
    )
    correct = sum(
        min(range(8), key=lambda j: centered(obs, template[j], k)) == t
        for wafer in rows
        for t, obs in enumerate(wafer)
        for k in triples
    )
    acc = correct / (len(rows) * 32)
    return margin >= 0.12 and acc >= 0.60, dict(
        min_sep_um=margin, accuracy=acc, correct=correct, n=len(rows) * 32
    )


def bins(p, train, rows):
    check(len(p) == 10 and min(p) >= 0 and max(p) <= 100 and len(set(p)) <= 5)
    q = [x / 100 for x in p]
    regret = sum(n * (b / n - x) ** 2 for (n, b), x in zip(train, q)) / sum(
        n for n, b in train
    )
    N = sum(n for n, b in rows)

    def brier(probs):
        return (
            sum(b * (1 - x) ** 2 + (n - b) * x * x for (n, b), x in zip(rows, probs))
            / N
        )

    gain = brier([0.13] * 10) - brier(q)
    bias = sum(abs(b - n * x) for (n, b), x in zip(rows, q)) / N
    return regret <= 0.00023 and gain >= 0.005 and bias <= 0.019, dict(
        train_regret=regret, gain=gain, weighted_group_error=bias, die_count=N
    )


def replay(p, rows):
    fr = fh = inspected = 0
    for r in rows:
        for j in range(4):
            if abs(r[j]) >= p[j]:
                inspected += 5 * (j + 1)
                fr += int(r[j] < 0 and r[4] == 1)
                fh += int(r[j] > 0 and r[4] == 0)
                break
        else:
            inspected += 25
    return fr, fh, inspected


def lot(p, train, rows):
    check(
        len(p) == 7 and sorted(p[:4], reverse=True) == p[:4] and 1 <= p[3] <= p[0] <= 15
    )
    audit = replay(p, train)
    check(list(audit) == p[4:], "训练期误放数、误扣数或总测片数不符")
    a, b, n = replay(p, rows)
    return (
        max(audit[:2]) <= 2
        and audit[2] / len(train) <= 13.5
        and max(a, b) / len(rows) <= 0.03
        and n / len(rows) <= 13
    ), dict(
        train_mean=audit[2] / len(train),
        false_release=a,
        false_hold=b,
        lots=len(rows),
        mean_wafers=n / len(rows),
    )


GRADES = {"WFR-MASK": measure, "WFR-ALIGN": align, "WFR-BIN": bins, "WFR-LOT": lot}


def grade(id, answer: str, public: bool = False):
    if not (RAW / "train.json").exists():
        return {"pass": None, "feedback": "Authorized inputs required"}
    train = read("train")[id]
    val = read("public" if public else "held")[id]
    try:
        check(type(answer) is str and len(answer) <= 2048)
        p = json.loads(answer)
        check(type(p) is list and all(type(v) is int for v in p))
        ok, info = GRADES[id](p, train, val)
    except (ValueError, OverflowError, RecursionError) as exc:
        return {"pass": False, "feedback": str(exc)[:120]}
    return {
        "pass": ok,
        "feedback": json.dumps(
            {k: round(v, 8) for k, v in info.items()}, separators=(",", ":")
        ),
    }
