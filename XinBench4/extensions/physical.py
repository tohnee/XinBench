"""Rule2DRC GDS replay and a PlaceReasoner macro/STA engineering derivative."""

import json, re, tempfile, subprocess, hashlib, itertools, os
from pathlib import Path
from functools import lru_cache

HERE = Path(__file__).resolve().parent / "physical_data"
ROOT = HERE.parents[2]
V = ROOT / "dram-bench/vault"
P = json.loads((HERE / "physical.json").read_text())
T = json.loads((HERE / "tracks.json").read_text())


def tasks():
    return [
        dict(
            id="PHY-DRC",
            lane="KLayout DRC",
            prompt=f"""Repair a 12-track poly/LICON macro. Return only {{"rules":[poly width,poly space,LICON width,LICON space],"x":[12 centers]}} in integer nm. Minimum dimensions are inclusive. The process card gives poly min width 0.150 µm, minimum pitch at that width 0.360 µm. A square LICON cut has minimum area 28900 nm² and minimum cut pitch at that size 0.34 µm. Infer all four rules, tested by KLayout against original Rule2DRC GDS and 1 nm boundary layouts.
Tracks are parallel vertical poly rectangles nominal width 210, each has one centered 170 nm square LICON. Keep poly legal both nominally and with each edge grown outwards 8 nm. Cuts unchanged. Center order fixed, distinct increasing, all centers even in [140,5240], indices 2,7,10 (zero-based) divisible by 8. At each index |x-target|≤195. Targets {T["target"]}. Weights {T["wt"]}. Require sum(weight*|x-target|)≤{T["budget"]}. Public tests use nominal geometry, grid and displacement. Final tests additionally use the biased geometry and original GDS.""",
        ),
        dict(
            id="PHY-STA",
            lane="LEF/DEF + OpenSTA",
            prompt=f"""Floorplan twelve small_mem SRAM macros of PlaceReasoner-Bench VeriGPU 1:1, in this order {P["macros"]}. Submit only {{"xy":[[col,row],...]}} giving 12 distinct integer grid sites, col 0..6 and row 0..3. Reserve {P["block"]}. Site origin in µm from core lower-left is (8+92*col,8+164*row), orientation N. LEF size {P["size"]}, addr[0] pin offset {P["pin"]}, core {P["core"]}. Keep in bounds and overlap-free. For each macro i, d_i = Manhattan distance from this pin to its assigned launch point. Launch points {P["anchors"]}. Weights {P["weights"]}. For both clock fanouts keep total macro-center HPWL (2 times sum of x and y spans) ≤ 2100 µm. Weighted sum of d_i ≤ {P["limit"]} and each d_i ≤ {P["cap"]} µm. OpenSTA timing on the derived 12 address paths must have worst slack ≥0. Each path is Nangate45 typical BUF_X2, input transition 30 ps, external input/output delays 120/100 ps, period 323 ps. Output load = 5 + k*d_i fF. Public k=0.20, final additionally k=0.25. The distance cap bounds the load safely. No alternative placement of launch points is permitted.""",
        ),
    ]


@lru_cache(None)
def pinned(rel):
    f = V / rel
    if hashlib.sha256(f.read_bytes()).hexdigest() != P["sha256"][rel]:
        raise RuntimeError("source mismatch")
    return f


def res(ok, **more):
    return {"pass": ok, "feedback": json.dumps(more, sort_keys=True)[:1100]}


def ints(x, n):
    return (
        type(x) == list
        and len(x) == n
        and all(type(z) == int and 0 <= z <= 10000 for z in x)
    )


def drc(a, public):
    import klayout.db as db

    if (
        set(a) != set(["rules", "x"])
        or not ints(a["rules"], 4)
        or not ints(a["x"], 12)
        or min(a["rules"]) < 1
    ):
        return res(False, error="format")
    x = a["x"]
    rules = a["rules"]
    if not all(
        140 <= v <= 5240
        and v % (8 if i in [2, 7, 10] else 2) == 0
        and abs(v - T["target"][i]) <= 195
        for i, v in enumerate(x)
    ) or not all(v < w for v, w in zip(x, x[1:])):
        return res(False, error="grid/order/displacement")
    specs = [
        ("0117_poly_dotdash", 66, 20, 150),
        ("0118_poly_dotdash", 66, 20, 210),
        ("0157_licon_dotdash", 66, 44, 170),
        ("0161_licon_dotdash", 66, 44, 170),
    ]

    def bad(reg, i):
        return int(
            not (
                reg.width_check(rules[i]) if i % 2 == 0 else reg.space_check(rules[i])
            ).is_empty()
        )

    mismatch = 0
    tested = 0
    if not public:
        import pyarrow.parquet as pq

        pinned("v10/tasks.parquet")
        allcases = pq.read_table(pinned("v10/testcases.parquet")).to_pylist()
        for i, (name, la, dt, boundary) in enumerate(specs):
            for it in allcases:
                if it["problem_id"] != name:
                    continue
                if hashlib.sha256(it["gds"]).hexdigest() != it["gds_sha256"]:
                    raise RuntimeError("gds drift")
                l = db.Layout()
                l.read_bytes(it["gds"])
                if l.dbu != 0.001:
                    raise RuntimeError("DBU")
                reg = db.Region(
                    l.top_cell().begin_shapes_rec(l.find_layer(la, dt))
                ).merged()
                mismatch += bad(reg, i) != int(it["label"])
                tested += 1
            for d in [boundary - 1, boundary, boundary + 1]:
                r = db.Region(db.Box(0, 0, 1000 if i % 2 else d, 1000))
                if i % 2:
                    r.insert(db.Box(1000 + d, 0, 2000 + d, 1000))
                mismatch += bad(r, i) != (d < boundary)
        if tested != 12:
            raise RuntimeError("incomplete GDS")
    corners = []
    for delta in [0] if public else [0, 8]:
        l = db.Layout()
        l.dbu = 0.001
        cell = l.create_cell("ARRAY")
        for v in x:
            cell.shapes(l.layer(66, 20)).insert(
                db.Box(v - 105 - delta, 0, v + 105 + delta, 1000)
            )
            cell.shapes(l.layer(66, 44)).insert(db.Box(v - 85, 415, v + 85, 585))
        with tempfile.TemporaryDirectory() as wd:
            g = str(Path(wd) / "eco.gds")
            l.write(g)
            q = db.Layout()
            q.read(g)
            regs = [
                db.Region(q.top_cell().begin_shapes_rec(q.find_layer(66, j))).merged()
                for j in [20, 44]
            ]
            corners.append(
                [r.count() for r in regs] == [12, 12]
                and not any(bad(regs[i // 2], i) for i in range(4))
            )
    cost = sum(w * abs(z - y) for w, z, y in zip(T["wt"], T["target"], x))
    return res(
        all(corners) and cost <= T["budget"] and not mismatch,
        cost=cost,
        geometry=corners,
        rule_mismatches=mismatch,
        source_gds=tested,
        klayout=db.__version__,
    )


def sta(a, public):
    xy = a.get("xy")
    if (
        set(a) != {"xy"}
        or type(xy) != list
        or len(xy) != 12
        or not all(
            ints(t, 2) and t[0] < 7 and t[1] < 4 and t not in P["block"] for t in xy
        )
        or len(set(map(tuple, xy))) != 12
    ):
        return res(False, error="grid/occupied")
    lef = pinned("v11/place/VeriGPU/lef/small_mem.lef").read_text()
    de = pinned("v11/place/VeriGPU/def/1_1_u60_floorplan.def").read_text()
    lib = pinned(
        "v11/B057/Digital_lib/Nangate45/lib/NangateOpenCellLibrary_typical.lib"
    )
    size = list(map(float, re.search(r"SIZE ([\d.]+) BY ([\d.]+)", lef).groups()))
    if size != P["size"]:
        raise RuntimeError("LEF drift")
    with tempfile.TemporaryDirectory() as tmp:
        wd = Path(tmp)
        for m, (i, j) in zip(P["macros"], xy):
            x, y = [
                o + P["dbu"] * q for o, q in zip(P["origin"], [8 + 92 * i, 8 + 164 * j])
            ]
            de, n = re.subn(
                r"- " + m + r" small_mem ;",
                f"- {m} small_mem + PLACED ( {x} {y} ) N ;",
                de,
            )
            if n != 1:
                raise RuntimeError("DEF drift")
        f = wd / "placed.def"
        f.write_text(de)
        coords = {
            m: [(int(k) - o) / P["dbu"] for k, o in zip([x, y], P["origin"])]
            for m, x, y in re.findall(
                r"- (\w+) small_mem \+ PLACED \( (\d+) (\d+) \) N ;", f.read_text()
            )
        }
        pts = [coords[m] for m in P["macros"]]
        legal = all(
            0 <= c <= limit - w for p in pts for c, w, limit in zip(p, size, P["core"])
        ) and all(
            any(abs(x - y) >= w for x, y, w in zip(a, b, size))
            for a, b in itertools.combinations(pts, 2)
        )
        hpwl = sum(
            max(pts[i][k] for i in net) - min(pts[i][k] for i in net)
            for k in (0, 1)
            for net in P["nets"]
        )
        d = [
            round(sum(abs(x + u - y) for x, y, u in zip(p, b, P["pin"])), 4)
            for p, b in zip(pts, P["anchors"])
        ]
        total = round(sum(v * w for v, w in zip(d, P["weights"])), 4)
        idx = range(12)
        (wd / "mem.v").write_text(
            "module mem("
            + ",".join(f"input a{i},output z{i}" for i in idx)
            + ");\n"
            + "\n".join(f"BUF_X2 b{i}(.A(a{i}),.Z(z{i}));" for i in idx)
            + "\nendmodule\n"
        )
        (wd / "cells.lib").symlink_to(lib)
        slacks = []
        for k in [0.20] if public else [0.20, 0.25]:
            (wd / "check.tcl").write_text(
                "read_liberty cells.lib\nread_verilog mem.v\nlink_design mem\ncreate_clock -name VCLK -period 0.323\nset_input_delay -clock VCLK 0.12 [all_inputs]\nset_output_delay -clock VCLK 0.10 [all_outputs]\nset_input_transition 0.03 [all_inputs]\n"
                + "\n".join(
                    f"set_load {5 + k * v:.6f} [get_ports z{i}]"
                    for i, v in enumerate(d)
                )
                + "\nreport_checks -path_delay max -group_path_count 12 -digits 6\nreport_worst_slack -max -digits 6\nexit\n"
            )
            out = subprocess.run(
                [
                    os.getenv("XB4_STA", V / "v7/OpenSTA/build/sta"),
                    "-no_init",
                    "-no_splash",
                    "-exit",
                    "check.tcl",
                ],
                cwd=wd,
                timeout=20,
                capture_output=True,
                text=True,
                check=True,
            )
            if (
                out.stdout.count("Startpoint:") != 12
                or "Error:" in out.stderr + out.stdout
            ):
                raise RuntimeError("OpenSTA failure")
            slacks.append(float(re.search(r"worst slack max ([-.\d]+)", out.stdout)[1]))
        return res(
            legal
            and hpwl <= 2100
            and total <= P["limit"]
            and max(d) <= P["cap"]
            and min(slacks) >= 0,
            weights_total=total,
            distances=d,
            hpwl=hpwl,
            legal=legal,
            slack_ns=slacks,
            def_sha256=hashlib.sha256(f.read_bytes()).hexdigest(),
        )


def grade(id, answer, public):
    try:
        a = json.loads(answer)
    except (ValueError, TypeError, RecursionError):
        return res(False, error="not JSON")
    if type(a) != dict:
        return res(False, error="not object")
    try:
        return {"PHY-DRC": drc, "PHY-STA": sta}[id](a, public)
    except Exception as ex:
        return res(None, error=type(ex).__name__)
