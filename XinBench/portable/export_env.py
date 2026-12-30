"""Materialize original tests and quarantined UTF-8 submissions. Do not launch any simulation."""

import argparse
import contextlib
import json
import platform
import sys
from pathlib import Path

H = Path(__file__).resolve().parent
sys.path.insert(0, str(H))
from bundles import check, records, relative, sha
from replay import ANCHOR, unpack


def save(root, name, data):
    p = root / relative(name)
    p.parent.mkdir(exist_ok=True, parents=True)
    with p.open("xb") as f:
        f.write(data.encode())
    check(p.read_bytes() == data.encode(), name + " output mismatch")


def export(output):
    check(sys.flags.isolated and sys.flags.no_site, "use -I -B -S")
    check(
        sys.version_info[:2] == (3, 12)
        and platform.system() == "Darwin"
        and platform.machine() == "arm64",
        "requires arm64 macOS CPython 3.12",
    )
    tasks = records()
    output.mkdir(mode=0o700, exist_ok=False)
    unpack(H / "vendor", output)
    sys.path[:0] = [str(output / "nv"), str(output / "deps")]
    with contextlib.chdir(output):
        from src.adapters.harbor import cvdp

        index = []
        for k, (row, files, expected, kind) in tasks.items():
            # This tree is never on a verifier path. Keep model text inert.
            for name, src in files.items():
                save(output / "quarantine" / k, name + ".txt", src)
            if kind == "code":
                base = cvdp.convert_task(row, output / "harbor", "no_commercial")
                check(
                    (base / "tests" / cvdp.PLAN_NAME).is_file()
                    and (base / "tests/verifier.py").is_file(),
                    "missing verifier",
                )
                check(
                    (base / "environment/workspace/code").is_dir(), "missing workspace"
                )
            else:
                base = output / "commercial" / k
                harness = row["harness"].get("files", row["harness"])
                context = row["context"] if "patch" in row else row["input"]["context"]
                check(
                    {"src/.env", "docker-compose.yml"} <= set(harness),
                    "missing harness",
                )
                for name, text in {**context, **harness}.items():
                    save(base, name, text)
                check(not set(harness) & set(context), "overlap")
                for sub in ["rtl", "verif", "rundir", "docs", "src"]:
                    (base / sub).mkdir(exist_ok=True)
            inventory = {
                p.relative_to(base).as_posix(): sha(p.read_bytes())
                for p in sorted(base.rglob("*"))
                if p.is_file()
            }
            check(
                not any(p.is_symlink() for p in base.rglob("*")), "unexpected symlink"
            )
            index.append(
                {
                    "id": k,
                    "kind": kind,
                    "root": base.relative_to(output).as_posix(),
                    "expected_paths": expected,
                    "submitted_paths": sorted(files),
                    "exact_paths": sorted(files) == expected,
                    "tests_and_context": inventory,
                    "candidate_sha256": {n: sha(s.encode()) for n, s in files.items()},
                }
            )
        save(
            output,
            "index.json",
            json.dumps({"lock": ANCHOR, "executed": False, "rows": index}, indent=2)
            + "\n",
        )
    return index


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("output", type=Path, help="New directory, must not exist")
    a = ap.parse_args()
    print(
        "Exported",
        len(export(a.output.resolve())),
        "environments. No answer was installed or executed.",
    )
