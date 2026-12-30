"""Read-only cross-check. Rebuild all eight cases without builders, grader or result files.
Run: python3 -IBS tests/independent.py
"""

import csv
import hashlib
import json
import math
import re
import statistics
from collections import Counter, defaultdict
from decimal import Decimal as D
from fractions import Fraction as F
from itertools import combinations
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "sources"


def require(ok, label):
    if not ok:
        raise ValueError(label)


def digest(x):
    if not isinstance(x, bytes):
        x = json.dumps(
            x,
            sort_keys=True,
            separators=(",", ":"),
            ensure_ascii=False,
            allow_nan=False,
        ).encode()
    return hashlib.sha256(x).hexdigest()


def load(path):
    def unique(pairs):
        d = dict(pairs)
        require(len(d) == len(pairs), "duplicate JSON key")
        return d

    return json.loads(path.read_bytes(), object_pairs_hook=unique)


def frozen(stage):
    p = ROOT / "data" / stage
    lock = load(p / "lock.json")
    link = lock["binding"]
    require(link["stage"] == stage and lock["digest"] == digest(link), stage + " lock")
    public = load(p / "questions.json")
    private = load(p / "key.json")
    require(
        digest(public) == link["public"] and digest(private) == link["private"],
        stage + " hashes",
    )
    require(
        public == [{"id": row["id"], "prompt": row["prompt"]} for row in private]
        and [r["id"] for r in public] == link["ids"],
        stage + " prompt mismatch",
    )
    require(len(set(link["ids"])) == len(public) == 4, stage + " size")
    return {row["id"].removeprefix("XB2-"): row for row in private}


def source(name):
    path = SRC / (name + ".csv")
    meta = load(SRC / ("hardware.json" if name in ("6t", "10t") else "sem.json"))[name]
    require(meta["sha256"] == digest(path.read_bytes()), name + " CSV")
    with path.open(encoding="utf8", newline="") as f:
        yield from csv.DictReader(f)


def matrix(rows):
    return [list(map(int, l.split(","))) for l in rows]


def agree(a, b, who):
    require(
        digest(a) == digest(b), f"{who}: computed={str(a)[:190]}, frozen={str(b)[:190]}"
    )


def exact(row, ans):
    agree(ans, row["answer"], row["id"])
    print(row["id"], "OK exact", ans)


def portfolio(row, u):
    # Rank by the number strictly above each value, keeping the whole cutoff tie.
    stored = row["utilities"]
    lookup = {",".join(map(str, q)): v for q, v in u.items()}
    require(lookup.keys() == stored.keys(), row["id"] + " feasible set")
    for name, value in lookup.items():
        require(
            type(stored[name]) is int and value == stored[name],
            f"{row['id']} {name}: utility {value} != {stored[name]}",
        )
    counts = Counter(u.values())
    top = max(counts)
    best = min(k for k, v in u.items() if v == top)
    agree(list(best), row["answer"], row["id"] + " answer")
    agree(counts[top], row["optima"], row["id"] + " tied maxima")
    passed = 0
    for val in sorted(counts, reverse=True):
        if 10 * passed > len(u):
            break
        passed += counts[val]
        cutoff = val
    require(row["random_pass"] == passed / len(u), row["id"] + " cutoff tie")
    print(
        row["id"],
        "OK feasible",
        len(u),
        "optimum",
        top,
        "answer",
        best,
        "ties",
        counts[top],
        "cutoff",
        cutoff,
        "pass_count",
        passed,
        flush=True,
    )
    return len(u)


def geometry(t):
    selected = {}
    for lineno, x in enumerate(source(t), 2):
        if x["valid_design"] != "True":
            continue
        nm = [
            round(D(x[col]) * 10**9)
            for col in ("pu_width", "pd_width", "pg_width", "cell_length")
        ]
        suffix = "".join(x[k][-1] for k in ("pu_model", "pd_model", "pg_model"))
        geom = (int(x["rows"]), int(x["cols"]), *nm, suffix)
        if geom in selected:
            continue
        response = [
            round(D(x[name]) * factor)
            for name, factor in zip(
                (
                    "read_snm",
                    "hold_snm",
                    "write_snm",
                    "raw_read_delay",
                    "raw_write_delay",
                    "area_um2",
                ),
                (1000, 1000, 1000, 10**12, 10**12, D(".001")),
            )
        ]
        selected[geom] = (lineno, list(geom), response)
    return sorted(selected.values(), key=lambda z: digest([t, z[0], "xb2-sram"]))[:167]


def margins(y, limits):
    # Use exact rational ratios instead of numerator integer-division code.
    return [
        math.floor((F(actual, goal) - 1) * direction)
        for actual, goal, direction in zip(y, limits, [100, 100, 100, -100, -100, -100])
    ]


def sram(q):
    n = 0
    for t in ("6t", "10t"):
        raw = geometry(t)
        lib = q[f"SRAM-{t}-LIB"]
        r = q[f"SRAM-{t}-BLIND"]
        agree(
            [line for line, x, y in raw],
            lib["lines"] + r["calibration"] + r["lines"],
            t + " source order",
        )
        text = lib["prompt"].splitlines()
        budget = int(re.search(r"不超过 (\d+)", text[0])[1])
        visible = matrix(text[1:25])
        spec = matrix(text[26:44])
        agree(
            [[i, x[0], *y] for i, (_, x, y) in enumerate(raw[:24])],
            visible,
            t + " visible geometry",
        )
        agree([budget, spec], [lib["budget"], lib["scenarios"]], t + " scenarios")
        # Precompute bottleneck point margins. Combine columns with a four-source max.
        bottleneck = [[min(margins(v[2:], s[1:])) for s in spec] for v in visible]
        u = {}
        for ids in combinations(range(len(visible)), 4):
            if (
                len({visible[i][1] for i in ids}) < 3
                or sum(visible[i][7] for i in ids) > budget
            ):
                continue
            envelope = list(map(max, zip(*(bottleneck[i] for i in ids))))
            floor = min(envelope)
            val = 12 * floor
            for i, x in enumerate(envelope):
                val += spec[i][0] * (
                    (40 if x >= 0 else 0) + statistics.median((-25, x, 20))
                )
            u[ids] = val
        n += portfolio(lib, u)
        prompt = r["prompt"].splitlines()
        limits = list(
            map(int, re.search(r"门限 \[([\d, ]+)\]", prompt[0])[1].split(","))
        )
        agree(limits, r["limits"], t + " limits")
        train = raw[24:144]
        test = raw[144:]
        agree(
            [",".join(map(str, x + y)) for _, x, y in train],
            prompt[2:122],
            t + " calibration",
        )
        agree(
            [",".join(map(str, [j] + x)) for j, (_, x, y) in enumerate(test)],
            prompt[123:146],
            t + " candidate",
        )
        agree([y for _, x, y in test], r["response"], t + " hidden measurements")
        values = []
        for _, x, y in test:
            a = margins(y, limits)
            values.append(
                (80 if all(v >= 0 for v in a) else 0)
                + max(min(a), -60)
                + sum(statistics.median((-20, b, 20)) for b in a)
            )
        u = {
            (i, j, k): values[i] + values[j] + values[k]
            for k in range(len(test))
            for j in range(k)
            for i in range(j)
        }
        n += portfolio(r, u)
    return n


def policies(prefix=(), left=7):
    # Constrained recursion rather than scanning the 5**7 product.
    slots = 7 - len(prefix)
    if slots == 0:
        if left == 0 and sum(prefix) > 0:
            yield prefix
        return
    if left > slots * 3:
        return
    for v in range(-1, 4):
        if abs(v) <= left:
            yield from policies(prefix + (v,), left - abs(v))


def individual(case):
    d = int(case["gt_px"]) + int(case["pred_px"])
    dice = F(2 * int(case["inter_px"]), d) if d else F(1)
    require(0 <= dice <= 1, "Dice out of bounds")
    return math.floor(100 * (1 - dice)) + sum(
        p for lim, p in [(F(1, 2), 15), (F(4, 5), 6), (F(9, 10), 2)] if dice < lim
    )


def evaluate(weights, features, cap):
    # Independent order statistic over repeated per-image scores and one tie probability.
    scores = {
        mask: sum(weights[j] for j, c in enumerate(mask) if c == "1")
        for mask in features
    }
    points = [scores[mask] for mask in scores for _ in range(features[mask][0])]
    edge = sorted(points)[len(points) - cap]
    head = sum(n for mask, (n, _) in features.items() if scores[mask] > edge)
    chance = F(cap - head, points.count(edge))
    sure = sum(cost for mask, (_, cost) in features.items() if scores[mask] > edge)
    tied = sum(cost for mask, (_, cost) in features.items() if scores[mask] == edge)
    return math.floor(1000 * (sure + chance * tied))


def keyed(records):
    result = {}
    for z in records:
        k = z["filename"]
        require(k not in result, "duplicate filename " + k)
        result[k] = z
    return result


def sem(q):
    split = keyed(source("splits"))
    groups = defaultdict(list)
    for f, z in split.items():
        groups[z["group_id"]].append(f)
    require(
        len(split) == 4591
        and all(
            len({split[f]["split"] for f in group}) == 1 for group in groups.values()
        ),
        "split leakage",
    )
    models = [keyed(source("phase1_scores")), keyed(source("phase2_scores"))]
    cnn = keyed(
        x
        for x in source("phase4_predictions")
        if x["model"] == "cnn" and x["variant"] == "original"
    )
    require(
        set(models[0]) == set(models[1]) == set(split), "segmentation filename sets"
    )
    inputs = []
    for fname, z in split.items():
        if z["split"] == "train":
            continue
        a, b, c = models[0][fname], models[1][fname], cnn[fname]
        require(
            all(
                x["split"] == z["split"] and x["label"] == z["label"] for x in [a, b, c]
            )
            and a["gt_px"] == b["gt_px"],
            "metadata " + fname,
        )
        l, h = int(a["pred_px"]), int(b["pred_px"])
        flags = [
            l < 370,
            0 < h < 520,
            D(abs(l - h)) > D("0.2") * max(l, h),
            l > 4200 or h > 4200,
            D(b["max_prob"]) < D(".98"),
            D(c["p_3"]) < D(".9"),
            D(c["p_6"]) > D(".8"),
        ]
        mask = "".join("1" if x else "0" for x in flags)
        inputs.append((z["split"], mask, individual(a), individual(b)))
    require(
        Counter(i[0] for i in inputs) == {"val": 689, "test": 688}, "SEM split counts"
    )
    total = 0
    candidates = list(policies())
    for j, tag in enumerate("AB", 2):
        case = q["SEM-TRIAGE-" + tag]
        lines = case["prompt"].splitlines()
        cap = int(re.search(r"前 (\d+) 张", lines[-2])[1])
        agree(cap, case["capacity"], "capacity")
        hist = {}
        for group in ("val", "test"):
            bymask = defaultdict(list)
            for data in inputs:
                if data[0] == group:
                    bymask[data[1]].append(data[j])
            hist[group] = {
                mask: (len(vals), sum(vals)) for mask, vals in bymask.items()
            }
        display = [
            ",".join(
                map(
                    str,
                    [m, *hist["val"].get(m, (0, 0)), hist["test"].get(m, (0, 0))[0]],
                )
            )
            for m in sorted(set(hist["val"]) | set(hist["test"]))
        ]
        agree(display, lines[1:-2], "SEM public counts and gains")
        agree(
            [[m, *hist["test"][m]] for m in sorted(hist["test"])],
            case["hidden"],
            "SEM hidden measurements",
        )
        calib = min(candidates, key=lambda a: (-evaluate(a, hist["val"], cap), a))
        u = {choice: evaluate(choice, hist["test"], cap) for choice in candidates}
        agree(
            [list(calib), u[calib]],
            [case["calibration_best"], case["calibration_best_test_utility"]],
            "SEM calibration",
        )
        total += portfolio(case, u)
    audit_ecd(q["SEM-ECD"], split)
    audit_groups(q["SEM-LEAK"], groups, split)
    return total


def audit_ecd(case, split):
    source_areas = defaultdict(dict)
    for r in source("phase3_measurements"):
        k = r["filename"]
        if split[k]["split"] == "val":
            source_areas[k][r["source"]] = int(D(r["main_area_px"] or 0))
    fields = ["expert_eroded_1px", "expert", "expert_dilated_1px", "classical", "unet"]
    chosen = sorted(
        [f for f, g in source_areas.items() if all(g.get(k, 0) > 0 for k in fields)],
        key=lambda f: digest([f, "metrology"]),
    )[:30]
    rows = matrix(case["prompt"].splitlines()[1:-1])
    agree(chosen, case["images"], "SEM images")
    agree(
        [[source_areas[i][x] for x in fields] for i in chosen], rows, "SEM region areas"
    )
    bins = Counter()
    signature = 0
    errors = []
    for line, (l, g, u, x, y) in enumerate(rows, 1):
        if not 0 < l <= g <= u <= 2 * l:
            continue
        ok = [F(a, l) >= F(9, 10) ** 2 and F(a, u) <= F(11, 10) ** 2 for a in [x, y]]
        bins[tuple(ok)] += 1
        signature += line * (int(ok[1]) - int(ok[0]))
        errors.append(int(abs(F(x, g) - 1) * 100) - int(abs(F(y, g) - 1) * 100))
    exact(
        case,
        [
            len(rows) - len(errors),
            bins[True, True],
            bins[True, False],
            bins[False, True],
            bins[False, False],
            signature,
            statistics.median_low(errors),
        ],
    )


def audit_groups(case, groups, split):
    vals = matrix(case["prompt"].splitlines()[1:-1])
    original = Counter()
    mandatory = [g for g, v in groups.items() if len(v) > 1]
    extra = sorted(
        (
            g
            for g, v in groups.items()
            if len(v) == 1 and split[v[0]]["label"] in "12346"
        ),
        key=lambda g: digest([g, "fresh"]),
    )[:32]
    for g in mandatory + extra:
        for fname in groups[g]:
            original[
                int(g),
                int(split[fname]["label"]),
                int(digest([fname, "stage"])[:5], 16) % 3,
            ] += 1
    require(original == Counter(map(tuple, vals)), "SEM staged rows")
    # Maximize saved cost, tie by lowest destination. Retain per-image label identities.
    stay = defaultdict(Counter)
    penalty = (1, 3, 6)
    for group, _, old in vals:
        stay[group][old] += penalty[old]
    new = {g: min(tbl, key=lambda x: (-tbl[x], x)) for g, tbl in stay.items()}
    moved = [(g, s) for g, _, s in vals if new[g] != s]
    labels = Counter(label for g, label, s in vals if new[g] == 2)
    exact(
        case,
        [
            sum(len(t) > 1 for t in stay.values()),
            len(moved),
            sum(penalty[s] for g, s in moved),
            sum(g * (new[g] + 1) for g, s in moved),
            *[labels[j] for j in range(1, 7)],
        ],
    )


if __name__ == "__main__":
    m = sram(frozen("01-sram"))
    k = sem(frozen("02-sem"))
    print(
        "OK 8/8 keys,",
        m + k,
        "portfolio utilities,",
        m,
        "SRAM and",
        k,
        "SEM. No model results read.",
    )
