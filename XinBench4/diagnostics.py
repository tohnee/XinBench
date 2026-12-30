"""Local evaluator-only replay, never a new model submission. Outputs hashes and decisions only."""

from protocol import (
    HERE,
    OUT,
    PRIV,
    RUN,
    MODELS,
    read,
    sha,
    put,
    pack,
    judge,
    available,
    now,
)
from report import save_csv, need
from pathlib import Path
import argparse


def recompute():
    out = []
    for f in sorted(RUN.glob("*/*/*/receipt.json")):
        r = read(f)
        d = f.parent
        if r["status"] != "complete":
            continue
        t = r["id"]
        s = r["suite"]
        m = r["mode"]
        v = r["model"]
        need(
            sha(available(s)[t]["prompt"]) == r["prompt"]
            and r["answer_sha256"] == sha(r["answer"])
        )
        if not (d / "grade.json").exists():
            continue
        g = read(d / "grade.json")
        need(g["receipt"] == sha(f.read_bytes()))
        z = dict(
            model=v,
            id=t,
            suite=s,
            mode=m,
            probes=len(r["probes"]),
            first_public=None,
            first_terminal=None,
            final_public=None,
            final_terminal=g["pass"],
            new_requests=0,
        )
        for k in ("final", "first"):
            if k == "first" and not r["probes"]:
                continue
            text = r["probes"][0]["candidate"] if k == "first" else r["answer"]
            z[k + "_answer"] = sha(text) if type(text) == str else ""
            if s == "original":
                if k == "first":
                    z["first_public"] = r["probes"][0]["result"].get("pass")
                continue
            cache = PRIV / "diagnostics" / s / t / (z[k + "_answer"] + ".json")
            if not cache.exists():
                a = judge(s, t, text, True)
                b = judge(s, t, text)
                if None in (a["pass"], b["pass"]):
                    raise RuntimeError("offline diagnostics pending " + t)
                put(cache, dict(public=a["pass"], terminal=b["pass"]), True)
            q = read(cache)
            z[k + "_public"] = q["public"]
            if k == "final":
                need(g["pass"] == q["terminal"], "grade replay disagreement")
            else:
                need(
                    q["public"] == r["probes"][0]["result"]["pass"],
                    "public probe disagreement",
                )
                z["first_terminal"] = q["terminal"]
        z.setdefault("first_answer", "")
        out.append(z)
    if out:
        save_csv(OUT / "diagnostics.csv", out)
    return out


def pending():
    # Never call transports. Only adjudicate a final submission with no conclusive verdict.
    from run import record_grade

    for f in sorted(RUN.glob("*/*/*/receipt.json")):
        r = read(f)
        d = f.parent
        if r["status"] != "complete" or (d / "grade.json").exists():
            continue
        need(r["prompt"] == sha(available(r["suite"])[r["id"]]["prompt"]))
        need(
            read(d / "ticket.json")["freeze"]
            == r["freeze"]
            == read(HERE / "freeze" / (r["suite"] + ".json"))["sha256"]
        )
        record_grade(d, r)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument(
        "--pending", action="store_true", help="rejudge undecided local answers"
    )
    if ap.parse_args().pending:
        pending()
    arr = recompute()
    print(
        "offline retained",
        len(arr),
        "calibration and terminal replays",
        sum(x["final_public"] is not None for x in arr),
        "new model requests 0",
    )
