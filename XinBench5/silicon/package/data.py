"""Inputs derived only from two previously public HBM-Power tables."""

import hashlib
import json
import os
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
FILES = {
    "fab/public.json": "71cc7e52afd40a2bfbc9500a0916c6249e2153e1dd657cad219a75f092be60d4",
    "stress/lot/public.json": "8af654bc9f3b584af550472f881f47e7fd9517be87be48a2ff1aa2b0d151bfd6",
}


def read(path, sha):
    buf = path.read_bytes()
    if hashlib.sha256(buf).hexdigest() != sha:
        raise RuntimeError("source mismatch")
    return json.loads(buf)


def pack(v):
    return json.dumps(v, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def load():
    fab, (a, b) = [read(ROOT / "XinBench3" / f, h) for f, h in FILES.items()]
    rail = fab["RAIL"]
    t = [rail[i] for i in (0, 2, 3, 5, 8, 12)]
    bump = [a["GRID"][i] for i in (0, 8, 18, 23, 31)]
    tsv = [max(d + p for d, p in rail[i]) for i in (1, 4, 6, 7, 9, 11, 14)]
    burn = [
        [w["BEAT"][j][i] for i in range(2)]
        for w, j in [(a, 0), (b, 5), (a, 9), (b, 3), (a, 8), (b, 10), (a, 7)]
    ]
    masks = [3, 12, 40, 17, 38, 26, 45, 57, 22, 19, 35, 10, 29, 50, 53, 36]
    vectors = [[mask, b["GRID"][i * 2 + 1][0]] for i, mask in enumerate(masks)]
    # Differential residuals for the fixture are synthetic.
    residuals = [11, 2, -1, 17, 18, 31, 4, 17, 38, 51, 13, 14, 25, 37, 27, 4]
    # Six islands, six samples. Each virtual rail undergoes a different switching sequence.
    trace = [
        [b["BEAT"][(2 * i + t) % 12][(i + (t // 2)) % 2][0] for t in range(6)]
        for i in range(6)
    ]
    return {
        "THERMAL": {"current": t, "bias": [4, 8, 1, 5, 3, 6]},
        "BUMP": {
            "current": bump,
            "limit": [[1000, 950], [980, 1080], [900, 960], [1020, 1020], [960, 1100]],
        },
        "TSV": {
            "load": tsv,
            "pads": [[1, 2], [3, 3], [0, 7], [5, 6], [4, 1], [6, 3], [7, 7]],
            "spares": [
                [0, 1],
                [2, 4],
                [1, 6],
                [3, 5],
                [5, 2],
                [6, 6],
                [6, 1],
                [4, 3],
                [7, 4],
            ],
            "base": [4, 8, 6, 1, 7, 3, 5, 4, 9],
            "bank": [0, 1, 2, 1, 0, 2, 1, 2, 0],
        },
        "BURN": {"patterns": burn, "deadline": [5, 8, 9, 6, 8, 7, 9]},
        "KELVIN": {"probe": [v + [z] for v, z in zip(vectors, residuals)]},
        "DECAP": {
            "trace": trace,
            "impedance": [3, 5, 4, 3, 5, 4],
            "area": [2, 3, 2, 3, 2, 2],
        },
    }
