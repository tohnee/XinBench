"""Offline integrity checks. Run with Python 3.12 and no service credentials."""

import csv, hashlib, json, subprocess, sys, re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
X = ROOT / "XinBench5"
E = ROOT / "output/XinBench-5.0"


def check(c, msg):
    if not c:
        raise ValueError(msg)


def table(n):
    with (E / (n + ".csv")).open(encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def main():
    pins = {}
    for line in (ROOT / "publication/XinBench-5.0.sha256").read_text().splitlines():
        h, n = line.split("  ", 1)
        f = ROOT / n
        check(
            n not in pins and not f.is_symlink() and f.resolve().is_relative_to(ROOT),
            "manifest path",
        )
        check(hashlib.sha256(f.read_bytes()).hexdigest() == h, n)
        pins[n] = h
    print("Verified", len(pins), "public file hashes.", flush=True)
    for py, args in [
        (E / "verify.py", []),
        (E / "verify_extended.py", []),
        (X / "public.py", ["--verify"]),
    ]:
        subprocess.run([sys.executable, "-BS", str(py), *args], check=True, cwd=ROOT)
    roster = table("roster")
    cat = table("catalog")
    check(
        len(cat) == len(roster) == 100
        and all(
            all(x[k] == v for k, v in t.items()) and int(x["no"]) == i
            for i, (x, t) in enumerate(zip(cat, roster), 1)
        ),
        "catalog drift",
    )
    check(
        (E / "catalog.csv").read_bytes()
        == (X / "public_exam/catalog.csv").read_bytes(),
        "reader catalog",
    )
    for f in sorted((X / "freeze").glob("*.json")):
        check(f.read_bytes() == (E / "freeze" / f.name).read_bytes(), "freeze drift")
    for file in ("exam_manifest.json", "adapter_audit.json", "verify.py"):
        check((X / file).read_bytes() == (E / file).read_bytes(), file)
    scores = {(x["model"], x["mode"], x["id"]): x for x in table("ledger")}
    for key, model in [("Astra63-Max", "astra"), ("GLM54-Max", "glm54")]:
        rows = table(key)
        check([x["id"] for x in rows] == [t["id"] for t in roster], "model rows")
        for r in rows:
            for mode in ["closed", "agent"]:
                t = scores[model, mode, r["id"]]
                check(
                    r["model"] == model
                    and t["prompt"] == r["prompt_sha256"]
                    and r["effort"] == t["effort"],
                    "model ID",
                )
                for field in "score status source probes tokens request receipt grade supplement".split():
                    check(r[mode + "_" + field] == t[field], f"{model} {mode} {field}")
    html = (X / "public_exam/index.html").read_text()
    payload = json.loads(html.split("const cards=", 1)[1].split(";\nconst $=", 1)[0])
    raw = list(
        map(json.loads, (X / "public_exam/questions.jsonl").read_text().splitlines())
    )
    check(len(payload) == len(raw) == 58, "sample size")
    for a, b in zip(payload, raw):
        check(
            all(a[k] == v for k, v in b.items())
            and a["fingerprint"] == hashlib.sha256(b["prompt"].encode()).hexdigest(),
            "reader drift",
        )
    print("Two 100-row model reports and 58 reader entries match the frozen records.")


if __name__ == "__main__":
    main()
