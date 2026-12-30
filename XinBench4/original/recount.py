"""Standard library only. Recalculate unique-input points from the historical ledger."""

import json
from pathlib import Path

HERE = Path(__file__).resolve().parent


def load(name):
    return json.loads((HERE / name).read_text())


def score(s):
    if not 1 <= len(s) <= 2 or any(x is not None and type(x) is not bool for x in s):
        raise ValueError("expected one or two original bool/null outcomes")
    if None in s:
        return None
    return sum(s) / len(s)


def recount(data, snapshot):
    def check(flag):
        if not flag:
            raise ValueError("broken snapshot")

    tasks = data["inputs"]
    check(
        len({r["id"] for r in tasks})
        == len({r["prompt"] for r in tasks})
        == len(tasks)
        == 932
    )
    check(data["plan"] == snapshot["plan"])
    check(sum(t["prior"] is not None for t in tasks) == 9)
    check(set(data["core"]) == {r["id"] for r in tasks if r["core"]})
    check(len(data["core"]) == 11)
    ids = [t["key"] for r in tasks for t in r["positions"]]
    check(len(ids) == len(set(ids)) == 1212)
    slots = {}
    for values in snapshot["ledger"]:
        r = dict(zip(snapshot["ledger_columns"], values, strict=True))
        m = r["model"]
        k = r["id"]
        check(k not in slots.setdefault(m, {}))
        slots[m][k] = r
    check(set(slots) == set(data["policy"]["models"]) == set(snapshot["totals"]))
    results = {}
    for model, records in slots.items():
        check(set(ids) == set(records))
        points = []
        core = []
        for row in tasks:
            group = [records[t["key"]] for t in row["positions"]]
            check(len({t["request"] for t in group}) == 1)
            check(len({t["response"] for t in group}) == 1)
            check(
                all(
                    t["pass"] is None
                    or all(t[n] for n in ["request", "response", "grade"])
                    for t in group
                )
            )
            x = score([t["pass"] for t in group])
            if x is not None:
                points.append(x)
                if row["core"]:
                    core.append(x)
        totals = dict(
            inputs=932,
            positions=1212,
            decided_inputs=len(points),
            pass_points=sum(points),
            split_verdicts=points.count(0.5),
            decided_positions=sum(r["pass"] is not None for r in records.values()),
            passed_positions=sum(r["pass"] is True for r in records.values()),
        )
        check(snapshot["totals"][model] == totals)
        results[model] = dict(
            points=sum(points),
            decided=len(points),
            pending=932 - len(points),
            core_decided=len(core),
            core_points=sum(core),
            core_pending=11 - len(core),
        )
    return results


if __name__ == "__main__":
    print(json.dumps(recount(load("manifest.json"), load("snapshot.json")), indent=2))
