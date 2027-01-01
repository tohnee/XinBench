"""Self-test using only public calibration inputs and synthetic failure injection."""

from __future__ import annotations

import json
import subprocess
from concurrent.futures import ThreadPoolExecutor
from unittest.mock import patch

from . import (
    MANIFEST_SHA256,
    _isolated,
    _outside,
    _sentinels,
    _wave,
    grade,
    manifest,
    spice,
)
from .protocol import DIMS, GROUPS, HERE, IDS, contracts, fixtures, pack, require, sha

EXPECTED = {
    1: (7, 78, 8),
    2: (7, 78, 8),
    3: (7, 24, 4),
    4: (7, 46, 8),
    5: (7, 78, 8),
    6: (7, 38, 6),
    7: (7, 78, 8),
    8: (7, 78, 8),
    9: (7, 22, 4),
}


def geometry(case, i):
    require(tuple(len(case["groups"][g]) for g in GROUPS) == EXPECTED[i])
    active = case["active"]
    pos = [DIMS.index(dim) for dim in active]
    rows = case["conditions"]
    require(len({tuple(row[j] for j in pos) for row in rows.values()}) == len(rows))
    for key in case["groups"]["mix"]:
        for j in (2, 3, 4, 5):
            ref = [fixtures.PVT[p][j] for p in fixtures.PUBLIC]
            require(min(ref) <= rows[key][j] <= max(ref))
    for key, pair in case["edge_pairs"].items():
        a = rows[pair["anchor"]]
        b = rows[key]
        j = DIMS.index(pair["dimension"])
        require([p for p in range(6) if a[p] != b[p]] == [j] and j in pos)
        ref = [r[j] for r in fixtures.PVT.values()]
        require(b[j] < min(ref) or b[j] > max(ref))


def baseline_rows(i):
    # Exact independent replay from the official package and the private namespace.
    key = f"XB5-CKT-{i:02d}"
    case = manifest()["tasks"][key]
    geometry(case, i)
    params = contracts.trials(i)[0]
    control = {c: spice.simulate(i, params, c) for c in fixtures.PVT}
    return key, control


def exercise(key):
    i = IDS[key]
    raw = json.dumps(contracts.trials(i)[0])
    result = grade(key, raw)
    require(result["status"] == "ok" and result["diagnostic_only"] is True)
    require("pass" not in result and "score" not in result)
    require(raw not in json.dumps(result))
    for j, g in enumerate(GROUPS):
        part = result[g]
        require(part["planned"] == part["measured"] == EXPECTED[i][j])
        require(0 <= part["within"] <= part["measured"] and not part["errors"])
        require(part["all_within"] == (part["within"] == part["measured"]))
        require(
            all(w["metric"] not in ("ref_uA", "size", "ratio") for w in part["worst"])
        )
    return key, result


def adversarial():
    key = "XB5-CKT-01"
    raw = json.dumps(contracts.trials(1)[0])
    malformed = [
        None,
        {},
        [],
        True,
        1,
        1.2,
        "",
        "null",
        "[]",
        "{}",
        '{"wd":11,"wd":12,"rs":90,"ib":20}',
        '{"wd":11.0,"rs":90,"ib":20}',
        '{"wd":NaN,"rs":90,"ib":20}',
        '{"wd":true,"rs":90,"ib":20}',
        '{"wd":37,"rs":90,"ib":20}',
        '{"wd":11,"rs":90,"ib":20,"extra":0}',
        '{"wd":"1\\n.control","rs":90,"ib":20}',
        "[" * 2000 + "]" * 2000,
        "9" * 30000,
        " " * 100001,
    ]
    with patch("subprocess.run") as child:
        for value in malformed:
            require(grade(key, value)["status"] == "invalid_input")
        for value in ["XB5-CKT-10", "secret", [], None]:
            result = grade(value, raw)
            require(result["status"] == "unsupported_task" and result["id"] is None)
        child.assert_not_called()
    with patch("shutil.which", return_value=None):
        require(grade(key, raw)["status"] == "environment_error")
    with patch.object(spice, "run", return_value=([(1e5, 0, 0)], (0.0, 0.0))):
        try:
            _wave(1, "fixture")
        except spice.SimulationError:
            pass
        else:
            raise AssertionError("truncated output accepted")
    with patch.object(spice, "run", return_value=([(1, float("nan"), 1, 1, 1)], ())):
        try:
            _wave(3, "fixture")
        except spice.SimulationError:
            pass
        else:
            raise AssertionError("nonfinite output accepted")
    a = contracts.trials(1)[0]
    sample = spice.simulate(1, a, "P1")

    def synthetic(_, params, corner):
        if corner == "H3":
            raise subprocess.TimeoutExpired("secret", 12)
        if corner == "M01":
            raise OSError("secret")
        if corner == "H4_k":
            raise spice.SimulationError("secret")
        return sample

    with patch(__package__ + "._isolated", return_value=synthetic):
        result = grade(key, raw)
        require(result["status"] == "incomplete" and "secret" not in json.dumps(result))
        for g, err in zip(GROUPS, ("timeout", "tool", "measurement"), strict=True):
            part = result[g]
            require(
                part["errors"] == {err: 1}
                and part["all_within"] is None
                and part["measured"] == part["planned"] - 1
            )
        require(result["edge"]["paired"]["H3_mv"] is None)
        require(result["edge"]["paired"]["H4_k"] is None)
    require(_sentinels(1, {"bw_MHz": 0}) == ("bw_MHz",))
    require(_sentinels(2, {"ugb_MHz": 0}) == ("ugb_MHz", "pm_deg"))
    require("delay_ps" in _sentinels(7, {"delay_ps": 1613}))
    require(
        not _outside(1, (1, 2)) and not _outside(2, (1, 2)) and _outside(0.99, (1, 2))
    )
    return len(malformed)


def main():
    m = manifest()
    identity = id(fixtures.PVT)
    before = pack(fixtures.PVT)
    require(spice.PVT is fixtures.PVT)
    with ThreadPoolExecutor(max_workers=4) as pool:
        controls = dict(pool.map(baseline_rows, IDS.values()))
    observed = {key: {} for key in IDS}

    def watch(i, conditions):
        run = _isolated(i, conditions)

        def remember(index, params, corner):
            row = run(index, params, corner)
            if corner in fixtures.PVT:
                observed[f"XB5-CKT-{index:02d}"][corner] = row
            return row

        return remember

    with (
        patch(__package__ + "._isolated", side_effect=watch),
        ThreadPoolExecutor(max_workers=4) as pool,
    ):
        reports = dict(pool.map(exercise, IDS))
    require(observed == controls)
    for key, rows in controls.items():
        i = IDS[key]
        require(any(not x[-1] for x in contracts.worst(i, rows)))
        require(
            reports[key]["static_violations"]
            or not reports[key]["baseline"]["all_within"]
        )
    malformed = adversarial()
    require(
        spice.PVT is fixtures.PVT
        and id(fixtures.PVT) == identity
        and before == pack(fixtures.PVT)
    )
    require(pack(m) == pack(manifest()))
    evidence = {
        "source": "public calibration row 0 of each circuit; no model submissions",
        "manifest_sha256": MANIFEST_SHA256,
        "implementation_sha256": sha((HERE / "__init__.py").read_bytes()),
        "verified_sha256": sha((HERE / "verify.py").read_bytes()),
        "original_replay_identical": sum(len(r) for r in controls.values()),
        "malformed_rejected": malformed,
        "unsupported_ids": 4,
        "groups": {g: sum(r[g]["measured"] for r in reports.values()) for g in GROUPS},
        "isolation_preserved": True,
        "error_injection": [
            "missing_binary",
            "truncated_wave",
            "nonfinite_wave",
            "timeout",
            "tool",
            "measurement",
        ],
        "within_controls": {
            k: [r[g]["within"] for g in GROUPS] for k, r in reports.items()
        },
    }
    print(json.dumps(evidence, ensure_ascii=False, sort_keys=True, indent=2))


if __name__ == "__main__":
    main()
