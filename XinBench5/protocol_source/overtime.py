"""Unscored replay on complete over-budget V5 final messages only. No API requests."""

from core import (
    PRIV,
    RUN,
    OUT,
    check,
    now,
    judge,
    sha,
    read,
    digest,
    pack,
    put,
    validate,
)
import os, fcntl, csv, io


def run():
    os.umask(0o077)
    path = PRIV / "overtime"
    path.mkdir(exist_ok=True)
    with (path / "audit.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        rows = []
        for f in sorted(RUN.glob("*/*/*/receipt.json")):
            r = read(f)
            if r["status"] != "over_budget":
                continue
            official = f.parent / "grade.json"
            if not official.exists():
                continue
            check(
                read(official)["pass"] == 0 and read(official)["receipt"] == digest(f),
                "grade",
            )
            check(validate(r["suite"])["sha256"] == r["freeze"], "frozen contract")
            x = dict(
                id=r["id"],
                model=r["model"],
                mode=r["mode"],
                tokens=r["usage"]["totalTokens"],
                output=r["usage"]["outputTokens"],
                probes=len(r["probes"]),
                official=0,
                receipt=digest(f),
                diagnostic="no_retained_final",
                unscored_verdict=None,
            )
            if r.get("answer") and r.get("final_messages", 1) == 1:
                check(r["answer_sha256"] == sha(r["answer"]), "retained answer")
                memo = path / (digest(f) + ".json")
                if not memo.exists():
                    g = judge(r["suite"], r["id"], r["answer"])
                    if g["pass"] != None:
                        put(
                            memo,
                            dict(
                                at=now(),
                                score=float(g["pass"]),
                                receipt=digest(f),
                                grade=sha(pack(g)),
                            ),
                            True,
                        )
                if memo.exists():
                    z = read(memo)
                    check(
                        z["receipt"] == digest(f) and z["score"] in (0, 0.5, 1),
                        "record",
                    )
                    x.update(diagnostic="offline_only", unscored_verdict=z["score"])
                else:
                    x["diagnostic"] = "unresolved"
            print(
                x["id"], x["model"], x["diagnostic"], x["unscored_verdict"], flush=True
            )
            rows.append(x)
        if rows:
            out = io.StringIO()
            w = csv.DictWriter(out, fieldnames=list(rows[0]))
            w.writeheader()
            w.writerows(rows)
            temp = OUT / "overtime.tmp"
            temp.write_bytes(out.getvalue().encode("utf-8-sig"))
            temp.replace(OUT / "overtime.csv")


if __name__ == "__main__":
    run()
