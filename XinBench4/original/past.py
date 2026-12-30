"""Trace prior attempted submissions. No model or network. Replays are diagnostic only."""

from pathlib import Path
import csv, json, sys
from concurrent.futures import ThreadPoolExecutor
from adapter import ROOT, HERE, read, grade
from build import write
from chipmax import protocol as p
from chip4r2 import grade as r2
from external_run import agents as ag
from external_run.collect import PROTOCOL
from v20.source import digest, seal, load, need, bank


def read_csv(path):
    with path.open(encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def main(replay=False):
    private = ROOT / "private-dram"
    legacy = ROOT / "output/DRAM-Reaudit-20261227/data/983题原判与局部复核.csv"
    in983 = {r["题面"] for r in read_csv(legacy)}
    d = private / "claude100/abandoned-pilot-20261227"
    items = {r["prompt"]: r for r in read("manifest.json")["inputs"] if r["core"]}
    pilot = {
        r["题面"]: r["序号"] for r in read_csv(d / "抽样清单.csv") if r["题面"] in items
    }
    ran = read_csv(d / "作答核查.csv")
    docs = dict(
        claude=[
            dict(
                id=items[h]["id"],
                pilot=n,
                attempts={
                    m: sum(r["序号"] == n and r["模型"] == m for r in ran)
                    for m in ["opus", "fable"]
                },
            )
            for h, n in pilot.items()
        ]
    )
    b = bank()
    wires = {
        digest(f.parents[2].name): f
        for f in (Path.home() / ".kimi-code/sessions").glob(
            "wd_runner*/*/agents/main/wire.jsonl"
        )
    }
    reuse = read("reuse.json")
    missing = {
        r["prompt"]
        for r in reuse
        if r["model"] == "glm54" and r["status"] == "not_sent"
    }
    answers = {}
    selected = {}
    all_records = []
    for model in ["kimi", "glm54"]:
        for n, directory in enumerate(["external", "chip4r2"], 1):
            for path in sorted((private / directory / model).rglob("*.request")):
                q = load(path)
                h = q.get("prompt")
                if h not in items or (model == "glm54" and h not in missing):
                    continue
                rr = (
                    load(path.with_suffix(".response"))
                    if path.with_suffix(".response").exists()
                    else {}
                )
                k = q["id"]
                t = items[h]
                msg = p.get_prompt(k, b[k])
                need(q["instruction"] == digest(p.INSTRUCTION))
                need(h == digest(msg) and q["input"] == t["input"])
                need(not rr.get("ticket") or rr["ticket"] == seal(q))
                need(q["protocol"] == seal(PROTOCOL if n == 1 else r2.PROG))
                row = dict(
                    model=model,
                    id=t["id"],
                    round=n,
                    in983=h in in983,
                    origin_id=k,
                    prompt=h,
                    request=seal(q),
                    response=seal(rr) if rr else None,
                    generation=rr.get("status", "pending"),
                    start=q.get("start"),
                    compatible=False,
                )
                if n == 2:
                    r2.verify(model, k, q, rr, msg)
                if model == "glm54":
                    from chip4 import glm

                    body = glm.payload(msg, q["limit"])
                    need(digest(body) == q["payload"])
                    need(
                        "effort" not in json.loads(body)
                        and "output_config" not in json.loads(body)
                    )
                    row["reason"] = "effort omitted"
                elif rr.get("status") == "ok":
                    f = wires.get(rr.get("session"))
                    row["reason"] = "wire missing"
                    if f and digest(f.read_bytes()) == rr.get("wire_sha256"):
                        wire = [json.loads(x) for x in f.read_bytes().splitlines()]
                        verified = ag.read_kimi(wire, msg, rr["text"])
                        need(all(rr[k] == v for k, v in verified.items()))
                        (bind,) = [r for r in wire if r["type"] == "profile.bind"]
                        effort = bind["thinkingEffort"]
                        row.update(
                            wire=rr["wire_sha256"],
                            bound_effort=effort,
                            answer=digest(rr["text"]),
                            seconds=rr["seconds"],
                            total=rr["tokens"],
                            output=rr["usage"]["output"],
                        )
                        if n == 2:
                            p.identity("kimi", dict(rr, bound_effort=effort))
                            need(
                                r2.SECONDS == p.SECONDS
                                and r2.TOKENS == p.TOTAL
                                and rr["usage"]["output"] <= p.LIMIT
                            )
                            row.update(
                                compatible=True,
                                reason="verified Max, matched effective wall and token limits, different launch protocol",
                            )
                            if h not in selected or q["start"] < selected[h]["start"]:
                                selected[h] = row
                                answers[h] = rr["text"]
                        else:
                            row["reason"] = "R1 240 s and 64000 total tokens"
                else:
                    row["reason"] = "unresolved legacy attempt"
                all_records.append(row)
    docs["records"] = sorted(
        all_records, key=lambda r: (r["model"], r["id"], r["round"], r["start"] or 0)
    )
    docs["eligible_for_offline_comparison"] = [
        dict(
            id=items[h]["id"],
            prompt=h,
            request=r["request"],
            response=r["response"],
            in983=h in in983,
        )
        for h, r in sorted(selected.items())
    ]
    docs["policy"] = (
        "Diagnostic only. Earliest compatible R2 ticket for the entire same-prompt group. Different protocol, excluded from official Chip-Max. No automatic dispatch."
    )
    write("past.json", docs)
    print(
        "Claude",
        docs["claude"],
        "Kimi verified",
        [(r["id"], r["in983"]) for r in selected.values()],
        flush=True,
    )
    if replay:

        def run(h):
            result = grade(items[h]["id"], answers[h], False)
            print(items[h]["id"], result["pass"], result["status"], flush=True)
            return dict(
                id=items[h]["id"],
                request=selected[h]["request"],
                response=selected[h]["response"],
                result=result,
            )

        with ThreadPoolExecutor(3) as pool:
            results = list(pool.map(run, sorted(selected)))
        if not (HERE / "past-replay.json").exists():
            write(
                "past-replay.json",
                dict(model="kimi", requests=0, official=False, results=results),
            )


if __name__ == "__main__":
    main("--replay" in sys.argv)
