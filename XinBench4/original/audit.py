"""Read-only verification of each input, harness, receipt snapshot and score weight."""

import collections
import csv
import json
from adapter import DRAM, read, INSTRUCTION
from build import grouped_score, prior, write
from v20.source import bank, public, load, need, digest, seal
from chipmax import protocol as p
from external_run.collect import BY_ID
from selection import CORE


def actual_harness(card):
    kind, split, x = card
    if isinstance(x, dict):
        return seal(x["harness"])
    if kind == "silicon":
        path = x / "tests/test.sh"
    elif kind == "chipbench":
        path = x.with_name(x.name.replace("_prompt.txt", "_test.sv"))
    elif kind == "rtllm":
        path = x.parent / "testbench.v"
    else:
        raise ValueError(kind)
    return digest(path.read_bytes())


def sources():
    lock = load(DRAM / "data/v5/cvdp-lock.json")
    repos = {
        s["dataset"]: "https://huggingface.co/datasets/"
        + s["dataset"]
        + "/tree/"
        + s["revision"]
        for s in lock["sources"]
    }
    repos["SiliconBench"] = (
        "https://github.com/hkust-zhiyao/SiliconBench/tree/00013f96c553e33902b1dfb569c1933facf8bf05"
    )
    repos["ChipBench analyzer"] = (
        "https://github.com/zhongkaiyu/ChipBench/tree/"
        + load(DRAM / "data/v20/chip-lock.json")["revision"]
    )
    repos["RTLLM driver"] = (
        "https://github.com/hkust-zhiyao/RTLLM/tree/51ed553d0ffd32797a1a0a13e051656bf302c81f"
    )
    return repos


def audit():
    manifest = read("manifest.json")
    snap = read("snapshot.json")
    rows = manifest["inputs"]
    frozen = load(p.FROZEN)
    p.check_plan(frozen)
    need(manifest["plan"] == snap["plan"] == p.PIN)
    need(
        manifest["policy"] == frozen["policy"]
        and digest(INSTRUCTION) == manifest["policy"]["instruction"]
    )
    need(
        len({r["id"] for r in rows})
        == len({r["prompt"] for r in rows})
        == len(rows)
        == 932
    )
    for n, h in manifest["code"].items():
        need(digest((DRAM / "tools" / n).read_bytes()) == h)
    old = prior()
    b = bank()
    index = {}
    for r in rows:
        need(r["prior"] == old.get(r["prompt"]))
        need(r["id"] == "OR-" + r["prompt"][:12])
        need([x["key"] for x in r["positions"]] == frozen["groups"][r["prompt"]])
        for t in r["positions"]:
            k = t["key"]
            v = frozen["tasks"][k]
            card = b[k]
            need(k not in index and v["kind"] != "qa" and v["lane"] == t["lane"])
            need(
                t["harness"] == v["harness"] == actual_harness(card),
                "harness drift: " + k,
            )
            need(seal(public(card)) == r["input"] == v["input"])
            if isinstance(card[2], dict):
                need(seal(card[2]) == BY_ID[k]["record"])
            need(digest(p.get_prompt(k, card)) == r["prompt"] == v["prompt"])
            index[k] = r
    need(len(index) == 1212)
    need(manifest["core"] == [index[k]["id"] for k in CORE])
    need(len({r["prompt"] for r in rows if r["prior"]}) == 9)
    bymodel = {m: {} for m in p.MODELS}
    for values in snap["ledger"]:
        item = dict(zip(snap["ledger_columns"], values, strict=True))
        m = item["model"]
        k = item["id"]
        need(k not in bymodel[m] and k in index)
        need((item["pass"] is None or type(item["pass"]) is bool))
        need(
            item["pass"] is None
            or all(item[c] for c in ("request", "response", "grade"))
        )
        bymodel[m][k] = item
    need(len(snap["ledger"]) == 7272)
    reused = {(r["model"], r["id"]): r for r in read("reuse.json")}
    need(len(reused) == 66)
    summary = {}
    for m, scores in bymodel.items():
        need(len(scores) == 1212)
        fractions = {}
        per = collections.defaultdict(collections.Counter)
        for r in rows:
            records = [scores[t["key"]] for t in r["positions"]]
            need(
                len({t["request"] for t in records}) == 1
                and len({t["response"] for t in records}) == 1
            )
            grade = grouped_score([t["pass"] for t in records])
            fractions[r["id"]] = grade
            if r["core"]:
                entry = reused[m, r["id"]]
                need(grade == entry["pass"] and entry["prompt"] == r["prompt"])
                need(entry["submitted"] == bool(records[0]["request"]))
                need(
                    entry["request"] == records[0]["request"]
                    and entry["response"] == records[0]["response"]
                )
                need(
                    entry["status"]
                    == (
                        "not_sent"
                        if not entry["submitted"]
                        else "hold"
                        if grade is None
                        else "reused"
                    )
                )
                need(
                    entry["positions"]
                    == [
                        {col: t[col] for col in ("id", "grade", "status", "pass")}
                        for t in records
                    ]
                )
            for t in r["positions"]:
                c = per[t["lane"]]
                s = scores[t["key"]]["pass"]
                c["positions"] += 1
                c["core_positions"] += int(r["core"])
                c["decided"] += int(s is not None)
                c["passed"] += int(s is True)
        req = [r for r in fractions.values() if r is not None]
        need(
            snap["totals"][m]
            == dict(
                inputs=932,
                positions=1212,
                decided_inputs=len(req),
                pass_points=sum(req),
                split_verdicts=req.count(0.5),
                decided_positions=sum(c["decided"] for c in per.values()),
                passed_positions=sum(c["passed"] for c in per.values()),
            )
        )
        core = [fractions[i] for i in manifest["core"] if fractions[i] is not None]
        summary[m] = dict(
            total=snap["totals"][m],
            lanes=dict(per),
            core=dict(n=11, decided=len(core), points=sum(core)),
        )
    return dict(
        plan=p.PIN,
        sources=sources(),
        core=manifest["core"],
        archive=summary,
        checks=dict(
            input=1212,
            prompt=1212,
            harness=1212,
            unique=932,
            prior_overlap=9,
            unique_net=923,
            core_unique=11,
            core_overlap=1,
            core_positions=15,
            ledger=7272,
            ledger_sha256=snap["ledger_sha256"],
            duplicate_pairs=280,
            submits=0,
        ),
    )


def secondary():
    rows = []
    plan = load(p.FROZEN)
    astra = p.OUT / "astra-supplement-8/positions.csv"
    glm = p.OUT / "glm-resume/makeup-grades.json"
    with astra.open(encoding="utf-8-sig") as fp:
        for r in csv.DictReader(fp):
            k = r["id"]
            t = plan["tasks"][k]
            if t["kind"] == "qa":
                continue
            need(t["prompt"] == r["prompt"] and t["harness"] == r["harness"])
            rows.append(
                dict(
                    model="astra",
                    group=r["group"],
                    id=k,
                    prompt=r["prompt"],
                    status=r["status"],
                    request=r["request"],
                    response=r["response"],
                    grade=r["grade"],
                    passed={"False": False, "True": True, "": None}[r["passed"]],
                )
            )
    for r in load(glm)["rows"]:
        need(plan["tasks"][r["id"]]["prompt"] == r["prompt"] and r["effort"] == "max")
        rows.append(
            dict(
                model="glm54",
                group="makeup",
                **{
                    c: r[c]
                    for c in (
                        "id",
                        "prompt",
                        "status",
                        "request",
                        "response",
                        "grade",
                        "passed",
                    )
                },
            )
        )
    return dict(
        policy="secondary only; not backfilled",
        rows=rows,
        sources={p.name: digest(p.read_bytes()) for p in (astra, glm)},
    )


if __name__ == "__main__":
    result = audit()
    other = secondary()
    write("verified.json", result)
    write("secondary.json", other)
    print(json.dumps(result["checks"], indent=2))
