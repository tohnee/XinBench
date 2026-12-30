"""Validate private optimum using source-locked references. No model/API."""

import sys
import os
import json
import itertools
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import stress as s

DB = s.DB.resolve()
os.chdir(DB)
sys.path.insert(0, str(DB / "tools"))
os.environ["PATH"] = (
    str(DB / "vault/v20/isolated-tools/iverilog-v13/bin")
    + os.pathsep
    + os.environ["PATH"]
)
from v24 import timing_native as native, timing_rtl as rtl


def independent(ids, idx):
    # Do not share the fast path's analytical reduction of seven fault states.
    cap, dies, power, slow, therm, railA, railB = s.ORDERS[idx]
    hardware = [s.table()[i] for i in ids]
    if (
        sum(r[1] for r in hardware) > dies
        or sum(r[3] for r in hardware) > power
        or max(r[4] for r in hardware) > slow
    ):
        return None
    heat = [
        sum(
            r[3] * (4 if j == i else int((j - i) % 4 in (1, 3)))
            for j, r in enumerate(hardware)
        )
        for i in range(4)
    ]
    if max(heat) > therm:
        return None
    rates = []
    for alive in s.SCEN:
        if sum(hardware[i][0] for i in alive) < cap:
            return None
        rate = 0
        for k, ceiling in enumerate((railA, railB)):
            rate += min(
                ceiling,
                sum((s.COEF[i] * hardware[i][2]) // 100 for i in alive if i // 2 == k),
            )
        rates.append(rate)
    return [
        min(rates[5:]),
        min(rates[1:5]),
        rates[0],
        max(heat),
        sum(r[3] for r in hardware),
    ]


def differential(orders):
    engine, pp = s.engine()
    factory = native.native_factory()
    samples = {}
    ref = {}
    profiles = {}
    for idx, order in enumerate(orders):
        for case, (pi, _, _) in enumerate(s.CAL):
            profiles[str(pi)] = pp[pi]
            _, _, t, j = s.sched(order, case)
            k = f"q{idx}_{case}"
            samples[k] = dict(j, profile=str(pi))
            ref[k] = t
    actual = rtl.run(dict(profiles=profiles, tasks=samples))
    n = 0
    for key, job in samples.items():
        p = profiles[job["profile"]]
        if (
            native.controller(factory(p), p, job) != ref[key]
            or actual[key]["rtl"] != ref[key]
        ):
            raise RuntimeError("trace mismatch")
        n += len(ref[key])
    return dict(
        three_way_traces=len(samples),
        three_way_commands=n,
        rtl_mutations=sum(v is not None for q in actual.values() for v in q["faults"]),
    )


def validate():
    locks = s.lock("evidence.json")["sha256"]
    for p in (
        "tools/v24/timing.py",
        "tools/v24/timing_rtl.py",
        "tools/v24/timing_native.py",
        "data/v24/timing-fifo.sv",
        "vendor/ramulator2.tar.gz",
        "vault/v7/DreamRAM.tgz",
    ):
        if s.sha((DB / p).read_bytes()) != locks[p]:
            raise RuntimeError("source drift " + p)
    best = json.loads((s.PRIV / "best.json").read_bytes())
    counts = json.loads((s.PRIV / "counts.json").read_bytes())
    from search import orders

    legal = (p for p in orders([]) if all(s.sched(p, i)[1] for i in range(4)))
    opt = best["ST-FIFO"]["order"]
    others = [q for q in itertools.islice(legal, 32) if q != opt]
    neg = others[0]
    fifo = dict(order=neg, cert=[s.sched(neg, i)[0] for i in range(4)])
    stats = differential([opt, neg, others[5], others[-1]])
    plans = []
    for j, ans in enumerate(best["ST-STACK"]["plans"]):
        if independent(ans[:4], j) != ans[4:]:
            raise AssertionError
        p = next(
            q
            for q in itertools.permutations(s.SKUS, 4)
            if list(q) != ans[:4] and s.thermal(q, j) is not None
        )
        plans.append(list(p) + independent(p, j))
    n = 0
    for ids in itertools.islice(itertools.permutations(s.SKUS, 4), 0, None, 149):
        for j in range(3):
            if s.thermal(ids, j) != independent(ids, j):
                raise RuntimeError("fault evaluator mismatch")
            n += 1
    stats.update(
        stack_crosschecks=n,
        counts=counts,
        commit=s.sha((s.PRIV / "best.json").read_bytes()),
        table=s.sha(s.dump(s.table()).encode()),
        status="posthoc-separate-stress",
    )
    for path, obj in [
        (s.PRIV / "negative.json", {"ST-FIFO": fifo, "ST-STACK": {"plans": plans}}),
        (s.DATA / "audit.json", stats),
    ]:
        if path.exists() and json.loads(path.read_bytes()) != obj:
            raise RuntimeError("changed results")
        if not path.exists():
            path.write_text(json.dumps(obj, indent=2, sort_keys=True) + "\n")
    print(stats)


if __name__ == "__main__":
    os.umask(0o077)
    validate()
