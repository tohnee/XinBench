"""Consume only authenticated completed local receipts. No generation, no result writes."""

import datetime, tempfile, time, subprocess, json, sys, os, argparse
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from bridge import SIL, BASE, DB, sha, source, make


def check(k, folder):
    d = source.load(folder / "receipt.json")
    t = source.load(folder / "ticket.json")
    h = d.pop("receipt_sha256")
    source.need(
        h == source.seal(d) and d["id"] == k and t["id"] == k,
        "receipt digest or identifier",
    )
    source.need(d["ticket"] == source.seal(t), "ticket digest")
    source.need(t["prompt_sha256"] == make(k)["prompt_sha256"], "prompt drift")
    if d["status"] != "complete":
        return None
    source.need(sha(d["answer"]) == d["answer_sha256"], "answer mismatch")
    return d, h


def handle(k, p, d, h):
    with tempfile.TemporaryDirectory(dir="/private/tmp/xin-original") as folder:
        answer = Path(folder) / "answer.txt"
        answer.write_bytes(d["answer"].encode())
        r = subprocess.run(
            [
                str(DB / ".venv/bin/python"),
                "-B",
                str(BASE / "diagnose.py"),
                k,
                str(answer),
            ],
            capture_output=True,
            text=True,
            timeout=1450,
        )
        source.need(r.returncode == 0, "diagnostic process failed")
        report = json.loads(r.stdout.splitlines()[-1])
    source.need(
        report["id"] == k
        and report["passed"] is None
        and report["score"] is None
        and report.get("answer_sha256", d["answer_sha256"]) == d["answer_sha256"],
        "diagnostic mismatch",
    )
    report.update(answer_sha256=d["answer_sha256"], receipt_sha256=h)
    report.setdefault("diagnosis", report["status"])
    tmp = p.with_suffix(".tmp-" + str(os.getpid()))
    tmp.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n")
    tmp.replace(p)
    print(k, report["diagnosis"], report["seconds"], flush=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--until", type=datetime.datetime.fromisoformat, default=None)
    ap.add_argument("--only", nargs="+", choices=sorted(SIL))
    args = ap.parse_args()
    selected = set(args.only or SIL)
    results = BASE.parent / "results/00-sil"
    jobs = {}
    done = set()
    with ThreadPoolExecutor(max_workers=1) as pool:
        while True:
            for k in sorted(selected, key=lambda k: (len(k), k)):
                if k in jobs or k in done:
                    continue
                folder = results / k
                if not (folder / "receipt.json").exists():
                    continue
                pair = check(k, folder)
                if not pair:
                    print(k, "skipped incomplete", flush=True)
                    done.add(k)
                    continue
                d, h = pair
                p = BASE / "diagnostics" / f"{k}.json"
                if p.exists():
                    source.need(
                        source.load(p)["receipt_sha256"] == h,
                        "conflicting existing diagnostic",
                    )
                    done.add(k)
                    continue
                if not (BASE / "controls" / f"{k}.json").exists():
                    continue
                print("queued", k, flush=True)
                jobs[k] = pool.submit(handle, k, p, d, h)
            for k, f in jobs.items():
                if f.done():
                    f.result()
            if (
                len(done) + len(jobs) == len(selected)
                or args.until is None
                or datetime.datetime.now() >= args.until
            ):
                break
            time.sleep(10)
        for f in jobs.values():
            f.result()
        print("remaining", sorted(selected - done - jobs.keys()), flush=True)


if __name__ == "__main__":
    main()
