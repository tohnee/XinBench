"""Local-only measurement adapter. No downloading, credentials or inference."""

from collections import defaultdict
from pathlib import Path
from statistics import median
from math import log1p, isfinite
import csv
import json
import io
import hashlib
import zipfile
import os
import tempfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
DRAM = Path(os.environ.get("XIN_DRAM", ROOT / "dram-bench"))
V = DRAM / "vault"
PRIVATE = Path(os.environ.get("XIN_EMPIRICAL", ROOT / "private-xinbench/v4/empirical"))
SOURCES = {}
COUNTS = {}


def sha(b):
    return hashlib.sha256(b).hexdigest()


def input_bytes(name, url, digest=None):
    raw = (DRAM / name).read_bytes()
    if digest and sha(raw) != digest:
        raise ValueError(f"upstream digest mismatch {name}")
    SOURCES[name] = dict(source=url, sha256=sha(raw), bytes=len(raw))
    return raw


def read_rows(name, url, digest=None):
    return list(csv.DictReader(io.StringIO(input_bytes(name, url, digest).decode())))


def audit(kind, n, a, b):
    if not a or not b or (a & b):
        raise ValueError("bad split " + kind)
    COUNTS[kind] = dict(observations=n, calibration_groups=len(a), held_groups=len(b))


from functools import lru_cache


@lru_cache(None)
def partition(name, group):
    # Evaluator supplies the private split. Never guess missing IDs.
    plan = json.loads((PRIVATE / "split_plan.json").read_bytes())
    value = plan[name][str(group)]
    allowed = (0, 1, -1) if name == "ETCH" else (0, 1)
    if type(value) is not int or value not in allowed:
        raise ValueError("invalid group assignment")
    return value


def latency():
    rows = read_rows(
        "vault/v4/data_latvar_sigmetrics2016.csv",
        "https://raw.githubusercontent.com/CMU-SAFARI/DRAM-Latency-Variation-Study/1eabc9b13501cd046364b6600d23a1b52d6be250/data_latvar_sigmetrics2016.csv",
        "eded37692148dae37c8b269af9fb634bde4e5b778531fd466df6ca7023339379",
    )
    patterns = [["0x0", "0xaa", "0xcc", "0xff"], ["0x0", "0x33", "0x55", "0xff"]]
    cells = defaultdict(lambda: defaultdict(list))
    for row in rows:
        if row["Temperature"] != "20" or row["tRAS"] != "35.0":
            continue
        for axis, target in enumerate(("tRCD", "tRP")):
            if row[("tRP", "tRCD")[axis]] != "12.5" or row[target] not in [
                "5.0",
                "7.5",
                "10.0",
            ]:
                continue
            if row["Pattern"] not in patterns[axis]:
                continue
            for i in range(8):
                cells[(row["VendorMask"], row["Label"], axis, row[target], i)][
                    patterns[axis].index(row["Pattern"])
                ].append(float(row["Bank" + str(i)]))
    ids, split = [set(), set()], [[], []]
    for (vendor, dimm, axis, timing, bank), risk in sorted(cells.items()):
        if len(risk) != 4:
            continue
        z = partition("LAT", vendor)
        ids[z].add(dimm)
        split[z].append([axis, [max(risk[j]) for j in range(4)]])
    audit("LAT", len(rows), *ids)
    return split


def voltage():
    rows = read_rows(
        "vault/v10/voltage/characterization_results/retention_time_profile.csv",
        "https://github.com/CMU-SAFARI/DRAM-Voltage-Study/tree/b2089c3c7c2aac1d0936b4cfc572a675f5fd73f4/characterization_results",
    )
    cells = defaultdict(lambda: defaultdict(list))
    for r in rows:
        if not r["dimm_name"] or r["vendor"] not in ["A", "B", "C"]:
            continue
        key = (
            r["vendor"],
            r["dimm_name"],
            r["temperature(C)"],
            r["refresh_interval(ms)"],
        )
        for i in range(8):
            cells[(*key, i)][r["vdd"]].append(float(r[f"bank{i}_bit_err_count"]))
    ids, split = [set(), set()], [[], []]
    for (v, d, t, m, i), observations in sorted(cells.items()):
        if not all(len(observations[k]) >= 2 for k in ("1.35", "1.2", "1.15")):
            continue
        z = partition("VOLT", v)
        ids[z].add(d)
        split[z].append(
            [log1p(median(observations[k])) for k in ("1.35", "1.2", "1.15")]
        )
    audit("VOLT", len(rows), *ids)
    return split


def vts():
    # Retention only. Never transform a missing experiment into a zero.
    upstream = json.loads((DRAM / "data/v14/primary-assets.json").read_text())
    ids, split, n = [set(), set()], [[], []], 0
    for key in sorted(upstream):
        if not key.endswith("_retention.csv"):
            continue
        rows = read_rows(
            "vault/v14/" + key, upstream[key]["url"], upstream[key]["sha256"]
        )
        n += len(rows)
        cells = defaultdict(int)
        for r in rows:
            if r["Temp"] == "90":
                cells[(r["Pattern"], int(r["tWAIT"]))] += int(r["NumBitflips"])
        z = partition("VTS", key)
        for p in ("FFFFFFFF", "00000000"):
            for t in (32, 64, 128, 256):
                grid = [(p, w) for w in (t // 8, t // 4, t // 2, t)]
                if not all(k in cells for k in grid):
                    continue
                ids[z].add(key)
                split[z].append([log1p(cells[k]) for k in grid])
    audit("VTS", n, *ids)
    return split


def mess():
    ids, split, n = [set(), set()], [[], []], 0
    for path in sorted((V / "v11/mess/Systems").rglob("memory_curves.csv")):
        sub = path.relative_to(V / "v11/mess")
        data = read_rows(
            str(path.relative_to(DRAM)),
            "https://github.com/bsc-mem/Mess-Results/blob/7542a00cbe8216a07a2615dc42050650f0aa4044/"
            + str(sub),
        )
        z = partition("MESS", str(sub))
        n += len(data)
        curves = defaultdict(list)
        for r in data:
            try:
                x, y = float(r["bandwidth_mean"]), float(r["latency_mean"])
            except ValueError:
                continue
            if x > 0 and y > 0 and isfinite(x) and isfinite(y):
                curves[r["read_pct_rounded"]].append((x, y))
        for points in curves.values():
            if len(points) < 9:
                continue
            points.sort()
            # Keep low-to-middle load and congested regions separate.
            j = round((len(points) - 1) * 0.70)
            for band, pairs in enumerate((points[: j + 1], points[j:])):
                (x0, y0), (x1, y1) = pairs[0], pairs[-1]
                if x1 <= x0:
                    continue
                for x, y in pairs[1:-1]:
                    if x0 < x < x1:
                        ids[z].add(str(sub))
                        split[z].append([band, (x - x0) / (x1 - x0), y0, y1, y])
    audit("MESS", n, *ids)
    return split


def sequential_sum(values):
    """Match the original Python 3.11 accumulation order on newer interpreters."""
    total = 0.0
    for value in values:
        total += value
    return total


def bosch():
    rows = read_rows(
        "vault/v7/Si_Oxide_etch_89_points.csv",
        "https://doi.org/10.5281/zenodo.17122442",
        "95def8cab01f5046cdce9b6186614431e716a644fc0bd33d6e098d3768c62ad4",
    )
    wafers = defaultdict(dict)
    for r in rows:
        v = wafers[int(r["lot_number"]), r["experiment_key"]]
        xy = (int(r["X"]) // 19000, int(r["Y"]) // 19000)
        if xy in v:
            raise ValueError("duplicate wafer position")
        v[xy] = float(r["si_etch"])
    history = defaultdict(lambda: defaultdict(list))
    ids, split = [set(), set()], [[], []]
    for (lot, wafer), v in sorted(wafers.items()):
        obs = {p: y for p, y in v.items() if p[0] ** 2 + p[1] ** 2 in (0, 16, 18)}
        if len(obs) != 9 or len(v) != 89:
            raise ValueError("bad grid")
        center = median(obs.values())
        z = partition("ETCH", lot)
        if z == -1:
            for p, y in v.items():
                history[p][lot].append(y - center)
            continue
        ids[z].add(lot)

        def template(p):
            return median(median(w) for w in history[p].values())

        resid = {p: y - center - template(p) for p, y in obs.items()}
        for (x, y), val in v.items():
            if (x, y) in obs:
                continue
            corr = []
            for power in (1, 2, 4):
                dists = [
                    (((x - u) ** 2 + (y - w) ** 2) ** (-power / 2), r)
                    for (u, w), r in resid.items()
                ]
                corr.append(sequential_sum(a * b for a, b in dists) / sequential_sum(a for a, b in dists))
            split[z].append([template((x, y)), *corr, val - center])
    audit("ETCH", len(rows), *ids)
    return split


def smart():
    url = "https://doi.org/10.5281/zenodo.15516113"
    locations = json.loads(input_bytes("data/v6/field-lock.json", url))["ranges"]
    alarms = {}
    # Rebuild a temporary sparse archive from checksummed slices, read only the ticket member.
    with tempfile.TemporaryFile(dir=PRIVATE) as f:
        for a, b, digest in locations:
            f.seek(a)
            buf = input_bytes("vault/v6/part-" + str(a), url, digest)
            if len(buf) != b - a + 1:
                raise ValueError("truncated slice")
            f.write(buf)
        with zipfile.ZipFile(f) as z:
            for r in csv.DictReader(io.StringIO(z.read("failure_ticket.csv").decode())):
                if r["sn_type"] == "A":
                    uid = sha(r["sn_name"].encode())
                    if uid in alarms:
                        raise ValueError("duplicate ticket")
                    alarms[uid] = int(r["alarm_time"])
    groups = [set(), set()]
    days = [defaultdict(list), defaultdict(list)]
    n = 0
    for name in ("v18/history",):
        rows = json.loads(input_bytes("vault/" + name + ".json", url))
        n += len(rows)
        for r in rows:
            if "x" not in r or r["memory"] != "DDR4":
                continue
            z = partition("FIELD", r["stripe"])
            uid, t, x = r["id"], r["t"], r["x"]
            if uid in groups[z]:
                raise ValueError("duplicate serial")
            groups[z].add(uid)
            alarm = alarms.get(uid, 10**12)
            if alarm < t:
                continue
            outcome = (
                0 if alarm >= t + 60 * 86400 else (2 if alarm >= t + 7 * 86400 else 1)
            )
            scores = [log1p(x[i]) for i in (0, 1, 4, 6, 12, 14, 8)]
            days[z][t].append((sha(("xb4-" + uid).encode()), scores, outcome))
    audit("FIELD", n, *groups)
    # Neither serial, hash, date nor service ticket leaves this function.
    return [
        [[[x, y] for _, x, y in sorted(day[t])] for t in sorted(day)] for day in days
    ]


def encode(data):
    return (
        json.dumps(
            data,
            ensure_ascii=False,
            sort_keys=True,
            allow_nan=False,
            separators=(",", ":"),
        )
        + "\n"
    ).encode()


def build():
    PRIVATE.mkdir(parents=True, exist_ok=True, mode=0o700)
    os.umask(0o077)
    st = {}
    for name, fn in dict(
        LAT=latency, VOLT=voltage, VTS=vts, MESS=mess, ETCH=bosch, FIELD=smart
    ).items():
        parts = fn()
        for tag, records in zip(("cal", "eval"), parts, strict=True):
            fname = name + "-" + tag + ".json"
            blob = encode(records)
            st[fname] = sha(blob)
            out = PRIVATE / fname
            if out.exists() and out.read_bytes() != blob:
                raise ValueError("frozen records differ " + fname)
            out.write_bytes(blob)
    meta = dict(corpus=COUNTS, files=SOURCES, partitions=st)
    pins = json.loads((HERE / "manifest.json").read_bytes())
    blob = (json.dumps(meta, ensure_ascii=False, indent=2, sort_keys=True) + "\n").encode()
    if sha(blob) != pins["source_manifest_sha256"] or st != pins["partitions"]:
        raise ValueError("original group or source mismatch")
    ref = PRIVATE / "source_manifest.json"
    if ref.exists() and json.loads(ref.read_bytes()) != meta:
        raise ValueError("source or partition drift")
    if not ref.exists():
        ref.write_text(
            json.dumps(meta, ensure_ascii=False, indent=2, sort_keys=True) + "\n"
        )
    print(COUNTS)


if __name__ == "__main__":
    build()
