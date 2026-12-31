"""Count frozen inputs, overlap, exposure and shared decisions. No model requests."""
import csv
import hashlib
import io
import json
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "output/XinBench-4.0"
HISTORY = ROOT / "publication/prior4.json"
INDEX = ROOT / "XinBench4/original"


def require(ok, label):
    if not ok:
        raise ValueError(label)


def read(path):
    return json.loads(path.read_bytes())


def earlier():
    path = ROOT / "XinBench3/stress"
    table = read(path / "prior.json")
    for line in (path / "questions.jsonl").read_text(encoding="utf-8").splitlines():
        r = json.loads(line)
        h = hashlib.sha256(r["prompt"].encode()).hexdigest()
        require(h == r["prompt_sha256"] and r["id"] not in table, "3.0 stress")
        table[r["id"]] = h
    return {str(v): sorted(h for name, h in table.items()
                          if (3 if name.startswith("XB3-") else 2 if name.startswith("XB2-") else 1) == v)
            for v in [1, 2, 3]}


def count():
    history = read(HISTORY)
    if (ROOT / "XinBench3/stress/prior.json").exists():
        require(history == earlier(), "prior snapshot")
    old = set().union(*history.values())
    require([len(history[str(i)]) for i in [1, 2, 3]] == [72, 36, 22] and len(old) == 130, "prior")
    tasks = read(INDEX / "manifest.json")["inputs"]
    src = {t["prompt"] for t in tasks}
    core = {t["prompt"] for t in tasks if t["core"]}
    require(len(src) == len(tasks) and all((t["prompt"] in old) == (t["prior"] is not None)
                                          for t in tasks), "upstream overlap")
    rows = read(OUT / "evidence.json")
    suites = {k: {r["prompt"] for r in rows if r["suite"] == k}
              for k in ("original", "control", "empirical", "physical", "stress")}
    active = set().union(*suites.values())
    require(suites["original"] == core and active & src == core and
            len(active) == sum(map(len, suites.values())), "active overlap")
    require(len({(r["model"], r["mode"], r["prompt"]) for r in rows})
            == len(rows) == 12 * len(active), "model slots")
    hist = read(INDEX / "snapshot.json")
    records = {(r[0], r[1]): r for r in hist["ledger"]}
    def decisions(t):
        return {m for m in hist["totals"] if all(records[m, z["key"]][-1] is not None
                                                for z in t["positions"])}
    judged = [decisions(t) for t in tasks]
    sizes = Counter(r["suite"] for r in rows if r["score"] is not None)
    full_pass = Counter()
    for k in active:
        attempts = [r for r in rows if r["prompt"] == k and r["model"] in ("astra", "glm54")]
        require(len(attempts) == 4, "paired measurements")
        if all(r["score"] == 1 for r in attempts):
            full_pass[attempts[0]["suite"]] += 1
    result = {
        "v1": len(history["1"]), "v2_added": len(history["2"]), "v3_added": len(history["3"]),
        "v1_to_v3": len(old), "upstream_positions": sum(len(t["positions"]) for t in tasks),
        "upstream_inputs": len(src), "upstream_shared_pairs": sum(len(t["positions"]) == 2 for t in tasks),
        "same_harness_pairs": sum(len(t["positions"]) == 2 and
                                  t["positions"][0]["harness"] == t["positions"][1]["harness"] for t in tasks),
        "core_distinct_harness_hashes": len({z["harness"] for t in tasks if t["core"]
                                             for z in t["positions"]}),
        "engineering_pass_all_four": sum(full_pass[k] for k in ["physical", "control", "empirical"]),
        "upstream_prior_overlap": len(src & old), "original_core": len(core),
        "core_positions": sum(len(t["positions"]) for t in tasks if t["core"]),
        "engineering": len(active - core - suites["stress"]),
        "main": len(active - suites["stress"]), "stress": len(suites["stress"]),
        "v4_selected": len(active), "v4_indexed": len(active | src),
        "selected_prior_overlap": len(active & old), "all_selected_distinct": len(active | old),
        "all_indexed_distinct": len(active | src | old), "outside_v4_core": len(src - core),
        "outside_all_selected": len(src - active - old),
        "historical_any_decided": sum(bool(g) for g in judged),
        "historical_astra_glm_decided": sum({"astra", "glm54"} <= g for g in judged),
        "main_decided": sum(sizes.values()) - sizes["stress"], "stress_decided": sizes["stress"],
        "total_decided": sum(sizes.values()), "total_slots": len(rows),
    }
    for mode in ["closed", "agent"]:
        pairs = {m: {r["prompt"]: r["score"] for r in rows if r["mode"] == mode
                     and r["suite"] != "stress" and r["model"] == m and r["score"] is not None}
                 for m in ("astra", "glm54")}
        x, y = pairs.values()
        common = x.keys() & y.keys()
        result.update({mode + "_paired": len(common),
                       mode + "_both_pass": sum(x[k] == y[k] == 1 for k in common),
                       mode + "_both_zero": sum(x[k] == y[k] == 0 for k in common),
                       mode + "_different": sum(x[k] != y[k] for k in common)})
    return result


def main():
    write = sys.argv[1:] == ["--write"]
    if write:
        HISTORY.write_text(json.dumps(earlier(), indent=2) + "\n", encoding="utf-8")
    buf = io.StringIO()
    writer = csv.writer(buf, lineterminator="\n")
    writer.writerow(["metric", "count"])
    writer.writerows(count().items())
    data = buf.getvalue().encode()
    target = OUT / "inventory.csv"
    if write:
        target.write_bytes(data)
    require(data == target.read_bytes(), "inventory.csv drift")
    print(buf.getvalue(), end="")


if __name__ == "__main__":
    main()
