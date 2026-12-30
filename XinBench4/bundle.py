"""Create a local evaluator kit, exclude provider sessions, private exam files and raw datasets."""

from pathlib import Path
import tempfile, subprocess, sys, os, re, zipfile, json, hashlib
from protocol import HERE, ROOT, OUT, RUN, PRIV, put, sha, read, pack, now
from recount import verify


def seal():
    keys = []
    audit = []
    for f in sorted(RUN.glob("*/*/*/ticket.json")):
        q = read(f)
        d = f.parent
        rec = d / "receipt.json"
        if not rec.exists():
            raise RuntimeError("outstanding " + q["id"])
        r = read(rec)
        if r["status"] == "complete" and not (d / "grade.json").exists():
            raise RuntimeError("missing grade " + q["id"])
        if (
            r["prompt"] != d.name
            or r["model"] != d.parents[1].name
            or r["mode"] != d.parent.name
        ):
            raise RuntimeError("wrong path")
        if q["started"] < read(HERE / "freeze" / (q["suite"] + ".json"))["at"]:
            raise ValueError("premature attempt")
        key = [q["model"], q["mode"], q["prompt"]]
        if key in keys:
            raise ValueError("duplicate")
        keys.append(key)
        a = {
            k: r.get(k)
            for k in [
                "model",
                "id",
                "mode",
                "suite",
                "prompt",
                "effort",
                "started",
                "finished",
                "seconds",
                "status",
                "usage",
                "turn_sha256",
                "thread_sha256",
                "answer_sha256",
                "setup",
                "code",
                "reset",
                "reason",
                "transport",
            ]
        }
        a.update(
            ticket_sha256=sha(f.read_bytes()),
            receipt_sha256=sha(rec.read_bytes()),
            public_probes=len(r.get("probes", [])),
            calls=[
                {
                    k: c[k]
                    for k in (
                        "step",
                        "http",
                        "tokens",
                        "model",
                        "request",
                        "response",
                        "session",
                        "output",
                    )
                    if k in c
                }
                for c in r.get("calls", [])
            ],
        )
        audit.append(a)
    if len([k for k in keys if k[0] == "astra"]) != 43:
        raise RuntimeError("Astra attempts incomplete")
    f = HERE / "do_not_resend.json"
    if f.exists() and not all(k in keys for k in read(f)["attempts"]):
        raise RuntimeError("ticket history lost")
    put(f, dict(attempts=keys))
    put(OUT / "receipts.json", audit)


def main():
    seal()
    checks = verify()
    receipts = read(OUT / "receipts.json")
    evidence = read(OUT / "evidence.json")
    assert {(x["ticket_sha256"], x["receipt_sha256"]) for x in receipts} == {
        (r["request"], r["receipt"]) for r in evidence if r["source"] == "xin4"
    }
    put(OUT / "recount.json", checks)
    dest = OUT.parent / "XinBench-4.0-Evaluator.zip"
    files = {}
    for base in (HERE, OUT):
        for f in sorted(base.rglob("*")):
            if not f.is_file() or any(
                x.startswith(".") or x == "__pycache__"
                for x in f.relative_to(base).parts
            ):
                continue
            if f.is_symlink() or f.stat().st_size > 5000000:
                raise ValueError(f.name)
            key = str(f.relative_to(ROOT))
            if f.suffix.lower() not in {
                ".py",
                ".md",
                ".txt",
                ".json",
                ".html",
                ".csv",
                ".in",
            } and not f.name.startswith("LICENSE-"):
                raise ValueError(key)
            blob = f.read_bytes()
            if re.search(
                rb"(/[U]sers/[^/\s]{2,32}/|/private/va[r]/|Bearer [A-Za-z0-9_.-]{24}|sk-[a-zA-Z0-9_-]{24,}|-----BEGIN [A-Z ]*PRIVATE KEY-----|AKIA[A-Z0-9]{16})",
                blob,
            ):
                raise ValueError("private data " + key)
            files[key] = blob
    files["SHA256SUMS"] = "".join(
        f"{sha(b)}  {k}\n" for k, b in sorted(files.items())
    ).encode()
    with tempfile.TemporaryDirectory() as folder:
        temp = Path(folder) / dest.name
        with zipfile.ZipFile(
            temp, "x", compression=zipfile.ZIP_DEFLATED, compresslevel=9
        ) as z:
            for k, b in files.items():
                zi = zipfile.ZipInfo(k, (2026, 12, 31, 0, 0, 0))
                zi.compress_type = zipfile.ZIP_DEFLATED
                zi.external_attr = 0o100644 << 16
                z.writestr(zi, b)
        with zipfile.ZipFile(temp) as z:
            assert z.testzip() is None and len(z.namelist()) == len(files)
            z.extractall(folder)
        for name, b in files.items():
            if (Path(folder) / name).read_bytes() != b:
                raise ValueError(name)
        rec = subprocess.check_output(
            [sys.executable, "-B", "XinBench4/recount.py"],
            cwd=folder,
            text=True,
            timeout=45,
        )
        if json.loads(rec) != checks:
            raise ValueError("standalone recount")
        if dest.exists() and sha(dest.read_bytes()) != sha(temp.read_bytes()):
            raise ValueError("different release already exists")
        if not dest.exists():
            with dest.open("xb") as f:
                f.write(temp.read_bytes())
    checksum = sha(dest.read_bytes())
    dest.with_suffix(".zip.sha256").write_text(f"{checksum}  {dest.name}\n")
    print("OK", len(files), dest.name, dest.stat().st_size, checksum)


if __name__ == "__main__":
    main()
