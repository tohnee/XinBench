"""Deterministic post-test stress schedule. No input collection, answer files or network."""

from __future__ import annotations

import hashlib
import itertools
import json
from pathlib import Path

if __package__ and "." in __package__:
    from ..circuits import contracts, fixtures
else:
    from circuits import contracts, fixtures

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
BASE_ID = "38ee2d4ca097df6cfef55a7ef599deaff725b7024b7eadf8e0d040fd80b01b49"
IDS = {f"XB5-CKT-{i:02d}": i for i in range(1, 10)}
DIMS = ("n", "p", "mv", "degC", "k", "z")
ACTIVE = {
    3: ("n", "mv", "degC"),
    4: ("p", "mv", "degC", "k", "z"),
    6: ("n", "p", "mv", "degC", "k"),
    9: ("k", "z"),
}
PROCESSES = (("nom", "nom"), ("ss", "ss"), ("ff", "ff"), ("ss", "ff"), ("ff", "ss"))
STATIC = ("size", "ratio", "ref_uA")
# One additional dimension per comparison with H3 or H4.
EDGES = (
    ("H3", "mv", 900),
    ("H3", "degC", 105),
    ("H3", "k", 1.16),
    ("H3", "z", 1.14),
    ("H4", "mv", 1100),
    ("H4", "degC", -30),
    ("H4", "k", 0.86),
    ("H4", "z", 0.88),
)
GROUPS = ("baseline", "mix", "edge")


def pack(obj):
    return json.dumps(
        obj, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False
    ).encode()


def sha(data):
    return hashlib.sha256(data).hexdigest()


def require(value):
    if not value:
        raise RuntimeError("diagnostic contract mismatch")


# Three modules differ from the frozen operator installation.
# Pin the public replacements separately and keep original provenance in the matrix.
PUBLIC_VARIANTS = {
    "circuits/__init__.py": "6a650aae11edbb86ee10396e66acb81869c388bbc615e42c65ca8286b3fa266a",
    "circuits/hierarchy.py": "acddb952872a9833ce527237cd04097b8a381e02a785f7497a51586083a1ecac",
    "circuits/verify.py": "65e64e1d0a6612d2a6c39225104f13afd74b3135c26def4c36000cec5c06cc99",
}


def source_digests():
    base = ROOT / "freeze/circuits.json"
    frozen = json.loads(base.read_bytes())
    require(sha(pack(frozen["contract"])) == frozen["sha256"] == BASE_ID)
    index = ROOT / "circuits/models/index.json"
    evidence = {
        "freeze/circuits.json": sha(base.read_bytes()),
        "circuits/models/index.json": sha(index.read_bytes()),
    }
    for file, expected in frozen["contract"]["sources"].items():
        if file.startswith("XinBench5/circuits/"):
            name = file.removeprefix("XinBench5/")
            require(
                sha((ROOT / name).read_bytes()) == PUBLIC_VARIANTS.get(name, expected)
            )
            evidence[name] = expected
    for name, meta in json.loads(index.read_bytes()).items():
        require(sha((ROOT / "circuits" / name).read_bytes()) == meta["sha256"])
        evidence["circuits/" + name] = meta["sha256"]
    return evidence


def mixtures(i):
    if i == 9:
        for k, z in itertools.product(
            (0.94, 0.97, 1.0, 1.04, 1.08), (0.96, 0.98, 1.0, 1.03, 1.06)
        ):
            yield ("nom", "nom", 1000, 27, k, z)
    elif i == 3:
        for n, mv, temp in itertools.product(
            ("nom", "ss", "ff"), (940, 1000, 1060), (-10, 27, 85)
        ):
            yield (n, n, mv, temp, 1.0, 1.0)
    else:
        for (n, p), mv, temp, k, z in itertools.product(
            PROCESSES, (940, 1060), (-10, 85), (0.94, 1.08), (0.96, 1.06)
        ):
            yield (n, p, mv, temp, k, z)


def schedule(i):
    active = ACTIVE.get(i, DIMS)
    seen = set()
    groups = {g: [] for g in GROUPS}
    conditions = {}
    pairs = {}

    def add(name, group, row):
        effective = tuple(row[DIMS.index(k)] for k in active)
        if effective in seen:
            return False
        seen.add(effective)
        groups[group].append(name)
        conditions[name] = list(row)
        return True

    for name, row in fixtures.PVT.items():
        require(add(name, "baseline", row))
    for row in mixtures(i):
        add(f"M{len(groups['mix']) + 1:02d}", "mix", row)
    for parent, dim, value in EDGES:
        if dim not in active:
            continue
        j = DIMS.index(dim)
        row = list(fixtures.PVT[parent])
        old = [r[j] for r in fixtures.PVT.values()]
        require(value < min(old) or value > max(old))
        row[j] = value
        name = parent + "_" + dim
        require(add(name, "edge", row))
        pairs[name] = {"anchor": parent, "dimension": dim}
    lim = contracts.LIMITS[i]
    return {
        "active": active,
        "groups": groups,
        "conditions": conditions,
        "edge_pairs": pairs,
        "static": [k for k in lim if k in STATIC],
        "thresholds": lim,
        "sizes": fixtures.SPECS[i].sizes,
    }


def build():
    return {
        "id": "XB5-diagnostic-pvt-1",
        "official_contract": BASE_ID,
        "diagnostic_only": True,
        "columns": DIMS,
        "rules": {
            "baseline": "rerun seven original conditions, no replacement of existing grades",
            "mix": "factorial combinations inside P1-P3 numerical ranges using original model pairs; deduplicate by active axes against baseline and previous mix",
            "edge": "one numerical axis strictly beyond entire seven-corner range, anchored to H3 or H4; keep all other coordinates unchanged",
            "static": "size, ratio and ref_uA when applicable evaluated once, reported separately",
            "within": "all dynamic original limits inclusive after original round(x,5), count one result per effective condition",
            "margin": "signed native-unit difference to bound, positive inside; minimum retained per bound, first corner wins ties",
            "sentinels": "original ac no-crossing and transient missing-edge values remain violations; flagged separately",
            "error": "no imputation or resending; tool failure not a circuit violation; incomplete groups have no all_within decision; aggregate only complete valid inputs",
            "privacy": "no response, parsed parameters, raw traces, simulator logs, candidate hash or official score returned",
            "tool": "ngspice major 47, 12 seconds per invocation, original fixed templates",
        },
        "sources": source_digests(),
        "tasks": {key: schedule(i) for key, i in IDS.items()},
    }


if __name__ == "__main__":
    matrix = pack(build()) + b"\n"
    require((HERE / "matrix.json").read_bytes() == matrix)
    print(sha(matrix))
