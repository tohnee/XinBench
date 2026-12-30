"""Independent audit of 08-slc from both frozen MATLAB FIG inputs.
Run python3 -IBS tests/check_slc.py. No generation, grading or response files imported.
"""

import math
import struct
import sys
import zlib
from bisect import bisect_right
from collections import Counter
from fractions import Fraction
from itertools import combinations, permutations
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from independent import ROOT, agree, digest, exact, load, matrix, portfolio, require

SLC = ROOT / "nand/fullSLC"
STAGE = ROOT / "data/08-slc"


def raw_points(name):
    # Locate the complete coordinate axis bytes instead of relying on a MATLAB object index.
    h = load(SLC / "manifest.json")["raw/" + name]
    meta = load(SLC / "evidence.json")["maps"][name]
    raw = (SLC / "raw" / name).read_bytes()
    require(
        len(raw) == h["bytes"] and digest(raw) == h["sha256"] and raw[126:128] == b"IM",
        "FIG binding",
    )
    first, last = meta["column_first"], meta["column_last"]
    n = last - first + 1
    check = struct.pack("<II", 9, n * 8)
    x = check + struct.pack(f"<{n}d", *range(first, last + 1))
    start = 128
    coords = set()
    layer = 128
    while start < len(raw):
        tag, length = struct.unpack_from("<II", raw, start)
        require(tag == 15 and start + length + 8 <= len(raw), "MAT block")
        start += 8
        chunk = zlib.decompress(raw[start : start + length])
        start += length
        pos = chunk.find(x)
        while pos >= 0:
            y = chunk.find(check, pos + len(x))
            require(
                y >= 0 and y - pos - len(x) < 4096 and layer > 0,
                "missing paired Y axis",
            )
            seq = struct.unpack_from(f"<{n}d", chunk, y + 8)
            for col, val in enumerate(seq, first):
                if math.isnan(val):
                    continue
                require(val == layer, "unexpected layer")
                coords.add((layer, col))
            layer -= 1
            pos = chunk.find(x, y + len(x))
    require(layer == 0 and len(coords) == meta["finite_points"], "sparse count")
    observed = load(SLC / "observed.json")[name]["points"]
    require(
        len(observed) == len(coords) and set(map(tuple, observed)) == coords,
        "sparse extraction disagreement",
    )
    return coords, first, last


def banding(left, right, n):
    # First integer in each column band follows exact, right-open fractional edges.
    cuts = [left + math.ceil(Fraction((right - left + 1) * j, n)) for j in range(1, n)]
    return lambda col: bisect_right(cuts, col)


def sweep(points, bin_id):
    # Score by assigning each physical mark a bit index, taking OR across selected lines.
    rows = [0] * 16
    cols = [0] * 14
    for i, (layer, col) in enumerate(sorted(points)):
        rows[(layer - 1) // 8] |= 1 << i
        cols[bin_id(col)] |= 1 << i
    grid = [[(r & c).bit_count() for c in cols] for r in rows]
    values = {}
    for x, y in combinations(range(14), 2):
        vertical = cols[x] | cols[y]
        for a, b in combinations(range(16), 2):
            union = vertical | rows[a] | rows[b]
            bonus = sum(min(4, (line & union).bit_count()) for line in rows)
            values[a, b, x, y] = 4 * union.bit_count() + bonus
    return grid, values


def paired(a, b, band):
    hist = []
    for region in (a - b, b - a, a & b):
        hist.append(Counter(4 * ((i - 1) // 16) + band(j) for i, j in region))
    blocks = [[col[z] for col in hist] for z in range(32)]
    # A permutation of four distinct rows at the four fixed column positions
    # enumerates unordered placements exactly once.
    scored = {}
    for row_at_col in permutations(range(8), 4):
        ids = tuple(sorted(4 * row + col for col, row in enumerate(row_at_col)))
        joint = sum(blocks[i][2] for i in ids)
        single = sum(blocks[i][0] + blocks[i][1] for i in ids)
        if joint + single > 105:
            continue
        worst = min(
            sum(blocks[i][2] for i in trio)
            - 2 * abs(sum(blocks[i][0] - blocks[i][1] for i in trio))
            for trio in combinations(ids, 3)
        )
        require(ids not in scored, "duplicate placement")
        scored[ids] = (worst, joint, -single)
    obj = max(scored.values())
    winners = sorted(key for key, val in scored.items() if val == obj)
    counts = [sum(s[:k] == obj[:k] for s in scored.values()) for k in range(1, 4)]
    print(
        "PAIRED placements",
        math.perm(8, 4),
        "budget feasible",
        len(scored),
        "objective prefix survivors",
        counts,
    )
    return blocks, [len(scored), *winners[0], obj[0], obj[1], -obj[2], len(winners)]


def main():
    x, ax, bx = raw_points("Bit_Error_Map_Cl_SLC.fig")
    y, ay, by = raw_points("Bit_Error_Map_Cl_SLC_1.fig")
    left, right = max(ax, ay), min(bx, by)
    a, b = ({(i, c) for i, c in pts if left <= c <= right} for pts in (x, y))
    require(
        (left, right, len(a), len(b), len(a & b)) == (10000, 47456, 481, 452, 245),
        "common domain",
    )
    print(
        "FIG markers",
        len(x),
        len(y),
        "common",
        len(a),
        len(b),
        "shared",
        len(a & b),
        flush=True,
    )
    cal, train = sweep(a, banding(left, right, 14))
    blind, values = sweep(b, banding(left, right, 14))
    require(len(values) == math.comb(16, 2) * math.comb(14, 2), "transfer actions")
    calibration = min(train, key=lambda k: (-train[k], k))
    hist, ans = paired(a, b, banding(left, right, 4))
    public = load(STAGE / "questions.json")
    questions = {r["id"]: r["prompt"] for r in public}
    agree(
        cal,
        matrix(questions["XB2-SLC-TRANSFER"].splitlines()[1:17]),
        "displayed calibration",
    )
    agree(
        [[i, *row] for i, row in enumerate(hist)],
        matrix(questions["XB2-SLC-PAIRED"].splitlines()[1:33]),
        "displayed blocks",
    )
    private = load(STAGE / "key.json")
    lock = load(STAGE / "lock.json")
    binding = lock["binding"]
    require(
        lock["digest"] == digest(binding) and binding["stage"] == "08-slc", "stage lock"
    )
    require(
        digest(public) == binding["public"] and digest(private) == binding["private"],
        "materials",
    )
    agree(
        public,
        [{k: r[k] for k in ("id", "prompt")} for r in private],
        "hidden/public binding",
    )
    require(len(private) == 2 and list(questions) == binding["ids"], "stage size")
    r, s = private
    agree(cal, r["visible"], "calibration")
    agree(blind, r["hidden"], "target")
    agree(
        [list(calibration), values[calibration]],
        [r["calibration_best"], r["calibration_best_test_utility"]],
        "transfer calibration action",
    )
    portfolio(r, values)
    agree(hist, s["hist"], "paired histogram")
    exact(s, ans)
    print(
        "OK 2/2 raw SLC references and all transfer utilities. No model results read."
    )


if __name__ == "__main__":
    main()
