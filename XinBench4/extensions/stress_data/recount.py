"""Independent exhaustive check of sequence coverage and assembly optimization."""

import itertools, json, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import stress as s
from build import independent
from search import orders


def run():
    best = json.loads((s.PRIV / "best.json").read_bytes())
    counts = json.loads((s.PRIV / "counts.json").read_bytes())
    # Generate nine requests then insert the refresh barrier at one of four positions.
    allowed = set()
    for seq in itertools.permutations(range(9)):
        if any(seq.index(a) > seq.index(b) for a, b in s.PREC):
            continue
        for j in range(4, 8):
            allowed.add(seq[:j] + (9,) + seq[j:])
    if (
        len(allowed) != counts["ST-FIFO"][0]
        or {tuple(p) for p in orders([])} != allowed
    ):
        raise RuntimeError("wrong search support")
    record = None
    eligible = 0
    for seq in allowed:
        triples = []
        for i, (_, deadline, _) in enumerate(s.CAL):
            _, _, trace, _ = s.sched(seq, i)
            refresh = next(t for t, op, *_ in trace if op == "REFab")
            if refresh > deadline:
                break
            releases = [s.IO[ix][0] for ix in seq if ix != 9]
            cols = [t for t, op, *_ in trace if op in ("WR", "RD")]
            diff = [a - b for a, b in zip(cols, releases, strict=True)]
            triples.append([refresh, max(diff), sum(diff)])
        if len(triples) == 4:
            eligible += 1
            key = [
                max(x[1] for x in triples),
                sum(x[2] for x in triples),
                sum(x[0] for x in triples),
                list(seq),
                triples,
            ]
            if record is None or key < record:
                record = key
    if (
        eligible != counts["ST-FIFO"][1]
        or dict(order=record[3], cert=record[4]) != best["ST-FIFO"]
    ):
        raise RuntimeError("schedule optimum disagreement")
    print("verified all queue certificates", flush=True)
    n = 0
    for j, plan in enumerate(best["ST-STACK"]["plans"]):
        record = None
        seen = eligible = 0
        for cluster in itertools.combinations(s.SKUS, 4):
            for arrangement in itertools.permutations(cluster):
                seen += 1
                row = independent(arrangement, j)
                n += 1
                if row is None:
                    continue
                eligible += 1
                key = (
                    tuple(row[:3]) + (-row[3], -row[4]) + tuple(-i for i in arrangement)
                )
                if record is None or key > record[0]:
                    record = key, list(arrangement) + row
        if record[1] != plan or counts["ST-STACK"][j] != [seen, eligible]:
            raise RuntimeError("assembly optimum disagreement")
        print("verified all assemblies", j, seen, eligible, flush=True)
    return {
        "schedule_candidates": len(allowed),
        "schedule_eligible": counts["ST-FIFO"][1],
        "assembly_evaluations": n,
        "all_equal": True,
        "model_requests": 0,
    }


if __name__ == "__main__":
    path = s.DATA / "recount.json"
    proof = run()
    if path.exists() and json.loads(path.read_bytes()) != proof:
        raise RuntimeError("changed cover")
    if not path.exists():
        path.write_text(json.dumps(proof, indent=2) + "\n")
