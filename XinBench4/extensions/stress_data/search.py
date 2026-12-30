from pathlib import Path
import json
import sys
import os
import itertools

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from stress import PREC, SKUS, ORDERS, sched, rank, thermal, dump, PRIV


def orders(part):
    if len(part) == 10:
        yield part
    elif len(part) > 7 and 9 not in part:
        return
    else:
        for i in range(10):
            if (
                i in part
                or (i == 9 and len(part) < 4)
                or any(x not in part for x, y in PREC if y == i)
            ):
                continue
            yield from orders(part + [i])


def solve_fifo():
    best = None
    counts = [0, 0]
    for seq in orders([]):
        counts[0] += 1
        cert = []
        for i in range(4):
            c, ok, *_ = sched(seq, i)
            if not ok:
                break
            cert.append(c)
        if len(cert) != 4:
            continue
        counts[1] += 1
        val = (
            max(c[1] for c in cert),
            sum(c[2] for c in cert),
            sum(c[0] for c in cert),
            seq,
            cert,
        )
        if best is None or val < best:
            best = val
    if not best:
        raise ValueError("infeasible")
    return dict(order=best[-2], cert=best[-1]), counts


def solve_thermal():
    witnesses = []
    counts = []
    for j in range(len(ORDERS)):
        best = None
        n = 0
        seen = 0
        for ids in itertools.permutations(SKUS, 4):
            seen += 1
            cert = thermal(ids, j)
            if cert is None:
                continue
            n += 1
            r = rank(ids, cert)
            if best is None or r < best[0]:
                best = (r, list(ids) + cert)
        if not best:
            raise ValueError("infeasible")
        witnesses.append(best[1])
        counts.append([seen, n])
    return {"plans": witnesses}, counts


if __name__ == "__main__":
    os.umask(0o077)
    PRIV.mkdir(mode=0o700, parents=True, exist_ok=True)
    best = {}
    counts = {}
    for n, fn in [("ST-FIFO", solve_fifo), ("ST-STACK", solve_thermal)]:
        best[n], counts[n] = fn()
        print(n, counts[n], flush=True)
    for name, blob in [("best", best), ("counts", counts)]:
        p = PRIV / (name + ".json")
        if p.exists() and json.loads(p.read_text()) != blob:
            raise ValueError("frozen drift")
        if not p.exists():
            p.write_text(dump(blob) + "\n")
