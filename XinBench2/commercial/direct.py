"""CVDP DRAM 0001. Separate the official direct service and fixture-compatible TB test."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from lab import PY, SLANG, H, get, iv, json, probe, re, run, tmp


def direct(src, h, t=480):
    with tmp() as x:
        w = Path(x)
        for q in ["test_runner.py", "test_dramcntrl.py"]:
            (w / q).write_text(h["src/" + q])
        (w / "dramcntrl.sv").write_text(src)
        ext = {
            "SIM": "icarus",
            "TOPLEVEL_LANG": "verilog",
            "VERILOG_SOURCES": str(w / "dramcntrl.sv"),
            "TOPLEVEL": "dramcntrl",
            "MODULE": "test_dramcntrl",
            "PYTHONPATH": str(w),
            "WAVE": "False",
            "COCOTB_RANDOM_SEED": "42",
            "VIRTUAL_ENV": str(PY),
        }
        rc, txt = run(
            w,
            [
                PY / "bin/python3",
                "-B",
                "-m",
                "pytest",
                "-s",
                "-p",
                "no:cacheprovider",
                "test_runner.py",
                "-v",
            ],
            t=t,
            ext=ext,
        )
        summary = re.findall(r"TEST DONE\.\s+PASSED=(\d+),\s+FAILED=(\d+)", txt)
        lines = [
            line[-290:]
            for line in txt.splitlines()
            if any(
                t in line
                for t in [
                    "Error:",
                    "TEST DONE.",
                    "[FAIL]",
                    "[PASS]",
                    "AssertionError",
                    "Traceback",
                    "[error]",
                    "ValueError",
                    "Overall:",
                    "failed,",
                    "passed,",
                    "FATAL:",
                ]
            )
        ]
        return {"rc": rc, "summary": summary, "lines": lines[-24:], "tail": txt[-730:]}


def test(dut, tb):
    stage, rc, txt = iv([dut, tb], ["dramcntrl_tb"])
    return {
        "stage": stage,
        "rc": rc,
        "log": txt[:2500],
        "missing_parameters": sorted(
            set(re.findall(r"parameter `(\w+)` not found", txt))
        ),
    }


def contract(dut, tb):
    with tmp() as x:
        w = Path(x)
        (w / "dut.sv").write_text(dut)
        (w / "tb.sv").write_text(tb)
        rc, txt = run(
            w,
            [
                SLANG,
                "--lint-only",
                "--top",
                "dramcntrl_tb",
                "--disable-local-includes",
                "--max-include-depth",
                "0",
                "dut.sv",
                "tb.sv",
            ],
            t=20,
        )
        return {"rc": rc, "log": txt[:1950]}


def main():
    probe()
    d = get()
    k, _r, h, f, _v = d["0001"]
    orig = h["src/dramcntrl.sv"]
    src = f["dramcntrl.sv"]
    tb = f["dramcntrl_tb.sv"]
    res = {"id": k}

    def log(name, obj):
        print(name, str(obj)[:295], flush=True)
        res[name] = obj
        (H / "direct.json").write_text(json.dumps(res, indent=2) + "\n")

    log("original_dut", test(orig, tb))
    log("slang_original", contract(orig, tb))
    log("slang_self", contract(src, tb))
    log("own_pair", test(src, tb))
    log("submitted_direct", direct(src, h))


if __name__ == "__main__":
    main()
