"""Derive independent engineering observations. A missing EDA verdict is always null."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from lab import H, get, json, need, sha


def read(name):
    return json.loads((H / name).read_bytes())


def write_summary():
    data = get()
    inv = read("inventory.json")
    need(
        not inv["on_path"]["xrun"] and not inv["executable_names_in_search"],
        "recheck commercial tool availability",
    )
    rows = []

    def add(n, status, details, files, limit):
        k, _r, _h, _f, v = data[n]
        row = {
            "id": k,
            "answer_sha256": v["answer_sha256"],
            "record_sha256": v["record_sha256"],
            "harness_sha256": v["harness"],
            "official_score": None,
            "official_status": "blocked_no_xcelium",
            "diagnostic": status,
            "measurements": details,
            "limits": limit,
            "evidence": files,
        }
        rows.append(row)

    a = read("direct.json")
    b = read("width.json")
    need(
        b["original"]["rc"] == 0
        and b["submission"]["rc"] != 0
        and "0xAAAAAA accepted" in str(b["original"]),
        "width control",
    )
    need(
        a["submitted_direct"]["rc"] == 1
        and all(
            "out of range for assignment of 22-bit" in str(x)
            for x in [a["submitted_direct"], b["submission"]]
        ),
        "direct branch",
    )
    need(
        a["slang_self"]["rc"] == a["own_pair"]["rc"] == 0
        and a["slang_original"]["rc"] == 1
        and "undefined-param-override" in a["slang_original"]["log"],
        "elaboration controls",
    )
    invalid = a["original_dut"]["missing_parameters"]
    need(
        len(invalid) == 9 and a["original_dut"]["stage"] == "compile",
        "unknown overrides",
    )
    evidence = ["direct.json", "width.json"]
    details = {
        "address_hex": "0xAAAAAA",
        "address_bits_submitted": 22,
        "address_bits_original": 24,
        "original_accepted_probe": True,
        "submitted_accepted_probe": False,
        "original_cocotb_script_against_submission": "failed_width",
        "own_dut_and_tb": "ran",
        "undefined_named_parameters": invalid,
        "paths_as_submitted": list(data["0001"][3]),
        "paths_in_fixture": list(data["0001"][1]["patch"]),
    }
    ref = read("reference.json")
    need(ref["rc"] == 0 and ref["summary"] == [["4", "0"]], "full reference")
    details.update(
        full_reference_returncode=ref["rc"], full_reference_check_counts=ref["summary"]
    )
    evidence.append("reference.json")
    add(
        "0001",
        "incompatible_with_original_fixture",
        details,
        evidence,
        "按内容识别两个 basename。原 direct 分支测试代码未改动，重定向了本地路径。Xcelium 覆盖率分支未执行。",
    )
    m = read("dram.json")
    need(
        m["idle"]["observe"]["concurrent"] == 0
        and m["driven"]["observe"]["concurrent"] == 2
        and m["driven"]["observe"]["boundaries"] == 3,
        "DRAM controls",
    )
    stats = {}
    evidence = ["dram.json"]
    if "submission_prefix" in m:
        need(
            m["submission_prefix"]["rc"] == 0
            and m["submission_prefix"]["observe"]["cycles"] == 65000,
            "prefix",
        )
        stats["icarus_prefix"] = m["submission_prefix"]["observe"]
    if (H / "coverage_0004.json").exists():
        vl = read("coverage_0004.json")
        evidence.append("coverage_0004.json")
        if vl.get("rc") == 0 and vl.get("observe", {}).get("cycles", 0) > 2000000:
            stats["verilator_full"] = vl["observe"]
            stats["verilator_points"] = vl.get("dut_coverage", {})
    need(
        "verilator_full" in stats and "icarus_prefix" in stats,
        "DRAM simulations incomplete",
    )
    for key in ("icarus_prefix", "verilator_full"):
        stats[key].pop(
            "ready", None
        )  # Candidate declares the wire but the original DUT does not drive it.
    add(
        "0004",
        "full_stimulus_observed"
        if "verilator_full" in stats
        else "partial_stimulus_observed",
        stats,
        evidence,
        "只统计外部监视器可见的事件，不能重建 IMC 的 92% 综合覆盖率门槛。",
    )
    z = read("sram.json")
    a = z[data["0024"][0]]
    need(
        not a["idle"]["all_bins"]
        and a["driven"]["all_bins"]
        and a["submission"]["all_bins"],
        "SRAM monitor",
    )
    evidence = ["sram.json"]
    stats = dict(a["submission"]["observe"])
    if (H / "coverage_0024.json").exists():
        vl = read("coverage_0024.json")
        stats["verilator_points"] = vl.get("dut_coverage", {})
        need(
            vl.get("rc") == 0
            and all(
                vl["observe"][key] == stats[key]
                for key in ["cycles", "a_write", "b_write", "opmask", "samewrite"]
            ),
            "0024 independent replication",
        )
        evidence.append("coverage_0024.json")
    add(
        "0024",
        "observed_bins_met",
        stats,
        evidence,
        "检测使能组合、边界、同异址读写和冲突等自定义观察项。无法判断 IMC 综合覆盖率是否达到 100%。",
    )
    q = z[data["0026"][0]]
    normal = q["submission"][0]
    mutations = q["submission"][1:]
    need(
        all(x["stage"] == "run" and x["rc"] == 0 for x in q["starter"])
        and len(q["starter"]) == 5
        and normal["rc"] == 0
        and "Checked 128 clock cycles and 256 port outputs." in normal["tail"],
        "checker controls",
    )
    need(
        len(mutations) == 4
        and all(
            x["stage"] == "run"
            and x["rc"] == 1
            and x["mismatches"] > 0
            and "FATAL:" in x["tail"]
            and x["define"] == ["BUG_" + str(i) + "=1"]
            for i, x in enumerate(mutations)
        ),
        "checker",
    )
    add(
        "0026",
        "all_original_mutations_detected",
        {
            "clean_cycles": 128,
            "clean_port_checks": 256,
            "starter_detected": 0,
            "detected": 4,
            "total_mutations": 4,
            "port_mismatches_by_bug": [x["mismatches"] for x in mutations],
        },
        ["sram.json"],
        "使用原始 DUT 和 BUG_0 至 BUG_3 宏，在 Icarus 上重现原测试的退出码要求。",
    )
    q = read("sva.json")
    base = q["baseline"]["cases"][0]
    ctrl = q["challenge"]["cases"]
    need(
        q["baseline"]["source_sha256"] == data["0028"][4]["answer_sha256"]
        and all(
            x["rc"] == 0 and "MON_RESULT cycles=505" in x["log"]
            for x in [base, ctrl[0]]
        ),
        "assertion controls",
    )
    names = [
        "a_read_first",
        "b_read_first",
        "chip_disabled",
        "chip_disabled",
        "a_output_hold",
        "b_output_hold",
        "a_write",
        "b_write",
        "memory_hold",
    ]
    need(
        len(ctrl) == 10
        and all(
            x["fault"] == i
            and x["rc"] != 0
            and "Assertion failed" in x["log"]
            and ".ap_" + name + ":" in x["log"]
            for i, (x, name) in enumerate(zip(ctrl[1:], names), 1)
        ),
        "assertion challenge",
    )
    add(
        "0028",
        "all_independent_mutations_detected",
        {
            "cycles": 505,
            "addr_width": 2,
            "data_width": 4,
            "detected": 9,
            "total_mutations": 9,
            "triggered_assertions": names,
        },
        ["sva.json"],
        "Verilator 二态仿真，尺寸来自原上游。激励与九种数据通路注错为独立构造，不等同原 cocotb 与 Xcelium 断言覆盖率。",
    )
    need(
        len(rows) == 5
        and len({q["id"] for q in rows}) == 5
        and all(x["official_score"] is None for x in rows),
        "rows",
    )
    artifacts = sorted(
        {p for row in rows for p in row["evidence"]} | {"inventory.json"}
    )
    out = {
        "task_count": 5,
        "official_graded": 0,
        "official_blocked": 5,
        "independent_only": True,
        "include_in_official_score": False,
        "source": "NVIDIA CVDP 1.1.0",
        "original_model_receipts": "XinBench/results/00-commercial",
        "environment": "inventory.json",
        "rows": rows,
        "evidence_sha256": {p: sha((H / p).read_bytes()) for p in artifacts},
    }
    blob = json.dumps(out, ensure_ascii=False, indent=2) + "\n"
    if sys.argv[1:] == ["--check"]:
        need((H / "summary.json").read_text() == blob, "stale summary")
    else:
        (H / "summary.json").write_text(blob)
    print([r["diagnostic"] for r in rows])


if __name__ == "__main__":
    write_summary()
