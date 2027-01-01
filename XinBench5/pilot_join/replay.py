"""Independent simulation of a fixed submission. All inputs are inert JSON integers."""

import itertools
import json

PUBLIC = ((), (0,), (9,), (6, 15))


class Invalid(ValueError):
    pass


def require(valid, message):
    if not valid:
        raise Invalid(message)


def unique(pairs):
    obj = dict(pairs)
    require(len(obj) == len(pairs), "JSON 键重复")
    return obj


def reject(_):
    raise Invalid("只能提交整数")


def vector(value, n):
    return (
        type(value) is list
        and len(value) == n
        and all(type(i) is int and 0 <= i <= 10**15 for i in value)
    )


def parse(text):
    require(type(text) is str and 0 < len(text) <= 16384, "提交为空或过长")
    a = json.loads(
        text, object_pairs_hook=unique, parse_float=reject, parse_constant=reject
    )
    require(
        type(a) is dict and set(a) == {"plan", "proof", "metric"},
        "仅接受 plan、proof、metric",
    )
    for key, n, m in (("plan", 8, 4), ("proof", 4, 10)):
        v = a[key]
        require(
            type(v) is list and len(v) == n and all(vector(row, m) for row in v),
            key + " 维度或整数范围异常",
        )
    require(vector(a["metric"], 3), "metric 需要三个非负整数")
    return a


def compile_plan(p, plan):
    require(sorted(row[0] for row in plan) == list(range(8)), "下层编号重复或越界")
    require(sorted(row[1] for row in plan) == list(range(8, 16)), "上层编号重复或越界")
    require(
        all(r in (0, 1) and z in (0, 1) for _, _, r, z in plan), "方向或相移不是 0/1"
    )
    require(
        all(sum(line[3] for line in plan[s::2]) == 2 for s in (0, 1)), "每站须延后两次"
    )
    frames = []
    for w in range(4):
        wave = plan[2 * w : 2 * w + 2]
        require(wave[0][3] + wave[1][3] == 1, f"第{w}轮须恰有一站延后")
        trace = [row[:] for row in p["feed"][w]]
        consumption = [0, 0, 0]
        h = l = 0
        active = []
        for s, (i, j, r, z) in enumerate(wave):
            x, y = p["mask"][i], p["mask"][j]
            if r:
                y = (y % 4) * 4 + y // 4
            union, shared = x | y, x & y
            c = shared.bit_count()
            a = (union & 5).bit_count() + c
            b = (union & 10).bit_count() + r
            require(
                union.bit_count() <= 3
                and not shared & p["forbid"][s]
                and a <= 2
                and b <= 2
                and c <= 1,
                f"第{w}轮工位{s}补线约束不符",
            )
            consumption = [old + add for old, add in zip(consumption, (a, b, c))]
            h += (2 * r + z) * 4**s
            l = max(l, 21 + p["delay"][i] + p["delay"][j] + a + 2 * b + 3 * c + 2 * z)
            active.extend([i, j])
            for t, o in enumerate(trace):
                q = (p["phase"][w][s] + t + z) % 4
                u = (q + 1 + 2 * r) % 4
                lo = p["load"][i][q]
                hi = p["load"][j][u]
                o[0] += lo[0] + hi[0] + 19 * a + 11 * c
                o[1] += lo[1] + hi[1] + 13 * b + 9 * z
        require(consumption[2] <= 1, f"第{w}轮桥接冲突")
        frames.append((consumption, h, l, active, trace))
    for k, cap in enumerate(p["limits"]):
        require(sum(f[0][k] for f in frames) <= cap, f"全批资源 {k} 超限")
    return frames


def run(p, plan, events):
    frames = compile_plan(p, plan)
    metric = [0, 0, 0]
    previous = 0
    proof = []
    eventscores = [0] * len(events)
    for consumption, h, l, active, trace in frames:
        flips = previous ^ h
        metric[1] += l + 2 * flips.bit_count() + 3 * int(flips & 10 == 10)
        previous = h
        for d, v in trace:
            metric[2] += (25 * d) ** 2 + (36 * v) ** 2
        best = None
        for index, failure in enumerate(events):
            affected = [k for k in failure if k in active]
            dd = sum(p["stress"][k][0] for k in affected)
            dp = sum(p["stress"][k][1] for k in affected)
            for t, (d, v) in enumerate(trace):
                for rail, score in enumerate((25 * (d + dd), 36 * (v + dp))):
                    eventscores[index] = max(eventscores[index], score)
                    candidate = (-score, t, rail, *affected)
                    if best is None or candidate < best:
                        best = candidate
        proof.append([*consumption, h, l, -best[0], *best[1:]])
    metric[1] += 2 * previous.bit_count() + 3 * int(previous & 10 == 10)
    metric[0] = max(eventscores)
    return metric, proof, eventscores
