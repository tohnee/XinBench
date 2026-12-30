"""Read-only audit of the four 05-gaa cases. Run python3 -IBS tests/check_gaa.py.
Reconstruct ESDED data using Decimal, then solve exact combinatorial tasks with Fractions.
All rates use a uniform distribution over feasible designs, never model responses.
"""

import json
import math
import sys
from bisect import bisect_left
from collections import Counter
from decimal import Decimal as D
from decimal import localcontext
from fractions import Fraction as Q
from itertools import combinations, pairwise, product
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from independent import (
    SRC,
    agree,
    digest,
    exact,
    frozen,
    load,
    matrix,
    portfolio,
    require,
)


def raw(idnum, row):
    entry = load(SRC / "gaa.json")[idnum]
    body = (SRC / "gaa" / entry["name"]).read_bytes()
    require(digest(body) == entry["sha256"], idnum + " ESDED hash")
    z = json.loads(body, parse_float=D)
    require(
        all(q in row["provenance"] for q in (entry["url"], z["DOI"], z["Title"])),
        idnum + " provenance",
    )
    return z["Records"]


def resample(record, origin_mv, increment_mv, n):
    # Independent quantization to nearest microvolt / microdecade, then rational interpolation.
    require(len(record["Vgs"]) == len(record["Ids"]) == 100, "raw curve lengths")
    with localcontext() as ctx:
        ctx.prec = 42
        rawxy = {
            round(D(v) * 10**6): round(abs(D(i)).log10() * 10**6)
            for v, i in zip(record["Vgs"], record["Ids"])
        }
    xx = sorted(rawxy)
    require(len(xx) == 100, "multiple samples at one grid point")
    out = []
    for j in range(n):
        x = 1000 * (origin_mv + j * increment_mv)
        require(xx[0] <= x <= xx[-1], "extrapolation")
        right = bisect_left(xx, x)
        if xx[right] == x:
            y = Q(rawxy[x])
        else:
            a, b = xx[right - 1], xx[right]
            y = rawxy[a] + (x - a) * Q(rawxy[b] - rawxy[a], b - a)
        out.append(round(y / 1000))
    return out


def edges(points):
    # Error is zero on sampled vertices. Each interpolation arc can be scored once.
    cache = {}
    for a, b in combinations(range(len(points)), 2):
        slope = Q(points[b] - points[a], b - a)
        errors = [
            math.ceil(abs(points[a] + (j - a) * slope - points[j])) for j in range(a, b)
        ]
        cache[a, b] = max(errors), sum(errors)
    return cache


def active(row, num, origin, inc, n, attr, labels):
    traces = raw(num, row)
    agree([x[attr] for x in traces], labels, num + " order")
    grid = [resample(z, origin, inc, n) for z in traces]
    agree([origin, inc], row["grid"], num + " grid")
    agree(grid[:-1], matrix(row["prompt"].splitlines()[1:3]), num + " visible")
    agree(grid[:-1], row["calibration"], num + " calibration")
    agree(grid[-1], row["hidden"], num + " target")
    cache = [edges(curve) for curve in grid]
    by_key = {}
    training = {}
    for action in combinations(range(1, n - 1), 4):
        segments = list(pairwise((0, *action, n - 1)))
        score = []
        for values in cache:
            err = [values[p] for p in segments]
            score.append(-8 * max(q[0] for q in err) - sum(q[1] for q in err))
        by_key[action] = score[2]
        training[action] = score[0] + score[1]
    require(len(by_key) == math.comb(n - 2, 4), "all four-point actions")
    max_train = max(training.values())
    best = min(x for x in training if training[x] == max_train)
    agree(
        [list(best), by_key[best]],
        [row["calibration_best"], row["calibration_best_test_utility"]],
        num + " calibration selection",
    )
    count = portfolio(row, by_key)
    freq = Counter(by_key.values())
    tied = sum(k for k in freq.values() if k > 1)
    cutoff = sorted(by_key.values(), reverse=True)[count // 10]
    same = sum(math.comb(k, 2) for k in freq.values())
    pairs = math.comb(count, 2)
    good = sum(k for s, k in freq.items() if s >= cutoff)
    top = freq[max(freq)]
    print(
        "  distinct_utilities",
        len(freq),
        "tied_actions",
        f"{tied}/{count}={tied / count:.6%}",
        "two_distinct_actions_tie",
        f"{same}/{pairs}={same / pairs:.6%}",
        "cutoff_tie",
        freq[cutoff],
        "optimal_rate",
        f"{top}/{count}={top / count:.6%}",
        "pass_rate",
        f"{good}/{count}={good / count:.6%}",
        flush=True,
    )
    return count


def bias(row):
    traces = raw("10631393", row)
    agree(
        [x["Dopant+Vds"] for x in traces],
        ["positive+0.5", "positive+0.05", "negative+0.5", "negative+0.05"],
        "bias conditions",
    )
    # Sample the first two traces directly in descending Vgs order.
    data = [
        resample(c, 0, -110, 27) if j < 2 else resample(c, 1350, 95, 27)
        for j, c in enumerate(traces)
    ]
    agree(data, matrix(row["prompt"].splitlines()[1:5]), "bias prompt")
    agree(data, row["series"], "bias private")

    def threshold(v, q, offset):
        for i, (l, h) in enumerate(pairwise(v)):
            if l + offset < q <= h + offset:
                return Q(i) + Q(q - l - offset, h - l)
        raise ValueError("threshold crossing missing")

    result = []
    for high, low, step in [(data[0], data[1], 110), (data[2], data[3], 95)]:
        for q in [-8000, -7000, -6000]:
            # First crossing is nondecreasing in the requested level, regardless of local fluctuations.
            require(
                all(line[0] + 25 < q and max(line) - 25 > q for line in (high, low)),
                "offset bounds",
            )
            corners = [
                step * (threshold(low, q, x) - threshold(high, q, y)) / Q("0.45")
                for x, y in product((-25, 25), repeat=2)
            ]
            result.extend((math.floor(min(corners)), math.ceil(max(corners))))
    exact(row, result)


def slope(row):
    traces = raw("10413891", row)
    require(
        len(traces) == 4
        and str([x["Dielectric thickness scaling"] for x in traces]) in row["prompt"],
        "slope condition labels",
    )
    data = [resample(c, -1200, 140, 29) for c in traces]
    agree(data, matrix(row["prompt"].splitlines()[1:5]), "slope prompt")
    agree(data, row["series"], "slope private")
    eligible = {}
    for index, points in enumerate(data):
        for a, b in combinations(range(len(points)), 2):
            span = b - a
            delta = points[b] - points[a]
            if a > 13 or not 6 <= span <= 14 or delta < 3000:
                continue
            slope = Q(delta, span)
            offsets = {
                k: abs(points[a] + (k - a) * slope - points[k]) for k in range(a + 1, b)
            }
            failed = {k for k, v in offsets.items() if v > 160}
            if len(failed) > 1:
                continue
            residual = sum(offsets.values())
            for j in failed or offsets.keys():
                deviation = (residual - offsets[j]) * span
                require(deviation.denominator == 1, "non-integral E sum")
                eligible[index, a, b, j] = (Q(140000) / slope, -span, int(deviation))
    winner = min(eligible, key=lambda t: (eligible[t], t))
    cost, _, residual = eligible[winner]
    exact(row, [len(eligible), *winner, residual, math.floor(1000 * cost)])


if __name__ == "__main__":
    cases = frozen("05-gaa")
    a = active(cases["GAA-TEMP"], "6897955", -400, 80, 23, "T", ["50", "75", "100"])
    b = active(
        cases["GAA-STRESS"],
        "8863391",
        -1400,
        90,
        25,
        "State",
        ["After hot-carrier stress", "A week later", "After recovery by GIDL"],
    )
    bias(cases["GAA-BIAS"])
    slope(cases["GAA-SLOPE"])
    print(
        "OK 4/4 ESDED keys, 14 original curves, 1400 I-V points,",
        a + b,
        "portfolio utilities. No model results read.",
    )
