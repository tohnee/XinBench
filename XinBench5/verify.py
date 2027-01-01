"""Independent offline audit of an extracted results bundle. Standard library only."""

import csv, json, sys, hashlib, re
from collections import Counter
from pathlib import Path


def ensure(test, label):
    if not test:
        raise ValueError(label)


def sha(b):
    return hashlib.sha256(b).hexdigest()


def canonical(x):
    return json.dumps(
        x, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False
    ).encode()


def f(x):
    return None if x == "" else float(x)


def dig(x):
    return re.fullmatch("[a-f0-9]{64}", x or "") is not None


def verify(p, checksums=True):
    def j(name):
        return json.loads((p / name).read_bytes())

    def csvfile(name):
        with (p / (name + ".csv")).open(encoding="utf-8-sig", newline="") as fd:
            return list(csv.DictReader(fd))

    def equal(tab, rows):
        from_csv = csvfile(tab)
        ensure(
            from_csv
            == [{k: "" if v is None else str(v) for k, v in r.items()} for r in rows],
            tab + " disagrees",
        )

    if checksums:
        lines = (p / "SHA256SUMS").read_text().splitlines()
        expected = {q[66:]: q[:64] for q in lines}
        files = {
            q.relative_to(p).as_posix()
            for q in p.rglob("*")
            if q.is_file() and q != p / "SHA256SUMS"
        }
        ensure(
            len(expected) == len(lines) and set(expected) == files, "bundle file list"
        )
        for n, h in expected.items():
            ensure(
                not (p / n).is_symlink() and sha((p / n).read_bytes()) == h,
                "file digest " + n,
            )
    s = j("summary.json")
    ensure(s["target"] == s["roster"] == 100, "size")
    roster = csvfile("roster")
    ids = {r["id"]: r for r in roster}
    ensure(
        len(roster) == len(ids) == len(set(t["prompt"] for t in roster)) == 100,
        "duplicate prompt",
    )
    suites = {
        "anchor": 25,
        "legacy": 16,
        "original": 12,
        "manufacturing": 6,
        "engineering": 5,
        "circuits": 10,
        "silicon": 26,
    }
    ensure(Counter(t["suite"] for t in roster) == suites, "question counts")
    if (p / "exam_manifest.json").is_file():
        exam = j("exam_manifest.json")
        ensure(
            exam["count"] == 100
            and exam["exam_sha256"]
            == "0b9dd432cdebee1fcb65f6915bbcf8a59dc7fb41072451d13713cbc28535b9f5",
            "exam identity",
        )
        for group, n in suites.items():
            fr = j("freeze/" + group + ".json")
            contract = fr["contract"]
            ensure(
                sha(canonical(contract)) == fr["sha256"] == exam["snapshots"][group],
                group + " lock",
            )
            ensure(
                len(contract["inputs"]) == n and contract["group"] == group,
                group + " size",
            )
            for item in contract["inputs"]:
                t = ids[item["id"]]
                ensure(
                    t["suite"] == group
                    and t["freeze"] == fr["sha256"]
                    and all(t[k] == v for k, v in item.items()),
                    "label mismatch",
                )
        controls = j("verifier_checks.json")
        ensure(
            len(controls["items"]) == 47
            and all(exam["snapshots"][k] == v for k, v in controls["freezes"].items()),
            "controls",
        )
    original = csvfile("originals")
    ensure(
        len(original) == len({t["position"] for t in original}) == 19
        and len({t["harness"] for t in original}) == 17
        and {t["id"] for t in original}
        == {k for k, t in ids.items() if t["suite"] == "original"},
        "12 originals",
    )
    names = {"astra": "GPT-6.3 Astra Max", "glm54": "GLM-5.4 Max"}
    arms = [(m, v) for m in names for v in ("closed", "agent")]
    ledger = csvfile("ledger")
    table = {}
    for t in ledger:
        a = (t["model"], t["mode"])
        k = (t["id"], *a)
        ensure(a in arms and k not in table and t["effort"] == "max", "arm")
        ensure(
            all(
                t[x] == ids[t["id"]][x]
                for x in ("title", "lane", "group", "suite", "prompt")
            ),
            "ledger mismatch",
        )
        val = f(t["score"])
        sco = val is not None
        ensure(
            val in (None, 0, 0.5, 1) and (val != 0.5 or t["id"].startswith("OR-")),
            "score",
        )
        if sco:
            ensure(all(dig(t[q]) for q in ("request", "receipt", "grade")), "proof")
        if t["status"] in ("over_budget", "excess_calls", "invalid_output"):
            ensure(val == 0, "budget")
        if t["status"] not in (
            "reused",
            "complete",
            "over_budget",
            "excess_calls",
            "invalid_output",
        ):
            ensure(not sco, "ungraded outcome")
        if t["status"] == "complete" and t["source"] == "v5":
            ensure(
                int(t["tokens"]) <= 196608
                and int(t["probes"]) <= (0 if a[1] == "closed" else 6),
                "cap",
            )
        source = {"anchor": "v4.0.1"}.get(t["suite"], "v5")
        if t["suite"] == "legacy" and a[0] == "astra":
            source = "v3.0"
        if t["suite"] == "original" and a[1] == "closed" and t["source"] == "Chip-Max":
            source = "Chip-Max"
        ensure(source == t["source"], "wrong reuse")
        table[k] = t
    ensure(
        len(table) == 400
        and Counter(t["source"] for t in ledger)
        == {"v4.0.1": 100, "Chip-Max": 20, "v3.0": 32, "v5": 248},
        "ledger size or provenance",
    )
    ensure(
        table["OR-42548040490b", "astra", "closed"]["score"] == ""
        and f(table["OR-42548040490b", "astra", "closed"]["supplement"]) == 0,
        "historical hold",
    )
    for k in ("request", "receipt"):
        refs = [t[k] for t in ledger if t[k]]
        ensure(
            len(refs) == len(set(refs)) and all(dig(r) for r in refs), "duplicate " + k
        )
    for k in {u["id"] for u in original}:
        cells = [t for t in original if t["id"] == k]
        for m, v in arms:
            r = table[k, m, v]
            col = m + "_" + v
            ensure(
                all(t[col + "_status"] == r["status"] for t in cells), "original status"
            )
            if r["status"] in ("complete", "reused"):
                ensure(
                    all(t[col] in ("0", "1") and dig(t[col + "_grade"]) for t in cells),
                    "original positions",
                )
                ensure(
                    sum(int(t[col]) for t in cells) / len(cells) == f(r["score"]),
                    "original aggregate",
                )
            else:
                ensure(
                    all(not t[col] and not t[col + "_grade"] for t in cells),
                    "unearned position",
                )
    rc = j("receipts.json")
    ensure(
        len(rc)
        == len(set(c["receipt"] for c in rc))
        == sum(1 for t in ledger if t["source"] == "v5" and t["receipt"]),
        "receipts",
    )
    turns = []
    for c in rc:
        t = table[c["id"], c["model"], c["mode"]]
        ensure(
            t["source"] == "v5"
            and t["status"] == c["status"]
            and t["receipt"] == c["receipt"],
            "receipt mismatch",
        )
        if c["turn"]:
            turns.append(c["turn"])
        turns.extend(call["request"] for call in c["calls"] if call.get("request"))
        if t["status"] == "complete":
            ensure(
                dig(c["answer"])
                and int(t["tokens"]) == c["usage"]["totalTokens"]
                and c["usage"]["outputTokens"] <= 65536,
                "answer/usage",
            )
            if t["model"] == "glm54":
                ensure(
                    c["calls"]
                    and all(
                        z["model"].lower() == "glm-5.4"
                        and z["http"] == 200
                        and z["effort_echo"] in (None, "max")
                        for z in c["calls"]
                    ),
                    "glm id",
                )
            else:
                ensure(dig(c["turn"]), "astra turn")
    ensure(
        len(set(turns)) == len(turns) and all(dig(z) for z in turns), "turn collision"
    )

    def totals(items, r):
        active = sum(t["status"] in ("in_progress", "grading") for t in items)
        waiting = sum(t["status"] == "not_sent" for t in items)
        scored = [t for t in items if t["score"] != ""]
        new = sum(t["source"] == "v5" for t in scored)
        fields = dict(
            n=len(items),
            active=active,
            waiting=waiting,
            decided=len(scored),
            new=new,
            reused=len(scored) - new,
            points=sum(f(t["score"]) for t in scored) if scored else None,
            held=len(items) - len(scored) - waiting - active,
        )
        ensure(all(r[k] == v for k, v in fields.items()), "incorrect aggregate")

    totals(ledger, s["summary"])
    for m, v in arms:
        arm = [t for t in ledger if (t["model"], t["mode"]) == (m, v)]
        for g in [None, *s["labels"]]:
            (row,) = [
                r
                for r in s["models" if g == None else "tracks"]
                if r["model"] == names[m] and r["mode"] == v and r.get("group") == g
            ]
            totals([t for t in arm if g == None or t["group"] == g], row)
    for tab, key in [
        ("by-group", "tracks"),
        ("leaderboard", "models"),
        ("common", "paired"),
        ("paired", "results"),
        ("diagnostics", "diagnostics"),
    ]:
        equal(tab, s[key])
    ensure([q["id"] for q in s["results"]] == list(ids), "paired IDs")
    for r in s["results"]:
        for m, v in arms:
            t = table[r["id"], m, v]
            a = m + "_" + v
            ensure(
                r[a] == f(t["score"]) and r[a + "_status"] == t["status"],
                "paired results",
            )
    for pair in s["paired"]:
        l, r = pair["left"], pair["right"]
        a = [(q[l], q[r]) for q in s["results"] if q[l] != None and q[r] != None]
        ensure(
            (
                len(a),
                sum(x for x, y in a),
                sum(y for x, y in a),
                sum(x > y for x, y in a),
                sum(x == y for x, y in a),
                sum(x < y for x, y in a),
            )
            == tuple(
                pair[k]
                for k in (
                    "n",
                    "left_points",
                    "right_points",
                    "left_higher",
                    "same",
                    "right_higher",
                )
            ),
            "paired stats",
        )
    payload = (
        (p / "index.html").read_text().split("const D=", 1)[1].split(",g=n=>", 1)[0]
    )
    ensure(json.loads(payload) == s, "dashboard")
    return s["summary"]


if __name__ == "__main__":
    p = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parent
    print("Verified 100 prompts / 400 model-mode cells", verify(p))
