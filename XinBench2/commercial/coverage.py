"""Open-source coverage is supplementary. Do not compare numeric coverage against IMC thresholds."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import dram
import sram
from lab import VL, H, get, json, probe, re, run, sha, tmp


def cov(data):
    out = {}
    for line in data.decode(errors="replace").splitlines():
        if not line.startswith("C '"):
            continue
        meta, count = line[3:].rsplit("' ", 1)
        fields = dict(
            chunk.split(chr(2), 1) for chunk in meta.split(chr(1)) if chr(2) in chunk
        )
        if fields.get("f") != "dut.sv":
            continue
        group = fields.get("page", "other").split("/")[0]
        total = out.setdefault(group, {"covered": 0, "count": 0})
        total["count"] += 1
        total["covered"] += int(int(count) > 0)
    return out


def evaluate(dut, src, name, observer):
    with tmp() as x:
        w = Path(x)
        (w / "dut.sv").write_text(dut)
        (w / "stim.sv").write_text(src)
        (w / "app.sv").write_text(
            observer.replace(name + ".", "app.t.")
            + "\nmodule app;"
            + name
            + " t();observe obs();endmodule\n"
        )
        cmd = [
            VL / "bin/verilator",
            "--binary",
            "--timing",
            *(
                ["--coverage-line", "-O3", "-MAKEFLAGS", "OPT_FAST=-O2"]
                if name == "dramcntrl_tb"
                else ["--coverage"]
            ),
            "-Wno-fatal",
            "--top-module",
            "app",
            "-j",
            "2",
            "dut.sv",
            "stim.sv",
            "app.sv",
        ]
        rc, text = run(w, cmd, t=420)
        if rc:
            lines = [line for line in text.splitlines() if "%Error" in line]
            return {"build": rc, "errors": lines[:10], "tail": text[-480:]}
        rc, txt = run(w, [w / "obj_dir/Vapp"], t=720)
        rec = {
            "build": 0,
            "rc": rc,
            "observe": {
                k: int(v)
                for k, v in re.findall(
                    r"(\w+)=(\d+)", txt.split("MON ")[-1].split("\n")[0]
                )
            }
            if "MON " in txt
            else {},
            "log": txt[:1600],
        }
        if (w / "coverage.dat").is_file():
            blob = (w / "coverage.dat").read_bytes()
            rec["dut_coverage"] = cov(blob)
            rec["coverage_sha256"] = sha(blob)
            rec["sample"] = blob.splitlines()[1].decode(errors="replace")[:300]
        return rec


def main():
    probe()
    records = get()
    results = {}
    for n, name, obs in [
        ("0004", "dramcntrl_tb", dram.MON),
        ("0024", "cvdp_sram_fd_tb", sram.MON),
    ]:
        if len(sys.argv) > 1 and n != sys.argv[1]:
            continue
        k, _r, h, f, _v = records[n]
        dut = next(text for k0, text in h.items() if k0.endswith(".sv"))
        results[k] = evaluate(dut, next(iter(f.values())), name, obs)
        print(k, str(results[k])[:350], flush=True)
        (H / ("coverage_" + n + ".json")).write_text(
            json.dumps(results[k], indent=2) + "\n"
        )


if __name__ == "__main__":
    main()
