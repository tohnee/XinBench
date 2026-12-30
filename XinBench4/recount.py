"""Portable, standard-library-only verification of both leaderboards. No model/API/EDA access."""

from pathlib import Path
import csv, json, hashlib, sys
from original.recount import recount

HERE = Path(__file__).resolve().parent
OUT = HERE.parent / "output/XinBench-4.0"


def read(f):
    return json.loads(f.read_text())


def digest(f):
    return hashlib.sha256(f.read_bytes()).hexdigest()


def require(ok, s="invalid evidence"):
    if not ok:
        raise ValueError(s)


def metric(items):
    scores = [z["score"] for z in items if z["score"] is not None]
    return dict(
        decided=len(scores),
        n=len(items),
        points=sum(scores),
        percent=round(100 * sum(scores) / len(items), 2)
        if len(items) and len(items) == len(scores)
        else None,
    )


def verify(out=OUT):
    archive = read(HERE / "original/manifest.json")
    counts = recount(archive, read(HERE / "original/snapshot.json"))
    models = set(counts)
    summary = read(out / "summary.json")
    require(
        digest(out / "ledger.csv") == summary["ledger"]
        and digest(out / "evidence.json") == summary["evidence"]
    )
    items = read(out / "evidence.json")
    rows = {}
    tasks = {}
    h = set()
    suites = ["original", "control", "empirical", "physical", "stress"]
    for s in suites:
        freeze = read(HERE / "freeze" / (s + ".json"))
        contract = freeze["contract"]
        code = HERE / (
            "original/adapter.py" if s == "original" else "extensions/" + s + ".py"
        )
        require(contract["source"] == digest(code), "frozen adapter drift " + s)
        require(
            hashlib.sha256(
                json.dumps(
                    contract, ensure_ascii=False, sort_keys=True, separators=(",", ":")
                ).encode()
            ).hexdigest()
            == freeze["sha256"]
        )
        for task in contract["task_rows"]:
            i = task["id"]
            require(i not in tasks and task["prompt"] not in h)
            tasks[i] = (task["prompt"], s, freeze["sha256"])
            h.add(task["prompt"])
    require(len(h) == 27)
    sources = {(x["model"], x["id"]): x for x in read(HERE / "original/reuse.json")}
    catalog = {r["id"]: r for r in archive["inputs"]}
    extra = read(HERE / "original/secondary.json")["rows"]
    for r in items:
        i = r["id"]
        m = r["model"]
        mode = r["mode"]
        score = r["score"]
        key = m, mode, i
        require(key not in rows and m in models and mode in ("agent", "closed"))
        rows[key] = r
        require(tasks[i] == (r["prompt"], r["suite"], r["stage"]))
        require(score in [None, 0, 1, 0.5])
        if r["source"] == "chipmax":
            old = sources[m, i]
            require(
                mode == "closed"
                and old["submitted"]
                and old["request"] == r["request"]
                and old["response"] == r["receipt"]
                and old["pass"] == score
                and old["positions"] == r["positions"]
            )
        elif r["source"] == "xin4":
            if (m, i) in sources and mode == "closed":
                require(not sources[m, i]["submitted"], "duplicate answer")
            if score is not None:
                require(all(r[k] for k in ("request", "receipt", "grade")))
                if r["status"] == "complete":
                    require(
                        len(r["answer"]) == 64
                        and r["output_tokens"] <= 65536
                        and r["tokens"] <= 196608
                    )
                    require(0 <= r["probes"] <= (6 if mode == "agent" else 0))
        else:
            require(score is None and r["source"] == "none")
        if r["suite"] != "original":
            require(score in [None, 0, 1] and not r["positions"])
        if r["source"] == "xin4" and score is not None:
            require(
                r["status"] == "complete"
                or (
                    score == 0
                    and r["status"] in ("excess_calls", "over_budget", "invalid_output")
                )
            )
            if r["status"] == "complete" and r["suite"] == "original":
                require(
                    r["positions"]
                    and {t["key"]: t["harness"] for t in catalog[i]["positions"]}
                    == {t["id"]: t["harness"] for t in r["positions"]}
                )
        if r["suite"] == "original" and r["positions"]:
            require(len(r["positions"]) == len(catalog[i]["positions"]))
            require(
                {t["key"] for t in catalog[i]["positions"]}
                == {t["id"] for t in r["positions"]}
            )
            bits = [x["pass"] for x in r["positions"]]
            require(all(type(n) == bool or n is None for n in bits))
            require(score == (None if None in bits else sum(bits) / len(bits)))
        if r["supplement"] is not None:
            supp = [
                a
                for a in extra
                if a["group"] == "supplement"
                and a["model"] == m
                and a["prompt"] == r["prompt"]
            ]
            require(
                len(supp) == len(r["positions"])
                and score is None
                and r["supplement"] == sum(a["passed"] for a in supp) / len(supp)
            )
    fifo = rows["astra", "closed", "OR-42548040490b"]
    require(
        fifo["score"] is None
        and fifo["supplement"] == 0.0
        and fifo["source"] == "chipmax",
        "Astra supplemental FIFO must stay separate",
    )
    require(len(rows) == len(models) * 2 * len(tasks))
    with (out / "outstanding.csv").open(encoding="utf-8-sig") as f:
        pending = list(csv.DictReader(f))
    remaining = {k for k, r in rows.items() if r["score"] is None}
    require(len(pending) == len(remaining)
            and {(r["model"],r["mode"],r["id"]) for r in pending} == remaining)
    for t in pending:
        r = rows[t["model"], t["mode"], t["id"]]
        require(t["prompt"] == r["prompt"] and t["reason"] == r["status"]
                and t["disposition"] == ("unclaimed" if r["status"] == "not_sent" else "hold"))
    recent = {(r["model"], r["mode"], r["prompt"]): r
              for r in items if r["source"] == "xin4"}
    requests = read(out / "receipts.json")
    lock = read(HERE / "do_not_resend.json")["attempts"]
    keys = [(r["model"], r["mode"], r["prompt"]) for r in requests]
    require(len(keys) == len(recent) == len(set(keys)) == len(lock)
            and set(keys) == set(recent) == set(map(tuple, lock)), "request audit")
    for key, q in zip(keys, requests):
        r = recent[key]
        require(q["ticket_sha256"] == r["request"] and q["receipt_sha256"] == r["receipt"]
                and q["public_probes"] == r["probes"] and q["id"] == r["id"]
                and q["effort"] == "max" and (q["answer_sha256"] or "") == r["answer"]
                and (q["usage"] or {}).get("totalTokens") == r["tokens"]
                and (q["usage"] or {}).get("outputTokens") == r["output_tokens"]
                and (q["status"] == r["status"] or r["status"] == "grading_pending"),
                "receipt mismatch")
        if q["status"] == "over_budget":
            require(r["score"] == 0 and (r["tokens"] > 196608 or r["output_tokens"] > 65536))
        if q["status"] == "http_401":
            require(r["score"] is None and len(q["calls"]) == 1 and q["calls"][0]["http"] == 401)
    diags = read(out / "overbudget_diagnostic.json")
    for q in diags:
        r = rows[q["model"], q["mode"], q["id"]]
        require(q["official"] is False and q["model_requests"] == 0
                and q["receipt"] == r["receipt"] and q["answer"] == r["answer"]
                and q["tokens"] == r["tokens"] and q["public_probes"] == r["probes"]
                and r["status"] == q["decision"] == "over_budget"
                and not r["positions"] and r["score"] == 0, "budget diagnostic leak")
        if q["result"]["pass"] is not None:
            pos = q["result"]["positions"]
            require({t["key"]: t["harness"] for t in catalog[r["id"]]["positions"]}
                    == {t["id"]: t["harness"] for t in pos}
                    and q["result"]["pass"] == sum(t["pass"] for t in pos)/len(pos))
    require(
        len(summary["table"])
        == len(models) * 2
        == len({(t["model"], t["mode"]) for t in summary["table"]})
    )
    for t in summary["table"]:
        sub = [r for r in items if r["mode"] == t["mode"] and r["model"] == t["model"]]
        for s in suites:
            require(metric([r for r in sub if r["suite"] == s]) == t["groups"][s])
        main = [r for r in sub if r["suite"] != "stress"]
        require(
            len(main) == 25
            and metric(main) == t["main"]
            and metric([r for r in main if r["suite"] != "original"]) == t["new"]
        )
        require(t["probes"] == sum(r["probes"] or 0 for r in main))
    for mode in ("agent", "closed", "ledger"):
        with (out / (mode + ".csv")).open(encoding="utf-8-sig") as f:
            tab = list(csv.DictReader(f))
        require(len(tab) == (324 if mode == "ledger" else 162))
        seen = set()
        for row in tab:
            k = row["model"], row["mode"], row["id"]
            require(k not in seen and (mode == "ledger" or mode == k[1]))
            seen.add(k)
            base = rows[k]
            require(
                (None if row["score"] == "" else float(row["score"])) == base["score"]
                and base["prompt"] == row["prompt"]
            )
    with (out / "paired.csv").open(encoding="utf-8-sig") as f:
        pairs = list(csv.DictReader(f))
    require(len(pairs) == len(set((x["id"], x["model"]) for x in pairs)) == 162)
    for r in pairs:
        a, b = [
            rows[r["model"], mode, r["id"]]["score"] for mode in ("closed", "agent")
        ]
        require(
            (None if not r["delta"] else float(r["delta"]))
            == (None if None in (a, b) else b - a)
        )
    return dict(
        verified=True,
        models=len(models),
        slots=len(rows),
        paired=len(pairs),
        original_positions=1212,
        original_inputs=932,
        unique_core=11,
        engineering=14,
        separate_stress=2,
        unique_tickets=len(keys),
        not_sent=sum(t["disposition"] == "unclaimed" for t in pending),
        isolated=sum(t["disposition"] == "hold" for t in pending),
        separate_budget_replays=len(diags),
        archive=counts,
        api_calls=0,
    )


if __name__ == "__main__":
    print(json.dumps(verify(Path(sys.argv[1]) if len(sys.argv) > 1 else OUT), indent=2))
