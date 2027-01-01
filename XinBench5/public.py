"""Inspect, validate and probe the shareable inputs, without accessing model services."""

import argparse
import csv
import hashlib
import importlib
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
SAMPLES = HERE / "public_exam"


def ensure(x, name):
    if not x:
        raise ValueError(name)


def rows():
    with (SAMPLES / "catalog.csv").open(encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def tasks():
    roster = rows()
    table = {t["id"]: t for t in roster if t["public_prompt"] == "1"}
    cards = list(map(json.loads, (SAMPLES / "questions.jsonl").open(encoding="utf-8")))
    ensure(len(table) == len(cards) == 58, "sample size")
    ensure([c["id"] for c in cards] == list(table), "sample order")
    for t in cards:
        r = table[t["id"]]
        ensure(set(t) == {"id", "lane", "title", "prompt"}, "fields")
        ensure(
            t["lane"] == r["lane"]
            and t["title"] == r["title"]
            and hashlib.sha256(t["prompt"].encode()).hexdigest() == r["prompt"],
            t["id"],
        )
    return cards


def handlers():
    table = {}
    for name in [
        "circuits",
        "engineering",
        "manufacturing",
        "silicon.memory",
        "silicon.package",
    ]:
        mod = importlib.import_module(name)
        for t in mod.tasks():
            ensure(t["id"] not in table, "duplicate adapter")
            table[t["id"]] = mod, t
    return table


def probe(key, answer):
    modules = handlers()
    if key not in modules or key == "XB5-CKT-10":
        return {
            "pass": None,
            "status": "not_distributed",
            "feedback": "No public checker for this input",
        }
    mod, t = modules[key]
    ensure(t == next(c for c in tasks() if c["id"] == key), "prompt drift")
    return mod.grade(key, answer, public=True)


def verify():
    candidates = {t["id"]: t for t in tasks()}
    by_id = handlers()
    ensure(len(by_id) == 35, "incomplete adapters")
    for k, (mod, t) in by_id.items():
        ensure(t == candidates[k], "generation drift " + k)
        if k != "XB5-CKT-10":
            ensure(mod.grade(k, "{}", True)["pass"] is False, "negative control " + k)
    print(
        "58 prompt hashes, 35 regenerated items and 34 public checker negative controls verified."
    )


def main():
    a = argparse.ArgumentParser(description=__doc__)
    b = a.add_mutually_exclusive_group()
    b.add_argument("--verify", action="store_true")
    b.add_argument("--show", metavar="ID")
    b.add_argument(
        "--probe",
        metavar="ID",
        help="Read one JSON candidate from stdin. Feedback only.",
    )
    b.add_argument("--list", action="store_true")
    opt = a.parse_args()
    if opt.verify:
        return verify()
    if opt.show or opt.probe:
        i = opt.show or opt.probe
        cards = {r["id"]: r for r in tasks()}
        if i not in cards:
            a.error("input is not in the 58 published prompts")
        if opt.show:
            print(cards[i]["prompt"])
        else:
            print(
                json.dumps(
                    probe(i, sys.stdin.read(1500001)),
                    ensure_ascii=False,
                    allow_nan=False,
                )
            )
        return
    for r in rows():
        print(
            r["no"],
            r["id"],
            r["title"],
            "public" if r["public_prompt"] == "1" else "catalog",
            sep="\t",
        )


if __name__ == "__main__":
    main()
