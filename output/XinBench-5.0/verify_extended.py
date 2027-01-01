"""Extended, offline consistency checks for the XinBench 5.0 release.

Use alongside verify.py. This recomputes the matched statistics and checks
published measurements against the recorded snapshot. It cannot regenerate
measurements from redacted designs or authenticate provider billing.
"""

import argparse
import csv
import hashlib
import json
import math
from datetime import datetime
from pathlib import Path

ARMS = ("astra_closed", "astra_agent", "glm54_closed", "glm54_agent")
PAIRS = ((0, 1), (2, 3), (0, 2), (1, 3))
# Anchors for the non-reconstructible rows, e.g. per-corner hit counts.
# Compare normalized row content, independent of CSV row ordering and encoding.
SNAPSHOT = {
    "stress-pvt": "43a7c297f57279e2b8dbbcc695111dbcd867327167c1b22a32014ae2272999c6",
    "stress-wafer": "0ac55c3baa5df4d19a5cd8b4e6a66aa0b92b7c09adf83ad945edaa9a892ad623",
    "overtime": "56d0d22e34372c9b16fd6c17f1e8e043d4508c07fe9fbc461c488ca5ee2a2ba9",
    "usage": "fc6e7615d1aa8e96ccbd66687ce42ef016d6168675c6fe46d9ed082f73c0bb35",
}


def check(ok, issue):
    if not ok:
        raise ValueError(issue)


def index(rows, *fields):
    result = {}
    for row in rows:
        key = tuple(row[f] for f in fields)
        check(all(key) and key not in result, "empty or duplicate key " + str(key))
        result[key] = row
    return result


def rows(root, name):
    with (root / (name + ".csv")).open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream)
        keys = reader.fieldnames or []
        check(keys and len(set(keys)) == len(keys), name + " header")
        data = list(reader)
    check(all(None not in r and None not in r.values() for r in data), name + " width")
    return data


def anchor(name, records):
    fields = [
        json.dumps(
            {k: v for k, v in row.items() if k not in {"started", "finished"}},
            sort_keys=True,
            separators=(",", ":"),
        )
        for row in records
    ]
    digest = hashlib.sha256("\n".join(sorted(fields)).encode()).hexdigest()
    check(digest == SNAPSHOT[name], name + " measurement snapshot changed")


def cohorts(root, ledger):
    roster = rows(root, "roster")
    ids = {q["id"] for q in roster}
    check(len(roster) == len(ids) == 100, "roster")
    check(set(ledger) == {(i, *a.split("_")) for i in ids for a in ARMS}, "coverage")
    scores = {}
    for i in ids:
        group = [ledger[(i, *a.split("_"))] for a in ARMS]
        values = [float(q["score"]) if q["score"] else None for q in group]
        check(all(x in (0, 0.5, 1, None) for x in values), "invalid score")
        scores[i] = values
    # Recreate the release taxonomy directly from the roster and ID prefixes.
    old = {q["id"] for q in roster if q["suite"] in {"legacy", "anchor"}}
    originals = {q["id"] for q in roster if q["suite"] == "original"}
    new = ids - old - originals

    def subset(*prefixes):
        return {i for i in new if i.startswith(prefixes)}

    groups = {
        "主集": ids,
        "旧版锚题": old,
        "新增历史原题": originals,
        "新编工程题": new,
        "P0 已准入": {"LD-475", "LD-491", "LD-446", "AXI-DIAG", "HBM-SDC", "DEV-IV"},
        "DRAM 器件和调度": subset("D-"),
        "量产测试代理": subset("CP-", "FT-"),
        "晶圆及工厂决策": subset("FAB-", "WFR-"),
        "HBM 封装代理": subset("PKG-"),
        "电路与竞赛衍生": subset("XB5-CKT-", "EDA-"),
    }
    check(
        list(map(len, groups.values())) == [100, 41, 12, 47, 6, 6, 3, 6, 6, 14],
        "cohorts",
    )
    quad, pairs = {}, {}
    for label, items in groups.items():
        full = [scores[i] for i in items if None not in scores[i]]
        quad[label,] = dict(
            items=len(items),
            matched=len(full),
            all_full=sum(min(q) == 1 for q in full),
            all_zero=sum(max(q) == 0 for q in full),
            same_partial=sum(set(q) == {0.5} for q in full),
            divergent=sum(len(set(q)) > 1 for q in full),
            **dict(zip(ARMS, map(sum, zip(*full)))),
        )
        for left, right in PAIRS:
            a = [(scores[i][left], scores[i][right]) for i in items]
            b = [(x, y) for x, y in a if x is not None and y is not None]
            pairs[label, ARMS[left], ARMS[right]] = {
                "n": len(b),
                "left_points": sum(x for x, y in b),
                "right_points": sum(y for x, y in b),
                "improved": sum(y > x for x, y in b),
                "same": sum(y == x for x, y in b),
                "worse": sum(y < x for x, y in b),
            }

    outcomes = {}
    for arm in ARMS:
        a = [
            r
            for r in ledger.values()
            if r["model"] + "_" + r["mode"] == arm and r["score"]
        ]
        b = [r for r in a if r["mode"] == "agent"]
        outcomes[arm,] = {
            "decided": len(a),
            "full": sum(float(r["score"]) == 1 for r in a),
            "partial": sum(float(r["score"]) == 0.5 for r in a),
            "judge_zero": sum(
                float(r["score"]) == 0 and r["status"] in ("complete", "reused")
                for r in a
            ),
            "budget_zero": sum(r["status"] == "over_budget" for r in a),
            "format_zero": sum(r["status"] == "invalid_output" for r in a),
            "call_zero": sum(r["status"] == "excess_calls" for r in a),
            "tool_used": sum(int(r["probes"] or 0) > 0 for r in b),
            "tool_unused": sum(r["probes"] == "0" for r in b),
            "tool_unknown": sum(r["probes"] == "" for r in b),
        }

    def compare(data, fields, expected, label):
        actual = index(data, *fields)
        check(actual.keys() == expected.keys(), label + " row keys")
        for k, vals in expected.items():
            check(set(actual[k]) == set(fields) | set(vals), label + " header")
            for column, value in vals.items():
                check(float(actual[k][column]) == value, f"{label} {k} {column}")

    compare(rows(root, "diagnostics"), ["cohort"], quad, "diagnostics")
    compare(
        json.loads((root / "summary.json").read_bytes())["diagnostics"],
        ["cohort"],
        quad,
        "summary",
    )
    compare(rows(root, "matched"), ["cohort", "left", "right"], pairs, "matched")
    compare(rows(root, "outcomes"), ["arm"], outcomes, "outcomes")
    check(
        quad["主集",]["matched"] == 99 and quad["新编工程题",]["divergent"] == 24,
        "v5.0 pair totals",
    )


def usage(root, ledger):
    fields = ("id", "model", "mode")
    u = index(rows(root, "usage"), *fields)
    rc = index(json.loads((root / "receipts.json").read_bytes()), *fields)
    fresh = {k for k, r in ledger.items() if r["source"] == "v5"}
    check(u.keys() == rc.keys() == fresh and len(fresh) == 248, "new receipts")
    calls, turns = [], []
    for k, r in u.items():
        z, proof = ledger[k], rc[k]
        for field in ("receipt", "status", "score", "seconds", "probes"):
            check(r[field] == z[field], "usage link " + field)
        check(
            r["group"] == z["suite"] and r["total_tokens"] == z["tokens"],
            "usage metadata",
        )
        check(
            proof["receipt"] == z["receipt"] and proof["status"] == z["status"],
            "receipt link",
        )
        used, out = int(r["total_tokens"]), int(r["output_tokens"])
        check(0 <= out <= used and used > 0, "tokens")
        check(
            proof["usage"] == {"totalTokens": used, "outputTokens": out},
            "receipt token counts",
        )
        check(
            (used > 196608 or out > 65536) == (r["status"] == "over_budget"),
            "token limit",
        )
        if "started" in r or "finished" in r:
            elapsed = datetime.fromisoformat(r["finished"]) - datetime.fromisoformat(
                r["started"]
            )
            check(abs(elapsed.total_seconds() - float(r["seconds"])) <= 1, "duration")
        check(0 < float(r["seconds"]) <= 1800, "wall clock limit")
        probes = int(r["probes"])
        check(0 <= probes <= (6 if k[2] == "agent" else 0), "probe limit")
        c = proof["calls"]
        if k[1] == "astra":
            check(
                not c and r["contacts"] == "1" and not r["http_ok"] and proof["turn"],
                "Astra turn",
            )
            turns.append(proof["turn"])
        else:
            check(
                len(c) == probes + 1 == int(r["contacts"]) == int(r["http_ok"]),
                "GLM contacts",
            )
            check(
                sum(x["tokens"] for x in c) == used
                and sum(x["output"] for x in c) == out,
                "GLM usage",
            )
            for step, x in enumerate(c):
                check(
                    x["http"] == 200 and x["step"] == step and x["model"] == "glm-5.4",
                    "GLM response",
                )
                check(x["effort_echo"] is None, "unexpected effort echo")
            calls.extend(c)
    check(len(turns) == len(set(turns)) == 106, "Astra turn count")
    for field in ("request", "response"):
        check(len(calls) == len({x[field] for x in calls}) == 345, "GLM " + field)
    ot = index(rows(root, "overtime"), *fields)
    check(
        ot.keys() == {k for k in fresh if u[k]["status"] == "over_budget"}
        and len(ot) == 12,
        "over budget",
    )
    for k, r in ot.items():
        t = u[k]
        check(float(r["official"]) == float(t["score"]) == 0, "changed official score")
        check(
            (r["tokens"], r["output"], r["receipt"], r["probes"])
            == (t["total_tokens"], t["output_tokens"], t["receipt"], t["probes"]),
            "overtime evidence",
        )
        if rc[k]["answer"]:
            check(
                r["diagnostic"] == "offline_only"
                and float(r["unscored_verdict"]) in (0, 1),
                "offline replay",
            )
        else:
            check(
                r["diagnostic"] == "no_retained_final" and r["unscored_verdict"] == "",
                "no final",
            )
    anchor("usage", u.values())
    anchor("overtime", ot.values())


def stress(root, ledger):
    fields = ("id", "model", "mode")
    pvt = index(rows(root, "stress-pvt"), *fields)
    wafer = index(rows(root, "stress-wafer"), *fields, "metric")
    for r in (*pvt.values(), *wafer.values()):
        z = ledger[tuple(r[f] for f in fields)]
        check(
            z["status"] == "complete" and z["receipt"] == r["receipt"], "stress receipt"
        )
        check(float(r["official"]) == float(z["score"]), "stress score")
    mix = (78, 78, 24, 46, 78, 38, 78, 78, 22)
    edge = (8, 8, 4, 8, 8, 6, 8, 8, 4)
    total = 0
    check(len(pvt) == 36, "PVT rows")
    for arm, expected in zip(ARMS, ((8, 5, 4), (8, 5, 4), (7, 4, 3), (9, 5, 4))):
        passed = [0, 0, 0]
        for num in range(9):
            r = pvt[(f"XB5-CKT-{num + 1:02d}", *arm.split("_"))]
            check(r["static_ok"] in ("True", "False"), "static constraints")
            ok = r["static_ok"] == "True"
            for j, tag in enumerate(("baseline", "mix", "edge")):
                n, good = int(r[tag + "_measured"]), int(r[tag + "_within"])
                check(n == (7, mix[num], edge[num])[j] and 0 <= good <= n, "PVT counts")
                all_good = good == n and r["static_ok"] == "True"
                check(str(all_good) == r[tag + "_all"], "PVT coverage")
                ok = ok and all_good
                if j == 0:
                    check(ok == float(r["official"]), "PVT baseline")
                passed[j] += int(ok)
                total += n
        check(tuple(passed) == expected, "PVT cumulative totals " + arm)
    check(total == 2580, "PVT simulation count")
    metrics = {
        "WFR-MASK": "mean_nm worst_lot_mean_nm matched_regret_nm",
        "WFR-ALIGN": "accuracy worst_lot_accuracy worst_outage_accuracy accuracy_regret",
        "WFR-BIN": "brier gain_vs_naive regret5 weighted_group_error",
        "WFR-LOT": "mean_wafers false_release false_hold error_regret_lots avoidable_wafers_per_lot",
    }
    complete = {
        k for k, r in ledger.items() if k[0] in metrics and r["status"] == "complete"
    }
    check(len(complete) == 13 and len(wafer) == 50, "wafer coverage")
    check(
        set(wafer) == {(*k, m) for k in complete for m in metrics[k[0]].split()},
        "wafer metrics",
    )
    check(all(math.isfinite(float(t["value"])) for t in wafer.values()), "wafer values")
    anchor("stress-pvt", pvt.values())
    anchor("stress-wafer", wafer.values())


def verify(root):
    ledger = index(rows(root, "ledger"), "id", "model", "mode")
    cohorts(root, ledger)
    usage(root, ledger)
    stress(root, ledger)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument(
        "directory", nargs="?", type=Path, default=Path(__file__).resolve().parent
    )
    verify(cli.parse_args().directory)
    print(
        "XinBench 5.0 OK | 10 cohorts | 40 pairs | 248 receipts | 12 over-budget records | 2580 PVT cases | 50 wafer metrics"
    )
