"""Publication-time cross-check of pre-existing data locks. No network and no reference text exported."""

from protocol import ROOT, HERE, OUT, PRIV, read, put, pack, sha, now, available, SUITES
from report import need


def audit():
    db = ROOT / "dram-bench"
    locks = {}

    def add(base, digests, group):
        matched = 0
        for k, h in digests.items():
            path = base / k
            need(sha(path.read_bytes()) == h, "checksum mismatch " + k)
            matched += 1
        locks[group] = matched

    add(
        db / "tools",
        read(HERE / "original/manifest.json")["code"],
        "original_grader_files",
    )
    ph = HERE / "extensions/physical_data"
    add(db / "vault", read(ph / "physical.json")["sha256"], "physical_inputs")
    ctrl = HERE / "extensions/control_data"
    proof = read(ctrl / "evidence.json")
    add(db, proof["sha256"], "controller_inputs")
    add(PRIV / "control", {"seed": proof["commit_seed"]}, "private_seed")
    timing = read(PRIV / "control/timing.json")
    import json

    for i, set_ in timing.items():
        need(
            sha(json.dumps(set_, sort_keys=True, separators=(",", ":")))
            == proof["results"][i]["hidden_commit"]
        )
    locks["private_controller_profiles"] = len(timing)
    emp = HERE / "extensions/empirical_data"
    add(emp, read(emp / "public_pins.json"), "empirical_code_and_manifest")
    add(PRIV / "empirical", read(emp / "manifest.json")["partitions"], "partitions")
    cards = read(emp / "cards.json")
    for card in cards.values():
        need(
            sha((PRIV / "empirical/limits.json").read_bytes())
            == card["limit_file_sha256"]
        )
    locks["empirical_card_commitments"] = len(cards)
    exam = read(HERE / "exam_manifest.json")
    add(
        PRIV / "exam",
        {p + ".jsonl": a["sha256"] for p, a in exam["sets"].items()},
        "private_exam_files",
    )
    for s in SUITES:
        available(s)
    refs = read(HERE / "original/offline-replay.json")["results"]
    need(len(refs) == 11 and all(r["matched"] for r in refs))
    hs = [
        str(p.relative_to(HERE))
        for p in [
            HERE / "original/worker.py",
            HERE / "original/selection.py",
            HERE / "extensions/control_data/rtl.py",
            HERE / "extensions/stress_data/audit.json",
            HERE / "protocol.py",
            HERE / "native.py",
            HERE / "run.py",
            HERE / "kimi_adapter.py",
            HERE / "report.py",
        ]
    ]
    proof = dict(
        time=now(),
        source="post-run integrity checks; not a pre-registration of every helper",
        verified=locks,
        current_helpers={k: sha((HERE / k).read_bytes()) for k in hs},
    )
    put(OUT / "dependencies.json", proof)
    print(locks)


if __name__ == "__main__":
    audit()
