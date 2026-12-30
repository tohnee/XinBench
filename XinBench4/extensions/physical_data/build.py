"""Compile geometric inputs and a feasibility witness from the locally pinned datasets."""

from pathlib import Path
import json, re, hashlib
import numpy as np
from scipy.optimize import linear_sum_assignment

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
V = ROOT / "dram-bench/vault"
S = V / "v11/place/VeriGPU"
file = S / "def/1_1_u60_floorplan.def"
lef = S / "lef/small_mem.lef"
lib = V / "v11/B057/Digital_lib/Nangate45/lib/NangateOpenCellLibrary_typical.lib"
inputs = [file, lef, lib, V / "v10/tasks.parquet", V / "v10/testcases.parquet"]
sha = lambda p: hashlib.sha256(p.read_bytes()).hexdigest()
pins = json.loads((HERE / "sources.json").read_text())
for rel, digest in pins["sha256"].items():
    if sha(V / rel) != digest:
        raise ValueError("material digest mismatch")
s = file.read_text()
m = re.findall(r"(?m)^\s*- (\w+) small_mem ;", s)
assert len(m) == 12
dbu = int(re.search("UNITS DISTANCE MICRONS (\\d+)", s)[1])
rows = [
    list(map(int, r))
    for r in re.findall(
        r"(?m)^ROW \S+ \S+ (\d+) (\d+) \S+ DO (\d+) BY 1 STEP (\d+) 0", s
    )
]
x, y, n, st = rows[0]
dy = rows[1][1] - y
assert all(r == [x, y + dy * i, n, st] for i, r in enumerate(rows))
size = list(
    map(float, re.search(r"SIZE ([\d.]+) BY ([\d.]+)", lef.read_text()).groups())
)
rect = list(
    map(
        float,
        re.search(r"PIN addr\[0\][\s\S]*?RECT\s+([\d. ]+);", lef.read_text())[
            1
        ].split(),
    )
)
pin = [(rect[j] + rect[j + 2]) / 2 for j in (0, 1)]
shared = []
for net in s.split("\nNETS ")[1].split("END NETS")[0].split(";"):
    names = [i for i, u in enumerate(m) if "( " + u + " " in net]
    if len(names) > 1:
        shared.append(names)
assert len(shared) == 2 and all(len(a) == 12 for a in shared)
anchors = [
    [270, 230],
    [356, 330],
    [240, 242],
    [427, 287],
    [268, 395],
    [389, 170],
    [210, 192],
    [445, 330],
    [293, 291],
    [357, 356],
    [323, 139],
    [339, 255],
]
w = [2, 3, 5, 2, 4, 1, 3, 5, 2, 3, 5, 4]
blocked = [[2, 1], [4, 2], [3, 0], [3, 3]]
pos = [[i, j] for i in range(7) for j in range(4) if [i, j] not in blocked]


def dist(k, t):
    return round(
        abs(8 + 92 * t[0] + pin[0] - anchors[k][0])
        + abs(8 + 164 * t[1] + pin[1] - anchors[k][1]),
        4,
    )


a = np.array([[dist(i, p) for p in pos] for i in range(12)])
for cap in range(120, 380):
    cost = np.where(a > cap, 1e8, a * np.array(w)[:, None])
    ii, jj = linear_sum_assignment(cost)
    if cost[ii, jj].sum() < 1e7:
        break
sol = [pos[j] for j in jj]
obj = round(cost[ii, jj].sum(), 3)
info = dict(
    sha256={str(p.relative_to(V)): sha(p) for p in inputs},
    macros=m,
    origin=[x, y],
    core=[n * st / dbu, len(rows) * dy / dbu],
    dbu=dbu,
    size=size,
    pin=pin,
    nets=shared,
    anchors=anchors,
    weights=w,
    block=blocked,
    limit=int(obj * 1.04),
    cap=cap + 5,
)
metadata = (json.dumps(info, indent=2) + "\n").encode()
if hashlib.sha256(metadata).hexdigest() != pins["metadata_sha256"]:
    raise ValueError("derived geometry mismatch")
(HERE / "physical.json").write_bytes(metadata)
target = [320, 718, 1158, 1466, 1978, 2320, 2824, 3358, 3650, 4032, 4462, 4960]
wt = [2, 1, 5, 3, 6, 2, 3, 2, 6, 1, 4, 2]


def dp():
    prev = {0: (0, [])}
    for i, t in enumerate(target):
        now = {}
        for z in range(140, 5241, 2):
            if abs(z - t) > 195 or (i in (2, 7, 10) and z % 8 != 0):
                continue
            cost, path = (
                min((c, p) for k, (c, p) in prev.items() if not i or z - k >= 436)
                if any(not i or z - k >= 436 for k in prev)
                else (1e9, [])
            )
            if cost < 1e9:
                now[z] = (cost + wt[i] * abs(z - t), path + [z])
        prev = now
    return min(prev.values())


cost, poly = dp()
print("geometry inputs verified")
q = ROOT / "private-xinbench/v4/physical"
q.mkdir(mode=0o700, parents=True, exist_ok=True)
if (q / "solutions.json").exists():
    raise FileExistsError("keep the original witness in its own worktree")
(q / "solutions.json").write_text(
    json.dumps(
        {"PHY-DRC": {"rules": [150, 210, 170, 170], "x": poly}, "PHY-STA": {"xy": sol}}
    )
)
(HERE / "tracks.json").write_text(
    json.dumps(dict(target=target, wt=wt, budget=cost + 34)) + "\n"
)
