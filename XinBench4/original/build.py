"""Run locally in an authorized DRAM Bench workspace. No inference, no network."""

import csv
import io
import json
from selection import CORE
from adapter import HERE, ROOT, DRAM, INSTRUCTION
from chipmax import protocol as p, report
from v20.source import digest, load, need
from external_run.collect import BY_ID


def write(name, value):
    path = HERE / name
    data = (
        json.dumps(
            value,
            ensure_ascii=False,
            sort_keys=True,
            indent=2 if name != "manifest.json" else None,
            allow_nan=False,
        )
        + "\n"
    ).encode()
    if path.exists():
        need(
            data == path.read_bytes(),
            "snapshot drift: use a new version, never overwrite " + name,
        )
    else:
        with path.open("xb") as f:
            f.write(data)


def prior():
    d = ROOT / "XinBench3/stress"
    base = dict(load(d / "prior.json"))
    for line in (d / "questions.jsonl").read_text().splitlines():
        r = json.loads(line)
        base[r["id"]] = digest(r["prompt"])
    need(len(base) == len(set(base.values())) == 130)
    return {v: k for k, v in base.items()}


def grouped_score(scores):
    if None in scores:
        return None
    if len(set(scores)) == 1:
        return scores[0]
    return sum(scores) / len(scores)


def build():
    data = load(p.FROZEN)
    p.check_plan(data)
    need(p.INSTRUCTION == INSTRUCTION)
    old = prior()
    bank = p.bank()
    items = []
    by_key = {}
    positions = []
    core = [data["tasks"][k]["prompt"] for k in CORE]
    need(len(set(core)) == len(CORE))
    for h in data["order"]:
        keys = data["groups"][h]
        if data["tasks"][keys[0]]["kind"] == "qa":
            continue
        meta = []
        for k in keys:
            t = data["tasks"][k]
            need(
                BY_ID[k]["harness"] == t["harness"]
                and BY_ID[k]["input_hash"] == t["input"]
            )
            need(
                t["kind"] != "qa"
                and digest(p.get_prompt(k, bank[k])) == t["prompt"] == h
            )
            positions.append(k)
            meta.append(
                dict(
                    key=k,
                    lane=t["lane"],
                    kind=t["kind"],
                    harness=t["harness"],
                    split=BY_ID[k]["split"],
                )
            )
        need(len(set(data["tasks"][k]["input"] for k in keys)) == 1)
        row = dict(
            id="OR-" + h[:12],
            prompt=h,
            input=t["input"],
            positions=meta,
            lanes=[m["lane"] for m in meta],
            prior=old.get(h),
            core=h in core,
        )
        by_key[h] = row
        items.append(row)
    need(
        len(positions) == 1212
        and len(set(positions)) == 1212
        and len(set(x["id"] for x in items)) == 932
    )
    need(len(set(old) & set(by_key)) == 9)
    ids = [by_key[h]["id"] for h in core]
    roots = {by_key[data["tasks"][k]["prompt"]]["id"]: v for k, v in CORE.items()}
    need(len(set(l for h in core for l in by_key[h]["lanes"])) == 7)
    files = [
        "external_run/" + n + ".py"
        for n in (
            "guard",
            "engine",
            "workspace",
            "compose",
            "toolenv",
            "grade",
            "recheck",
            "physical",
            "collect",
            "runtime_check",
            "rtllm",
            "guest",
        )
    ]
    files += ["v20/" + n + ".py" for n in ("native", "panel", "source")] + [
        "v24/feedback.py",
        "chip4r2/grade.py",
        "chipmax/grade.py",
        "chipmax/protocol.py",
        "chipmax/report.py",
    ]
    code = {f: digest((DRAM / "tools" / f).read_bytes()) for f in files}
    write(
        "manifest.json",
        dict(
            plan=p.PIN,
            policy=data["policy"],
            code=code,
            core=ids,
            reasons=roots,
            inputs=items,
        ),
    )
    oldledger = (p.OUT / "ledger.csv").read_bytes()
    source = {
        (r["model"], r["id"]): r
        for r in csv.DictReader(io.StringIO(oldledger.decode("utf-8-sig")))
        if r["kind"] != "qa"
    }
    allrows = []
    reuse = []
    totals = {}
    for model in report.NAMES:
        # Original offline receipt, body, verdict and replay validation.
        _summary, _receipts, raw = report.lane(data, model, bank)
        compare = {}
        for r in raw:
            if r["kind"] == "qa":
                continue
            k = r["id"]
            s = source[model, k]
            need(
                all(
                    str(r[col] if r[col] is not None else "") == val
                    for col, val in s.items()
                ),
                "ledger mismatch",
            )
            compare[k] = r
            allrows.append(
                {
                    col: r[col]
                    for col in (
                        "model",
                        "id",
                        "request",
                        "response",
                        "grade",
                        "status",
                        "pass",
                    )
                }
            )
        need(len(compare) == 1212)
        unique = []
        for m in items:
            rr = [compare[x["key"]] for x in m["positions"]]
            for col in ("request", "response"):
                need(len(set(r[col] for r in rr)) == 1)
            score = grouped_score([r["pass"] for r in rr])
            unique.append(score)
            if m["core"]:
                sent = bool(rr[0]["request"])
                need(sent == ((p.BASE / model / (m["prompt"] + ".request")).exists()))
                v = dict(
                    id=m["id"],
                    model=model,
                    status="reused"
                    if score is not None
                    else "hold"
                    if sent
                    else "not_sent",
                    prompt=m["prompt"],
                    request=rr[0]["request"],
                    response=rr[0]["response"],
                    submitted=sent,
                    positions=[
                        {c: r[c] for c in ("id", "grade", "status", "pass")} for r in rr
                    ],
                )
                v["pass"] = score
                reuse.append(v)
        totals[model] = dict(
            inputs=932,
            positions=1212,
            decided_inputs=sum(s is not None for s in unique),
            pass_points=sum(s for s in unique if s is not None),
            split_verdicts=unique.count(0.5),
            decided_positions=sum(r["pass"] is not None for r in compare.values()),
            passed_positions=sum(r["pass"] is True for r in compare.values()),
        )
        print(model, totals[model], flush=True)
    write("reuse.json", reuse)
    write(
        "snapshot.json",
        dict(
            plan=p.PIN,
            ledger_sha256=digest(oldledger),
            totals=totals,
            ledger_columns=list(allrows[0]),
            ledger=[list(r.values()) for r in allrows],
        ),
    )


if __name__ == "__main__":
    build()
