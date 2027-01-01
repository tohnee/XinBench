"""Evaluator-only analysis of first delivered answers on additional test conditions.
No requests, no effect on benchmark scores. Full replay material stays local.
"""

import fcntl, os, sys, importlib
from core import (
    HERE,
    RUN,
    PRIV,
    OUT,
    read,
    put,
    now,
    sha,
    digest,
    pack,
    check,
    validate,
)
from report import emit_file, emit_csv, NAMES, MODE


def run():
    os.umask(0o077)
    cache = PRIV / "robustness"
    cache.mkdir(exist_ok=True, mode=0o700)
    rows = []
    groups = ["diagnostic_wafer", "diagnostic_pvt"]
    validators = {g: importlib.import_module(g) for g in groups}
    locks = {s: validate(s)["sha256"] for s in ("silicon", "circuits")}
    source_hashes = {}
    for name in groups:
        folder = HERE / name
        source_hashes[name] = sha(
            pack(
                {
                    p.name: digest(p)
                    for p in sorted(folder.iterdir())
                    if p.suffix in (".py", ".json")
                    and p.name
                    not in ("checks.json", "selftest.json", "validation.json")
                }
            )
        )
    with (cache / "exclusive").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        for f in sorted(RUN.glob("*/*/*/ticket.json")):
            ticket = read(f)
            i = ticket["id"]
            if i.startswith("WFR-"):
                g = groups[0]
            elif i.startswith("XB5-CKT-") and i != "XB5-CKT-10":
                g = groups[1]
            else:
                continue
            if not (f.parent / "grade.json").is_file():
                continue
            receipt = f.parent / "receipt.json"
            r = read(receipt)
            official = read(f.parent / "grade.json")
            check(
                locks[ticket["suite"]] == ticket["freeze"] == r["freeze"]
                and r["id"] == i
                and digest(receipt) == official["receipt"],
                "contract drift",
            )
            if r["status"] != "complete" or not r.get("answer"):
                continue
            check(sha(r["answer"]) == r["answer_sha256"], "answer drift")
            path = cache / (sha(source_hashes[g] + official["receipt"]) + ".json")
            if not path.exists():
                diag = validators[g].grade(i, r["answer"])
                check(
                    diag.get("id") == i and "pass" not in diag and "answer" not in diag,
                    "diag shape",
                )
                if diag["status"] in ("environment_error", "incomplete"):
                    raise RuntimeError("diagnostic unresolved " + i)
                put(
                    path,
                    dict(
                        at=now(),
                        receipt=official["receipt"],
                        code=source_hashes[g],
                        diagnostic=diag,
                    ),
                    True,
                )
            z = read(path)
            check(
                z["receipt"] == official["receipt"] and z["code"] == source_hashes[g],
                "memo",
            )
            rows.append(
                dict(
                    id=i,
                    model=r["model"],
                    mode=r["mode"],
                    official=float(official["pass"]),
                    **z,
                )
            )
        put(cache / "summary.json", dict(at=now(), items=rows, code=source_hashes))
        print("Cached", len(rows), "offline replays", flush=True)
        return rows


if __name__ == "__main__":
    run()
