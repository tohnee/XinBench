"""Post-hoc stress protocol. Isolated from all main boards."""

import json
import hashlib
import os
import importlib.util
import functools
from pathlib import Path

DIR = Path(__file__).resolve().parent
ROOT = DIR.parents[1]
DATA = DIR / "stress_data"
PRIV = Path(os.environ.get("XIN4_STRESS_PRIVATE", ROOT / "private-xinbench/v4/stress"))
DB = Path(os.environ.get("DRAM_BENCH", ROOT / "dram-bench"))
IO = [
    [0, "WR", "A", 0],
    [7, "RD", "G", 1],
    [18, "RD", "B", 1],
    [80, "RD", "A", 0],
    [118, "WR", "H", 2],
    [143, "WR", "B", 2],
    [159, "RD", "A", 1],
    [200, "WR", "G", 1],
    [215, "RD", "H", 2],
    [112, "REFab", "*", 0],
]
PREC = [(0, 3), (3, 6), (1, 7), (2, 5), (4, 8), (1, 4), (2, 6), (0, 5)]
CAL = [
    (3, 520, []),
    (3, 520, [[0, 17], [90, 149], [255, 312], [1210, 1294], [1478, 1570]]),
    (8, 680, []),
    (8, 680, [[36, 78], [200, 247], [315, 361], [2500, 2640], [2788, 2871]]),
]
SKUS = [
    10,
    11,
    13,
    14,
    16,
    17,
    18,
    19,
    20,
    21,
    22,
    27,
    28,
    29,
    30,
    32,
    33,
    36,
    38,
    39,
    41,
    42,
    48,
    49,
    50,
    51,
    52,
    53,
]
ORDERS = [
    [12, 24, 135000, 68000, 188000, 1850000, 2000000],
    [16, 28, 163000, 70000, 247000, 2450000, 2120000],
    [12, 24, 147000, 64500, 212000, 2220000, 1670000],
]
SCEN = [[0, 1, 2, 3], [1, 2, 3], [0, 2, 3], [0, 1, 3], [0, 1, 2], [0, 2], [1, 3]]
COEF = [99, 94, 97, 91]


def sha(data):
    return hashlib.sha256(data).hexdigest()


def dump(obj):
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def lock(path):
    return json.loads((DIR / "control_data" / path).read_text())


@functools.lru_cache
def engine():
    p = DB / "tools/v24/timing.py"
    if (
        sha(p.read_bytes())
        != "de51704d3e054a19f4b6a124df825b9acdeeb86c9411ba0b509456a578ad32b4"
    ):
        raise RuntimeError("wrong v24")
    spec = importlib.util.spec_from_file_location("stress_v24", p)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod, list(mod.profiles())


@functools.lru_cache
def table():
    tbl = lock("inputs.json")["CTL-DREAM"]
    if (
        sha(dump(tbl).encode())
        != lock("evidence.json")["results"]["CTL-DREAM"]["table_sha256"]
    ):
        raise RuntimeError("wrong design table")
    subset = {i: tbl[i] for i in SKUS}
    if (
        sha(dump(subset).encode())
        != "274c65cc61babbf0d87e510bf1f7aef966b812e3237fa8bf18eb93e61c59de25"
    ):
        raise RuntimeError("subset drift")
    return subset


def valid(order):
    return (
        sorted(order) == list(range(10))
        and 4 <= order.index(9) <= 7
        and all(order.index(i) < order.index(j) for i, j in PREC)
    )


def sched(order, case):
    m, pp = engine()
    p, deadline, stall = CAL[case]
    job = dict(track="controller", requests=[IO[i] for i in order], blocked=stall)
    trace = m.schedule(pp[p], job)
    finish = [a for a, b, *_ in trace if b in ("RD", "WR", "REFab")]
    refresh = finish[order.index(9)]
    wait = [s - IO[i][0] for i, s in zip(order, finish, strict=True) if i != 9]
    return ([refresh, max(wait), sum(wait)], refresh <= deadline, trace, job)


def thermal(ids, idx):
    t = table()
    cap, dies, p, bound, h, rail0, rail1 = ORDERS[idx]
    c, d, b, w, l = zip(*(t[i] for i in ids))
    if (
        sum(d) > dies
        or sum(w) > p
        or max(l) > bound
        or min(c[0] + c[2], c[1] + c[3]) < cap
    ):
        return None
    # Ring adjacency. 0+1 and 2+3 share separate uplinks.
    q = [4 * w[i] + w[i - 1] + w[(i + 1) % 4] for i in range(4)]
    peak = max(q)
    if peak > h:
        return None
    a, b1, c1, d1 = [x * y // 100 for x, y in zip(b, COEF, strict=True)]
    u = min(rail0, a + b1)
    v = min(rail1, c1 + d1)
    e, f, g, j = min(rail0, a), min(rail0, b1), min(rail1, c1), min(rail1, d1)
    bw = [u + v, f + v, e + v, u + j, u + g, e + g, f + j]
    return [min(bw[5:]), min(bw[1:5]), bw[0], peak, sum(w)]


def rank(ids, cert):
    x, y, z, a, b = cert
    return -x, -y, -z, a, b, tuple(ids)


def tasks():
    return json.loads((DATA / "tasks.json").read_bytes())


def unambiguous(pairs):
    d = dict(pairs)
    if len(d) != len(pairs):
        raise ValueError
    return d


def ints(x, n):
    return (
        type(x) is list
        and len(x) == n
        and all(type(i) is int and 0 <= i <= 100000000 for i in x)
    )


def result(v, t):
    return {"pass": v, "feedback": t}


def grade(id, answer, public):
    if id not in ("ST-FIFO", "ST-STACK") or type(public) is not bool:
        return result(None, "unknown")
    try:
        if type(answer) is not str or len(answer) > 4096:
            raise ValueError
        a = json.loads(answer, object_pairs_hook=unambiguous)
        if type(a) is not dict:
            raise ValueError
        if id == "ST-FIFO":
            if (
                set(a) != {"order", "cert"}
                or not ints(a["order"], 10)
                or not valid(a["order"])
                or type(a["cert"]) is not list
                or len(a["cert"]) != 4
                or not all(ints(s, 3) for s in a["cert"])
            ):
                raise ValueError
            for i in [0, 2] if public else range(4):
                c, f, _, _ = sched(a["order"], i)
                if not f or c != a["cert"][i]:
                    return result(
                        False,
                        ("无停顿日历 " + str(i) + " 刷新逾期或证书有误")
                        if public
                        else "终验拒绝",
                    )
        else:
            if (
                set(a) != {"plans"}
                or type(a["plans"]) is not list
                or len(a["plans"]) != 3
            ):
                raise ValueError
            for j, row in enumerate(a["plans"]):
                if (
                    not ints(row, 9)
                    or len(set(row[:4])) != 4
                    or not set(row[:4]) <= set(SKUS)
                ):
                    raise ValueError
                c = thermal(row[:4], j)
                if c != row[4:]:
                    return result(
                        False,
                        ("订单 " + str(j) + " 违反硬约束或证书有误")
                        if public
                        else "终验拒绝",
                    )
        if public:
            return result(True, "公开部分通过，未验证全局最优性")
        raw = (PRIV / "best.json").read_bytes()
        if (
            sha(raw)
            != "881654275f2690d0639f243a207a5a1eb3d2f88b56f49dbb750a13ed313e4390"
        ):
            raise RuntimeError
        ok = a == json.loads(raw)[id]
        return result(ok, "终验通过" if ok else "终验拒绝")
    except (ValueError, TypeError, RecursionError, OverflowError):
        return result(False, "格式、整数约束、依赖或编号错误")
    except (OSError, ImportError, RuntimeError, KeyError):
        return result(None, "缺失或变更的冻结材料")
