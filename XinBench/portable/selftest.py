"""End-to-end detached run, using only this directory. Model outputs are never executed."""

import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

H = Path(__file__).resolve().parent


def expect(ok, msg):
    if not ok:
        raise RuntimeError(msg)


def run(work, script, *args, fail=False):
    p = subprocess.run(
        [sys.executable, "-IBS", script, *args],
        cwd=work,
        capture_output=True,
        check=False,
        timeout=90,
    )
    expect((p.returncode != 0) == fail, f"{script}: {p.stderr[-500:]}")
    return p.stderr if fail else p.stdout


with tempfile.TemporaryDirectory(dir=H) as tmp:
    root = Path(tmp)
    for folder in ["vendor", "dataset", "qa"]:
        shutil.copytree(H / folder, root / folder)
    for name in [
        "lock.json",
        "replay.py",
        "export_env.py",
        "code_answers.json",
        "bundles.py",
    ]:
        shutil.copyfile(H / name, root / name)
    a = json.loads(run(root, "replay.py"))
    b = json.loads(run(root, "replay.py", "--lexical"))
    expect(
        a["rows"] == b["rows"]
        and all(
            not row["live_crosscheck"]
            and row["native_match"]
            and row["control_matches"] == 3
            for row in a["rows"]
        ),
        "detached replay",
    )
    run(root, "export_env.py", "export")
    index = json.loads((root / "export/index.json").read_bytes())
    rows = index["rows"]
    expect(
        len(rows) == 6
        and index["executed"] == False
        and sum(x["exact_paths"] for x in rows) == 5,
        "inventory",
    )
    expect(sum(x["kind"] == "code" for x in rows) == 1, "noncommercial")
    expect(
        len(list((root / "export/quarantine").rglob("*.sv.txt"))) == 7, "inert files"
    )
    for row in rows:
        path = root / "export" / row["root"]
        if row["kind"] == "commercial":
            expect(
                "xrun:" in (path / "docker-compose.yml").read_text(),
                "commercial service",
            )
        else:
            expect((path / "tests/.harbor_verifier_plan.json").is_file(), "harbor plan")
    expect(
        b"FileExistsError" in run(root, "export_env.py", "export", fail=True),
        "overwrite not blocked",
    )
    bad = next((root / "qa").glob("*.answer.txt"))
    bad.write_bytes(b"changed")
    expect(
        b"frozen input mismatch" in run(root, "replay.py", "--lexical", fail=True),
        "changed answer not detected",
    )
    print(
        "OK detached QA x2, controls x6, two replay modes, 6 environments, 7 quarantined source files, overwrite & tamper refused"
    )
