"""Parse single submitted SV buffers only. No elaboration, no simulator, no includes."""

import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path

H = Path(__file__).resolve().parent
sys.path.insert(0, str(H))
from bundles import check, records, sha

BINARY_SHA = "6f4c10809f4540e6320a951fef742c6380df98edefb161b1618130e8e5182876"
FLAGS = [
    "--parse-only",
    "--disable-local-includes",
    "--max-include-depth",
    "0",
    "--Minclude",
    "includes",
]
DIRECTIVES = {
    "`timescale 1ns/1ps",
    "`default_nettype none",
    "`default_nettype wire",
    "`ifndef SYNTHESIS",
    "`endif",
}


def allow(text):
    # Exact whitelist, not an attempt to understand preprocessor escapes.
    check(
        0 < len(text.encode()) <= 65536 and "\0" not in text and "\r" not in text,
        "invalid input",
    )
    check(
        all("`" not in line or line.strip() in DIRECTIVES for line in text.split("\n")),
        "directive denied",
    )


def parse(exe, text):
    allow(text)
    with tempfile.TemporaryDirectory(dir=H) as root:
        d = Path(root)
        (d / "unit.sv").write_bytes(text.encode())
        p = subprocess.run(
            [str(exe), *FLAGS, "unit.sv"],
            cwd=d,
            capture_output=True,
            check=False,
            stdin=subprocess.DEVNULL,
            timeout=15,
            env={"LC_ALL": "C"},
        )
        check((d / "includes").read_bytes() == b"", "include detected")
        check(p.returncode in (0, 1) and not p.stdout, "tool failure")
        msgs = [
            line
            for line in p.stderr.decode().splitlines()
            if re.match(r"^unit\.sv:\d+:\d+: (error|warning|note):", line)
        ]
        check(
            (p.returncode == 1) == any(": error:" in line for line in msgs),
            "unexpected diagnostics",
        )
        return {
            "sha256": sha(text.encode()),
            "returncode": p.returncode,
            "diagnostics": msgs,
            "include_count": 0,
        }


def main():
    check(
        len(sys.argv) == 2,
        "usage: python3 -IBS diagnose.py /path/to/pinned/libexec/slang",
    )
    exe = Path(sys.argv[1]).resolve()
    check(sha(exe.read_bytes()) == BINARY_SHA, "slang checksum mismatch")
    version = (
        subprocess.check_output(
            [str(exe), "--version"], timeout=10, env={"LC_ALL": "C"}
        )
        .decode()
        .strip()
    )
    check(
        parse(exe, "module a; endmodule")["returncode"] == 0
        and parse(exe, "module ; endmodule")["returncode"] == 1,
        "slang self-test",
    )
    for denied in [
        '`include "a.sv"',
        "`define COMMAND include",
        ' `timescale 1ns/1ps `include "a.sv"',
        "`abc",
        "`ifndef EXT",
    ]:
        try:
            allow(denied)
        except ValueError:
            continue
        raise ValueError("directive accepted")
    result = []
    for k, (row, files, expected, kind) in records().items():
        if kind != "commercial":
            continue
        c = {n: parse(exe, text) for n, text in files.items()}
        result.append(
            {
                "id": k,
                "expected_paths": expected,
                "exact_paths": sorted(files) == expected,
                "units": c,
                "all_parsed": all(v["returncode"] == 0 for v in c.values()),
            }
        )
    check(len(result) == 5, "five tasks required")
    print(
        json.dumps(
            {
                "mode": "standalone_parse_only_not_scored",
                "slang": version,
                "sha256": BINARY_SHA,
                "flags": FLAGS,
                "rows": result,
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
