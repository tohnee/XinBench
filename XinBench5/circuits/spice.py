"""ngspice batch engine for fixed XB5 designs. Never evaluate model-supplied code."""

import cmath
import hashlib
import itertools
import json
import math
import shutil
import subprocess
from functools import lru_cache
from pathlib import Path
from tempfile import TemporaryDirectory

from .fixtures import PVT, SPECS

HERE = Path(__file__).resolve().parent


class SimulationError(RuntimeError):
    """Do not convert a tool failure into an incorrect answer."""


@lru_cache(None)
def _card(corner, kind):
    name = "models/" + corner + "_" + kind + "MOS_VTG.inc"
    data = (HERE / name).read_bytes()
    index = (HERE / "models/index.json").read_bytes()
    if (
        hashlib.sha256(index).hexdigest()
        != "5b2b5884cdbfacf122ab9087d84b22ae28931d97ac40f2d64b722f0c40d1b6ef"
    ):
        raise SimulationError("model index drift")
    if hashlib.sha256(data).hexdigest() != json.loads(index)[name]["sha256"]:
        raise SimulationError("model hash mismatch")
    return data.decode("ascii")


def check_sizes(i, a):
    if type(a) is not dict or a.keys() != SPECS[i].sizes.keys():
        raise ValueError("参数键不匹配")
    for key, (lo, hi) in SPECS[i].sizes.items():
        if type(a[key]) is not int or not lo <= a[key] <= hi:
            raise ValueError(f"{key} 需为 [{lo},{hi}] 范围内的整数")


def deck(i, a, corner):
    check_sizes(i, a)
    spec = SPECS[i]
    return build_deck(
        corner,
        spec.body,
        spec.analysis,
        spec.outputs,
        spec.op,
        " ".join(f"{key}={a[key]}" for key in spec.sizes),
    )


def build_deck(corner, body, analysis, outputs, op="", params=""):
    n, p, mv, t, k, z = PVT[corner]
    parts = [
        "XB5 " + corner,
        _card(n, "N"),
        _card(p, "P"),
        ".options method=gear maxord=2 reltol=0.0001 abstol=1e-13 vntol=1e-7",
        f".temp {t}",
        f".param vs={mv / 1000} k={k} z={z} " + params,
        "Vrail vdd 0 {vs}",
        body,
        ".control",
        "set wr_singlescale",
        "set numdgt=12",
    ]
    if op:
        parts.extend(["op", "wrdata dc.dat " + op])
    return "\n".join(
        parts + [analysis, "wrdata result.dat " + outputs, "quit", ".endc", ".end", ""]
    )


def run(net):
    exe = shutil.which("ngspice")
    if not exe:
        raise SimulationError("missing ngspice")
    with TemporaryDirectory(prefix="xb5-ckt-") as d:
        root = Path(d)
        (root / "design.cir").write_text(net)
        job = subprocess.run(
            [exe, "-n", "-b", "design.cir"],
            cwd=root,
            env={"HOME": d, "LC_ALL": "C", "OMP_NUM_THREADS": "1"},
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            timeout=12,
            check=False,
        )

        def read(name):
            try:
                rows = [
                    tuple(map(float, line.split()))
                    for line in (root / name).read_text().splitlines()
                ]
                if not rows or any(
                    len(row) != len(rows[0]) or not all(map(math.isfinite, row))
                    for row in rows
                ):
                    raise ValueError("missing/invalid samples")
                return rows
            except (OSError, ValueError) as e:
                raise SimulationError(f"{e}: {job.stdout[-1200:]}") from e

        if job.returncode or any(
            s in job.stdout.lower()
            for s in ("error:", "simulation(s) aborted", "fatal error")
        ):
            raise SimulationError(job.stdout[-1200:])
        dc = read("dc.dat")[0][1:] if "wrdata dc.dat" in net else ()
        return read("result.dat"), dc


def lerp(x, y, x1, y1, target):
    return y + (y1 - y) * (target - x) / (x1 - x)


def ac(i, a, rows, dc):
    f = [t[0] for t in rows]
    gain = [complex(r, j) for _, r, j in rows]
    if i == 9:
        ranges = ((0, 5e8), (5e8, 2e9), (2e9, 8e9))
        return {
            **{
                key: max(abs(g) * 1000 for hz, g in zip(f, gain) if lo < hz <= hi)
                for key, (lo, hi) in zip(("low", "mid", "high"), ranges)
            },
            "size": 3 * a["cd"] + a["cp"],
        }
    db = [20 * math.log10(abs(g)) for g in gain]
    target = db[0] - 10 * math.log10(2) if i == 1 else 0
    phase = [math.degrees(cmath.phase(gain[0]))]
    for g, h in itertools.pairwise(gain):
        phase.append(phase[-1] + math.degrees(cmath.phase(h / g)))
    # No downward crossing fails both bandwidth and phase gates.
    bw, pm = 0.0, -360.0
    for j in range(1, len(f)):
        if db[j - 1] >= target > db[j]:
            bw = (
                10
                ** lerp(
                    db[j - 1], math.log10(f[j - 1]), db[j], math.log10(f[j]), target
                )
                / 1e6
            )
            pm = 180 + lerp(db[j - 1], phase[j - 1], db[j], phase[j], target)
            break
    if i == 1:
        return {
            "gain_dB": db[0],
            "bw_MHz": bw,
            "cm_mV": dc[0] * 1000,
            "iq_uA": abs(dc[1]) * 1e6,
            "size": 2 * a["wd"] + a["rs"] / 4,
        }
    return {
        "gain_dB": db[0],
        "ugb_MHz": bw,
        "pm_deg": pm,
        "iq_uA": abs(dc[0]) * 1e6,
        "size": 2 * a["wd"] + 2 * a["wc"] + 3 * a["cc"],
    }


def tran(i, a, rows, v):
    times = [r[0] * 1e12 for r in rows]
    if times[-1] < 799.999 or times[0] > 1:
        raise SimulationError("truncated transient")

    def sample(col, t):
        j = next(j for j, x in enumerate(times) if x >= t)
        if j == 0:
            return rows[j][col]
        return lerp(times[j - 1], rows[j - 1][col], times[j], rows[j][col], t)

    def span(col, t0, t1):
        return (
            [(t0, sample(col, t0))]
            + [(t, row[col]) for t, row in zip(times, rows) if t0 < t < t1]
            + [(t1, sample(col, t1))]
        )

    def integral(col, t0, t1):
        pts = span(col, t0, t1)
        return -sum(
            (t1 - t0) * (y0 + y1) / 2 for (t0, y0), (t1, y1) in itertools.pairwise(pts)
        )

    def mv(col, t):
        return sample(col, t) * 1000 / v

    if i == 4:
        return {
            "ready": mv(1, 260),
            "loaded": mv(1, 700),
            "peak_uA": max(-row[2] * 1e6 for row in rows),
            "size": a["weak"] + a["main"],
        }
    if i == 5:
        return {
            "hit": min(y for _, y in span(1, 200, 590)) * 1000 / v,
            "miss": mv(2, 260),
            "restore": mv(2, 730),
            "iq_uA": integral(3, 350, 550) * 1e6 / 200,
            "size": sum(a.values()),
        }
    if i == 6:
        return {
            "up": mv(2, 235) - mv(1, 235),
            "down": mv(1, 640) - mv(2, 640),
            "energy_fJ": (integral(3, 0, 800) + integral(4, 0, 800) * a["ratio"] * 0.01)
            * v
            * 1e3,
            "size": 2 * a["pu"] + 2 * a["pd"] + 3 * a["buf"],
            "ratio": a["ratio"],
        }
    if i == 7:

        def edge(col, sgn):
            for j in range(1, len(times)):
                y0, y1 = rows[j - 1][col], rows[j][col]
                if y0 * sgn < v * 0.5 * sgn <= y1 * sgn:
                    return lerp(y0, times[j - 1], y1, times[j], v * 0.5)
            return 2000

        af, bf, ar, br = [edge(c, s) for s in (-1, 1) for c in (1, 2)]
        return {
            "fall_ps": abs(af - bf),
            "rise_ps": abs(ar - br),
            "delay_ps": max(af - 59, bf - 59, ar - 387, br - 387),
            "size": sum(a.values()) + a["tap"],
        }
    if i == 8:
        return {
            "noise_mV": max(abs(row[1]) * 1000 for row in rows),
            "eye": min(mv(3, 200) - mv(2, 200), mv(2, 530) - mv(3, 530)),
            "size": a["n"] + a["p"] + 4 * a["space"] + 6 * a["via"],
        }
    raise AssertionError(i)


def simulate(i, a, corner):
    rows, dc = run(deck(i, a, corner))
    if i == 3:
        values = [-r * 1e9 for r in rows[0][1:4]]
        metrics = {
            "err_nA": max(abs(x - 36000) for x in values),
            "span_nA": max(values) - min(values),
            "bias_mV": rows[0][4] * 1e3,
            "ref_uA": a["ib"],
            "size": (a["wr"] + 3 * a["wo"]) * a["lenq"],
        }
    elif i in (1, 2, 9):
        metrics = ac(i, a, rows, dc)
    else:
        metrics = tran(i, a, rows, PVT[corner][2] / 1000)
    if not all(map(math.isfinite, metrics.values())):
        raise SimulationError("nonfinite observations")
    return {k: round(v, 5) for k, v in metrics.items()}
