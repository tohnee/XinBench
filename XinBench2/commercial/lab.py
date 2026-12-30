"""Local macOS seats for independently authored checks. Never launch student code unsandboxed."""

import hashlib
import json
import os
import re
import resource
import signal
import subprocess
import sys
import tempfile
from pathlib import Path

H = Path(__file__).resolve().parent
BASE = H.parents[1] / "XinBench/portable"
V = H.parents[1] / "dram-bench/vault/v20"
IV = V / "isolated-tools/iverilog-v13"
VL = V / "isolated-tools/verilator-v5.038/share/verilator"
PY = H.parents[1] / "dram-bench/.venv"
SLANG = V / "oss-cad-suite/libexec/slang"


def need(q, n):
    if not q:
        raise RuntimeError(n)


def sha(b):
    return hashlib.sha256(b).hexdigest()


def get():
    l = (BASE / "lock.json").read_bytes()
    need(
        sha(l) == "1d790929490bb4e00708fe601e7366be90283b5826a578a626aceb5f7a4608e4",
        "lock mismatch",
    )
    lock = json.loads(l)
    ds = {}
    for k, v in lock["records"].items():
        if v["kind"] != "commercial":
            continue
        name = "dataset/" + k + ".jsonl"
        blob = (BASE / name).read_bytes()
        need(sha(blob) == lock["files"][name], name)
        row = json.loads(blob)
        answer = json.loads(
            (BASE.parent / "results/00-commercial" / k / "receipt.json").read_bytes()
        )["answer"]
        need(sha(answer.encode()) == v["answer_sha256"], k)
        h = row["harness"].get("files", row["harness"])
        files = (
            json.loads(answer)
            if "patch" in row
            else {next(iter(row["output"]["context"])): answer}
        )
        for source in files.values():
            need(
                len(source) < 65536
                and not re.search(
                    r"\b(?:import|export|bind|DPI|PLI|VPI|protect|extern|system)\b",
                    source,
                ),
                "unexpected foreign feature",
            )
            need(
                set(re.findall(r"\$\w+", source))
                <= {
                    "$clog2",
                    "$fatal",
                    "$display",
                    "$finish",
                    "$time",
                    "$urandom",
                    "$urandom_range",
                    "$random",
                    "$error",
                    "$dumpfile",
                    "$dumpvars",
                    "$past",
                    "$stable",
                },
                "syscall",
            )
            need(
                all(
                    chr(96) not in line
                    or line.strip()
                    in {
                        "`timescale 1ns/1ps",
                        "`default_nettype none",
                        "`default_nettype wire",
                        "`ifndef SYNTHESIS",
                        "`endif",
                    }
                    for line in source.splitlines()
                ),
                "preproc",
            )
            need(
                not re.search(r'\$dumpfile(?!\("cvdp_sram_fd_tb_1.vcd"\))', source),
                "VCD",
            )
        ds[k[-4:]] = (k, row, h, files, v)
    need(len(ds) == 5, "commercial records")
    return ds


def limits():
    for code, n in [
        (resource.RLIMIT_CORE, 0),
        (resource.RLIMIT_CPU, 300),
        (resource.RLIMIT_FSIZE, 150 * 1024**2),
    ]:
        cap = resource.getrlimit(code)[1]
        if cap != resource.RLIM_INFINITY:
            n = min(n, cap)
        resource.setrlimit(code, (n, n))


def run(w, a, t=60, ext=None):
    need(
        sys.platform == "darwin" and w.parent == H and w.name.startswith("work-"),
        "sandbox dir",
    )
    paths = [
        w,
        IV,
        VL,
        V / "isolated-tools/extlibs",
        V / "isolated-tools/local-cxx",
        PY,
        SLANG,
        "/System",
        "/usr",
        "/bin",
        "/sbin",
        "/opt/homebrew",
        "/Library/Developer",
        "/private/var/db/dyld",
        "/private/var/db/timezone",
        "/private/etc",
        "/dev",
        "/Applications/Xcode.app",
    ]
    policy = (
        '(version 1)(allow default)(deny network* file-write*)(deny file-read* (subpath "/Users")(subpath "/Volumes")(subpath "/private/tmp")(subpath "/private/var/folders")(subpath "/private/var/root")(subpath "/private/var/run")(subpath "/private/var/log"))(allow file-read-data(literal "/private/tmp"))(allow file-read-metadata)(allow file-read* '
        + "".join("(subpath " + json.dumps(str(Path(x).resolve())) + ")" for x in paths)
        + ")(allow file-write* (subpath "
        + json.dumps(str(w))
        + ')(literal "/dev/null"))(deny network*)'
    )
    env = {
        "PATH": ":".join(
            str(x)
            for x in [
                IV / "bin",
                VL / "bin",
                PY / "bin",
                "/usr/bin",
                "/bin",
                "/usr/sbin",
                "/sbin",
            ]
        ),
        "HOME": str(w),
        "TMPDIR": str(w),
        "LANG": "en_US.UTF-8",
        "LC_ALL": "C",
        "XDG_CACHE_HOME": str(w),
        "PYTHONDONTWRITEBYTECODE": "1",
        "PYTHONNOUSERSITE": "1",
        "PYTEST_DISABLE_PLUGIN_AUTOLOAD": "1",
        "PIP_NO_INDEX": "1",
        "VERILATOR_ROOT": str(VL),
        "CCACHE_DISABLE": "1",
        "PYTHONPYCACHEPREFIX": str(w / "cache"),
        "CLANG_MODULE_CACHE_PATH": str(w / "cache"),
        "VERILATOR_CACHE": "",
        "MAKEFLAGS": "-j2",
    }
    env.update(ext or {})
    with tempfile.TemporaryFile(dir=w) as f:
        p = subprocess.Popen(
            ["/usr/bin/sandbox-exec", "-p", policy, *map(str, a)],
            cwd=w,
            env=env,
            stdin=subprocess.DEVNULL,
            stdout=f,
            stderr=subprocess.STDOUT,
            start_new_session=True,
            preexec_fn=limits,  # noqa: PLW1509 - no threads, enforce kernel limits before exec
        )
        try:
            p.wait(timeout=t)
        except subprocess.TimeoutExpired:
            os.killpg(p.pid, signal.SIGKILL)
            p.wait()
            raise RuntimeError("TIMEOUT " + str(a[:3]))
        f.seek(max(0, f.tell() - 256 * 1024))
        txt = (
            f.read()
            .decode(errors="replace")
            .replace(str(w), "$WORK")
            .replace(str(H.parents[1]), "$ROOT")
        )
        need("sandbox_apply:" not in txt, "nested sandbox unavailable - no execution")
        return p.returncode, txt


def tmp():
    return tempfile.TemporaryDirectory(dir=H, prefix="work-")


def probe():
    with tmp() as x:
        w = Path(x)
        rc, msg = run(w, ["/bin/cat", H / "lab.py"])
        need(
            rc != 0
            and any(a in msg.lower() for a in ["not permitted", "permission denied"])
            and "lab.py:" in msg,
            "denial failed " + str((rc, msg[:200])),
        )
        rc, msg = run(w, ["/bin/echo", "sandbox-ok"])
        need(rc == 0 and msg.strip() == "sandbox-ok", "isolation failure")
        rc, msg = run(w, [IV / "bin/iverilog", "-V"])
        need(rc == 0 and "Icarus Verilog version" in msg, msg[:450])
        print("isolation ok", msg.splitlines()[0], flush=True)


def iv(sources, tops, defs=(), t=55):
    with tmp() as x:
        w = Path(x)
        for n, src in enumerate(sources):
            (w / f"u{n}.sv").write_text(src)
        args = [
            IV / "bin/iverilog",
            "-g2012",
            "-o",
            "out",
            *["-D" + d for d in defs],
            *(p for top in tops for p in ["-s", top]),
            *[f"u{n}.sv" for n in range(len(sources))],
        ]
        rc, msg = run(w, args, t=18)
        if rc:
            return "compile", rc, msg
        rc, sim = run(w, [IV / "bin/vvp", "-n", "out"], t=t)
        return "run", rc, sim


if __name__ == "__main__":
    ds = get()
    probe()
    print(iv(['module a;initial begin $display("ready");$finish;end endmodule'], ["a"]))
