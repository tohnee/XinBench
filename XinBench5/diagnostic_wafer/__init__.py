"""Frozen WFR descriptive diagnostics. No grading, fitting to submissions, or receipt access."""
from collections import defaultdict
from fractions import Fraction
from functools import lru_cache
from hashlib import sha256
from itertools import combinations, combinations_with_replacement, permutations
import json
from math import ceil, sqrt
from pathlib import Path
from statistics import fmean

HERE = Path(__file__).resolve().parent
import os
DATA = Path(os.environ.get("XIN5_WAFER", HERE/".operator"))
MANIFEST = "d7150151d4d20b1efaf8da57b3298ef9bb8f750a24673b6ff85cf59e09f79a6b"
SPLITS = ("train", "public", "held")
SITES = ((0, 0), (-3, -2), (2, -3), (-3, 3), (1, -3), (-4, 0), (0, -4),
         (0, 4), (4, 0), (4, -1), (-4, 2), (-4, -1), (-4, 1))


def _verify(path, digest):
    data = path.read_bytes()
    if sha256(data).hexdigest() != digest:
        raise RuntimeError("WFR diagnostic input digest mismatch: " + path.name)
    return data


def _inputs(task):
    # Fresh checks precede every use, including cached finite design searches.
    spec = json.loads(_verify(HERE / "frozen.json", MANIFEST))
    _verify(HERE / "CONTRACT.md", spec["contract_sha256"])
    src = {k: json.loads(_verify(DATA / k, v)) for k, v in spec["inputs"].items()}
    rows = {s: src[s + ".json"][task] for s in SPLITS}
    groups = {s: [entry[0] for entry in src["ledger.json"][s]["etch"]] for s in SPLITS}
    return spec["version"], rows, groups


def _shape(task, p):
    if type(p) is not list or any(type(v) is not int for v in p):
        return False
    if task == "WFR-MASK":
        return len(p) == len(set(p)) == 4 and 0 <= min(p) and max(p) < 13
    if task == "WFR-ALIGN":
        return len(p) == 4 and p == sorted(set(p)) and 0 <= p[0] and p[-1] < 14
    if task == "WFR-BIN":
        return len(p) == 10 and len(set(p)) <= 5 and min(p) >= 0 and max(p) <= 100
    return len(p) == 7 and p[:4] == sorted(p[:4], reverse=True) and 1 <= p[3] <= p[0] <= 15


def _by_lot(vals, groups):
    partition = defaultdict(list)
    for x, lot in zip(vals, groups, strict=True):
        partition[lot].append(x)
    return list(map(fmean, partition.values()))


def _distance(order):
    points = [(0, 0), *(SITES[i] for i in order), (0, 0)]
    return sum(abs(x - a) + abs(y - b) for (x, y), (a, b) in zip(points, points[1:]))


def _mask_loss(p, wafers):
    return [min(w[j] for j in p) for w in wafers]


def _mask_train(vals):
    return fmean(vals) + max(vals)/4


@lru_cache(maxsize=1)
def _routes():
    return {p: min(map(_distance, permutations(p))) for p in combinations(range(13), 4)}


def _mask(p, data, groups):
    distance = _distance(p)
    routes = _routes()
    feasible = [c for c in routes if routes[c] <= 24]
    naive = next(c for c in permutations(range(13), 4) if _distance(c) <= 24)
    fitted = min(feasible, key=lambda c: (_mask_train(_mask_loss(c, data["train"])), routes[c], c))
    minimal = routes[tuple(sorted(p))]
    result = {"route_steps": distance, "excess_steps": max(0, distance - 24),
              "shortest_same_sites_steps": minimal, "avoidable_steps": distance - minimal}
    for split, rows in data.items():
        e = _mask_loss(p, rows)
        averages = _by_lot(e, groups[split])
        mean = fmean(e)
        scores = {c: fmean(_mask_loss(c, rows)) for c in feasible}
        oracle = min(scores.values())
        matched = min((scores[c] for c in feasible if routes[c] <= distance), default=None)
        base = scores[tuple(sorted(naive))]
        result[split] = {
            "wafers": len(e), "lots": len(averages),
            "mean_nm": mean, "worst_nm": max(e),
            "tail20_mean_nm": fmean(sorted(e, reverse=True)[:ceil(len(e)/5)]),
            "worst_lot_mean_nm": max(averages), "lot_macro_mean_nm": fmean(averages),
            "mean_plus_quarter_max_nm": _mask_train(e),
            "naive_mean_nm": base, "gain_vs_naive_nm": base - mean,
            "train_fit_mean_nm": scores[fitted], "gain_vs_train_fit_nm": scores[fitted] - mean,
            "oracle24_mean_nm": oracle, "regret24_nm": mean - oracle if distance <= 24 else None,
            "matched_oracle_mean_nm": matched if distance <= 24 else None,
            "matched_regret_nm": mean - matched if distance <= 24 else None,
        }
    return result


def _centered(x, y, cols):
    d = [x[i] - y[i] for i in cols]
    m = fmean(d)
    return sqrt(fmean((t-m)**2 for t in d))


def _freeze(v):
    return tuple(map(_freeze, v)) if isinstance(v, list) else v


@lru_cache(maxsize=1)
def _geometry(template):
    # Each possible three-point observation appears in eleven designs.
    sep = {k: min(_centered(x, y, k) for x, y in combinations(template, 2))
           for k in combinations(range(14), 3)}
    return {c: min(sep[k] for k in combinations(c, 3)) for c in combinations(range(14), 4)}


@lru_cache(maxsize=2)
def _alignment(template, rows):
    hits = {}
    for k in combinations(range(14), 3):
        hits[k] = tuple(min(range(8), key=lambda j: _centered(w[t], template[j], k)) == t
                        for w in rows for t in range(8))
    hit_totals = {k: sum(v) for k, v in hits.items()}
    accuracy = {c: sum(hit_totals[k] for k in combinations(c, 3))/(32*len(rows))
                for c in _geometry(template)}
    return hits, accuracy


def _align(p, data, groups):
    template = _freeze(data["train"])
    margins = _geometry(template)
    selected = tuple(p)
    naive = tuple(range(4))
    fitted = max(margins, key=margins.get)  # combinations are lexicographic.
    valid = [c for c in margins if margins[c] >= .120]
    result = {"train": {"min_sep_um": margins[selected], "target_slack_um": margins[selected] - .120,
                        "best_sep_um": margins[fitted], "sep_regret_um": margins[fitted] - margins[selected],
                        "naive_sep_um": margins[naive], "sets_meeting_margin": len(valid)}}
    for split in ("public", "held"):
        rows = _freeze(data[split])
        hits, accuracy = _alignment(template, rows)
        outage = [hits[k] for k in combinations(selected, 3)]
        by_missing = list(map(fmean, outage))
        per_case = list(map(fmean, zip(*outage)))
        per_wafer = [fmean(per_case[8*j:8*j+8]) for j in range(len(rows))]
        per_lot = _by_lot(per_wafer, groups[split])
        rate = accuracy[selected]
        best = max(accuracy.values())
        compliant = max(accuracy[c] for c in valid)
        result[split] = {
            "wafers": len(rows), "lots": len(per_lot), "cases": 32*len(rows),
            "accuracy": rate, "worst_lot_accuracy": min(per_lot),
            "worst_wafer_accuracy": min(per_wafer),
            "worst_orientation_accuracy": min(fmean(per_case[i::8]) for i in range(8)),
            "worst_outage_accuracy": min(by_missing),
            "outage_accuracy_range": max(by_missing) - min(by_missing),
            "naive_accuracy": accuracy[naive], "gain_vs_naive": rate - accuracy[naive],
            "train_fit_accuracy": accuracy[fitted], "gain_vs_train_fit": rate - accuracy[fitted],
            "oracle_accuracy": best, "accuracy_regret": best - rate,
            "margin_oracle_accuracy": compliant,
            "margin_regret": compliant - rate if selected in valid else None,
        }
    return result


def _bin_cost(n, b, q):
    # q is an integer percentage. No floating point in the finite optimization.
    return b*(100-q)**2 + (n-b)*q*q


@lru_cache(maxsize=15)
def _quantize(rows, limit):
    order = sorted(range(10), key=lambda j: (Fraction(rows[j][1], rows[j][0]), j))
    options = {}
    for i, j in combinations(range(11), 2):
        n, b = map(sum, zip(*(rows[k] for k in order[i:j])))
        options[i, j] = min((_bin_cost(n, b, q), q) for q in range(101))
    dp = {(0, 0): (0, ())}
    for k in range(1, limit+1):
        for j in range(k, 11):
            dp[k, j] = min((dp[k-1, i][0]+options[i, j][0], dp[k-1, i][1]+(j,))
                           for i in range(k-1, j) if (k-1, i) in dp)
    loss, _, ends = min((dp[k, 10][0], k, dp[k, 10][1]) for k in range(1, limit+1))
    policy = [None]*10
    lo = 0
    for hi in ends:
        q = options[lo, hi][1]
        for k in order[lo:hi]:
            policy[k] = q
        lo = hi
    return loss, tuple(policy)


def _bins(p, data, groups):
    levels = len(set(p))
    fitted = _quantize(_freeze(data["train"]), 5)[1]
    result = {"levels": levels}
    for split, rows in data.items():
        n = sum(a for a, _ in rows)
        scale = 10000*n
        def cost(plan):
            return sum(_bin_cost(a, b, q) for (a, b), q in zip(rows, plan, strict=True))
        value, naive, fitted_cost = cost(p), cost([13]*10), cost(fitted)
        oracle = _quantize(_freeze(rows), 5)[0]
        matched = _quantize(_freeze(rows), levels)[0]
        delta = [a*q-100*b for (a, b), q in zip(rows, p)]
        bias = [v/(100*a) for v, (a, _) in zip(delta, rows)]
        result[split] = {
            "die_count": n, "brier": value/scale,
            "within_group_brier": sum(b*(a-b)/a for a, b in rows)/n,
            "between_group_brier": sum(d*d/a for d, (a, _) in zip(delta, rows))/scale,
            "weighted_group_error": sum(map(abs, delta))/(100*n),
            "worst_group_abs_error": max(map(abs, bias)),
            "worst_group_underestimate": max(0, -min(bias)), "signed_bias": sum(delta)/(100*n),
            "naive_brier": naive/scale, "gain_vs_naive": (naive-value)/scale,
            "train_fit_brier": fitted_cost/scale, "gain_vs_train_fit": (fitted_cost-value)/scale,
            "oracle5_brier": oracle/scale, "regret5": (value-oracle)/scale,
            "matched_oracle_brier": matched/scale, "matched_regret": (value-matched)/scale,
        }
    return result


def _screen(p, rows):
    fr = fh = inspected = full = 0
    for row in rows:
        for j, cutoff in enumerate(p):
            if abs(row[j]) >= cutoff:
                inspected += 5*(j+1)
                fr += int(row[j] < 0 and row[4] == 1)
                fh += int(row[j] > 0 and row[4] == 0)
                break
        else:
            full += 1
            inspected += 25
    return fr, fh, inspected, full


@lru_cache(maxsize=3)
def _policies(rows):
    return {seq[::-1]: _screen(seq[::-1], rows)
            for seq in combinations_with_replacement(range(1, 16), 4)}


def _lot(p, data, groups):
    policies = {s: _policies(_freeze(rows)) for s, rows in data.items()}
    train = policies["train"]
    selected = tuple(p[:4])
    audit = train[selected][:3]
    result = {"audit_match": audit == tuple(p[4:])}
    eligible = [(n, a+b, q) for q, (a,b,n,_) in train.items()
                if max(a,b) <= 2 and n*2 <= 27*len(data["train"])]
    fitted = min(eligible)[2]
    for split, rows in data.items():
        candidates = policies[split]
        fr, fh, n, full = candidates[selected]
        m = len(rows)
        flagged = sum(r[-1] for r in rows)
        err = fr + fh
        best_errors = min(a+b for a,b,c,_ in candidates.values() if c <= n)
        best_cost = min(c for a,b,c,_ in candidates.values() if a <= fr and b <= fh)
        stats = {
            "lots": m, "mean_wafers": n/m, "total_wafers": n,
            "saved_vs_full_fraction": (25*m-n)/(25*m), "full_inspection_fraction": full/m,
            "false_release": fr, "false_hold": fh,
            "false_release_rate": fr/m, "false_hold_rate": fh/m,
            "larger_error_rate": max(fr,fh)/m, "error_rate": err/m,
            "conditional_false_release_rate": fr/flagged if flagged else None,
            "conditional_false_hold_rate": fh/(m-flagged) if m > flagged else None,
            "extra_errors_vs_full": err,
            "matched_oracle_errors": best_errors, "error_regret_lots": err-best_errors,
            "matched_oracle_total_wafers": best_cost, "avoidable_wafers": n-best_cost,
            "avoidable_wafers_per_lot": (n-best_cost)/m,
        }
        for key, q in (("naive", (1,1,1,1)), ("train_fit", fitted)):
            a, b, c, _ = candidates[q]
            stats.update({
                key+"_error_rate": (a+b)/m, key+"_mean_wafers": c/m,
                "error_gain_vs_"+key: (a+b-err)/m, "wafer_gain_vs_"+key: (c-n)/m,
            })
        result[split] = stats
    return result


def _rounded(value):
    if isinstance(value, dict):
        return {k: _rounded(v) for k, v in value.items()}
    if type(value) is float:
        return round(value, 10)
    return value


DIAGNOSTICS = {"WFR-MASK": _mask, "WFR-ALIGN": _align, "WFR-BIN": _bins, "WFR-LOT": _lot}


def grade(id, raw_answer):
    """Descriptive aggregates only. Invalid data and malformed submissions stay distinct."""
    fn = DIAGNOSTICS[id]
    version, data, groups = _inputs(id)
    meta = {"id": id, "version": version}
    if type(raw_answer) is not str or len(raw_answer) > 2048:
        return {**meta, "status": "invalid_schema"}
    try:
        p = json.loads(raw_answer)
    except (ValueError, RecursionError, OverflowError):
        return {**meta, "status": "invalid_json"}
    if not _shape(id, p):
        return {**meta, "status": "invalid_schema"}
    return {**meta, "status": "ok", **_rounded(fn(p, data, groups))}
