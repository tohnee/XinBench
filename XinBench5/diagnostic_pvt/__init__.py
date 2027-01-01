"""Independent post-test operating-condition diagnostics. No official score or model calls."""

from __future__ import annotations

import collections
import itertools
import json
import math
import re
import shutil
import subprocess
from types import FunctionType

from .protocol import GROUPS, HERE, IDS, build, pack, require, sha

if __package__ and "." in __package__:
    from ..circuits import spice
else:
    from circuits import spice

MANIFEST_SHA256 = "33d685d15e868afd59b584eba629615d9f21337b61684fd15fb455f50091bf8f"
_EXPECTED_COLS = {1: 3, 2: 3, 3: 5, 4: 3, 5: 4, 6: 5, 7: 3, 8: 4, 9: 3}
_SWEEPS = {1: (561, 1e5, 1e12), 2: (561, 1e5, 1e12), 9: (349, 1e7, 8e9)}


def manifest():
    """Validate the read-only matrix including source files, then return a fresh copy."""
    raw = (HERE / "matrix.json").read_bytes()
    lock = json.loads((HERE / "matrix.lock.json").read_bytes())
    require(sha(raw) == MANIFEST_SHA256 == lock["matrix"])
    # The original lock records the pre-test protocol. The release differs
    # only in how it authenticates the public circuit modules.
    require(
        sha((HERE / "matrix.lock.json").read_bytes())
        == "2fbc94594246144b12fd52a959a16b554d1e4daf88a7c17828a22e048f1221fc"
    )
    require(
        sha((HERE / "protocol.py").read_bytes())
        == "3dce14a72c15d40e1247c0403d9a6b391392312e57f0975358b697c011a52606"
    )
    require(raw == pack(build()) + b"\n")
    return json.loads(raw)


def _tool():
    binary = shutil.which("ngspice")
    if not binary:
        raise FileNotFoundError
    out = subprocess.run(
        [binary, "-n", "-v"],
        env={"LC_ALL": "C"},
        capture_output=True,
        timeout=5,
        check=True,
    )
    if not re.search(rb"\bngspice-47\b", out.stdout + out.stderr):
        raise RuntimeError("ngspice version mismatch")


def _unique(pairs):
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError
    return result


def _reject(value):
    raise ValueError


def _smallint(value):
    if len(value) > 4:
        raise ValueError
    return int(value)


def _parse(i, raw):
    if type(raw) is not str or len(raw) > 100000:
        raise ValueError
    params = json.loads(
        raw,
        object_pairs_hook=_unique,
        parse_int=_smallint,
        parse_float=_reject,
        parse_constant=_reject,
    )
    spice.check_sizes(i, params)
    return params


def _wave(i, net):
    """Original fixed batch runner plus explicit analysis shape/completion checks."""
    rows, dc = spice.run(net)
    if (
        not rows
        or len(dc) != {1: 2, 2: 1}.get(i, 0)
        or any(
            len(row) != _EXPECTED_COLS[i] or not all(map(math.isfinite, row))
            for row in rows
        )
        or not all(map(math.isfinite, dc))
        or any(a[0] >= b[0] for a, b in itertools.pairwise(rows))
    ):
        raise spice.SimulationError("wave shape")
    if i == 3:
        valid = len(rows) == 1
    elif i in _SWEEPS:
        count, low, high = _SWEEPS[i]
        valid = len(rows) == count and rows[0][0] == low and rows[-1][0] == high
    else:
        valid = rows[0][0] == 0 and math.isclose(rows[-1][0], 8e-10, rel_tol=1e-9)
    if not valid:
        raise spice.SimulationError("truncated analysis")
    return rows, dc


def _isolated(i, conditions):
    # The three original functions reference PVT as a module global. Bind their
    # unchanged, trusted bytecode to a private namespace for this call only.
    # No user-controlled code, node names, strings or paths are executed.
    context = vars(spice).copy()
    context.update(PVT=conditions, run=lambda net: _wave(i, net))
    for fn in (spice.build_deck, spice.deck, spice.simulate):
        context[fn.__name__] = FunctionType(
            fn.__code__, context, fn.__name__, fn.__defaults__
        )
    return context["simulate"]


def _outside(value, limits):
    lo, hi = limits
    return (lo is not None and value < lo) or (hi is not None and value > hi)


def _sentinels(i, row):
    if i == 1 and row["bw_MHz"] == 0:
        return ("bw_MHz",)
    if i == 2 and row["ugb_MHz"] == 0:
        return ("ugb_MHz", "pm_deg")
    if i == 7 and row["delay_ps"] > 800:
        return ("fall_ps", "rise_ps", "delay_ps")
    return ()


def _summarize(i, case, group, rows, errors):
    names = case["groups"][group]
    values = {corner: rows[corner] for corner in names if corner in rows}
    thresholds = {
        k: v for k, v in case["thresholds"].items() if k not in case["static"]
    }
    failed = {
        corner: [k for k, lim in thresholds.items() if _outside(row[k], lim)]
        for corner, row in values.items()
    }
    within = sum(not hits for hits in failed.values())
    worst = []
    if values:
        for k, (lo, hi) in thresholds.items():
            for bound, op, fn, sign in ((lo, ">=", min, 1), (hi, "<=", max, -1)):
                if bound is None:
                    continue
                name = fn(values, key=lambda n: values[n][k])
                val = values[name][k]
                worst.append(
                    {
                        "metric": k,
                        "op": op,
                        "limit": bound,
                        "corner": name,
                        "value": val,
                        "margin": round(sign * (val - bound), 5),
                        "sentinel": k in _sentinels(i, values[name]),
                    }
                )
    result = {
        "planned": len(names),
        "measured": len(values),
        "within": within,
        "all_within": (within == len(names)) if len(values) == len(names) else None,
        "violations": {
            k: sum(k in hits for hits in failed.values()) for k in thresholds
        },
        "errors": dict(collections.Counter(errors[c] for c in names if c in errors)),
        "worst": worst,
        "missing_crossing": sum(bool(_sentinels(i, row)) for row in values.values()),
    }
    if group == "edge":
        pairs = {}
        for name in names:
            anchor = case["edge_pairs"][name]["anchor"]
            if name not in values or anchor not in rows:
                pairs[name] = None
                continue
            before = [
                k for k, lim in thresholds.items() if _outside(rows[anchor][k], lim)
            ]
            pairs[name] = {
                "anchor": anchor,
                "violations": failed[name],
                "new": [k for k in failed[name] if k not in before],
                "resolved": [k for k in before if k not in failed[name]],
            }
        result["paired"] = pairs
    return result


def _diagnose(i, params, case):
    run = _isolated(i, case["conditions"])
    rows = {}
    errors = {}
    for group in GROUPS:
        for corner in case["groups"][group]:
            try:
                row = run(i, params, corner)
                if row.keys() != case["thresholds"].keys() or not all(
                    map(math.isfinite, row.values())
                ):
                    raise spice.SimulationError("invalid measurement")
                rows[corner] = row
            except subprocess.TimeoutExpired:
                errors[corner] = "timeout"
            except (OSError, subprocess.SubprocessError):
                errors[corner] = "tool"
            except (
                spice.SimulationError,
                ArithmeticError,
                ValueError,
                IndexError,
                StopIteration,
            ):
                errors[corner] = "measurement"
    results = {group: _summarize(i, case, group, rows, errors) for group in GROUPS}
    results["status"] = "incomplete" if errors else "ok"
    if rows:
        first = next(iter(rows.values()))
        results["static_violations"] = [
            k for k in case["static"] if _outside(first[k], case["thresholds"][k])
        ]
    return results


def grade(id, raw_answer):
    """Assess only one bounded JSON design. No raw inputs, traces or simulator logs in results."""
    known = type(id) is str and id in IDS
    result = {
        "id": id if known else None,
        "diagnostic_only": True,
        "manifest_sha256": MANIFEST_SHA256,
        "status": "unsupported_task",
        "static_violations": None,
        **dict.fromkeys(GROUPS),
    }
    if not known:
        return result
    i = IDS[id]
    try:
        params = _parse(i, raw_answer)
    except (ValueError, RecursionError, OverflowError):
        result["status"] = "invalid_input"
        return result
    try:
        case = manifest()["tasks"][id]
        _tool()
    except (
        OSError,
        subprocess.SubprocessError,
        RuntimeError,
        ValueError,
        KeyError,
        TypeError,
        RecursionError,
    ):
        result["status"] = "environment_error"
        return result
    result.update(_diagnose(i, params, case))
    return result
