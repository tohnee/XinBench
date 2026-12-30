"""Re-check origin, prompt identity, control invariants and human leaderboard ordering."""

import argparse, json, csv, tarfile
from bridge import BASE, DB, V, INPUT, SIL, QA, TASKS, source, make, sha
from jwac_human import audit as check_leaderboard


def require(p, why):
    if not p:
        raise ValueError(why)


def source_anchor():
    l3 = source.load(DB / "data/v3/lock.json")
    cv = source.load(DB / "data/v5/cvdp-lock.json")
    cdata = next(
        s for s in cv["sources"] if s["dataset"] == "nvidia/cvdp-benchmark-dataset"
    )
    dr = source.load(source.dram.LOCK)
    require(
        source.cv.sha(DB / dr["archive"]["path"]) == dr["archive"]["sha256"],
        "DRAM archive mismatch",
    )
    source.verify_tree(DB / dr["archive"]["path"], V / "v20/dram")
    nv = source.cv.BASE / "benchmark.tar.gz"
    require(
        source.cv.sha(nv) == cv["artifacts"]["benchmark.tar.gz"][2],
        "NV evaluator mismatch",
    )
    source.verify_tree(nv, V / "v20/nv")
    ic_archive = V / "v3/ic.tgz"
    with tarfile.open(ic_archive) as z:
        require(
            z.pax_headers["comment"] == l3["git"]["ic"]["revision"],
            "ICLayout source mismatch",
        )
    from assets import normalized

    require(
        normalized(ic_archive) == l3["git"]["ic"]["tree"],
        "ICLayout archive tree mismatch",
    )
    upstream = dict(
        CVDP=dict(
            dataset=cdata["revision"], grader=cv["artifacts"]["benchmark.tar.gz"]
        ),
        DRAMBench=dr["archive"],
        SiliconBench=dict(
            revision=l3["git"]["si"]["revision"],
            local_archive_available=(V / "v3/si.tgz").is_file(),
        ),
        ICLayout=dict(
            data=l3["groups"]["icdata"]["revision"],
            evaluator=l3["git"]["ic"]["revision"],
            archive_tree=l3["git"]["ic"]["tree"],
        ),
    )
    source_files = [
        DB / f
        for f in [
            "tools/v20/native.py",
            "tools/v20/panel.py",
            "tools/v20/source.py",
            "tools/external_run/engine.py",
            "tools/external_run/physical.py",
            "tools/external_run/runtime_check.py",
            "tools/external_run/workspace.py",
            "tools/external_run/guard.py",
            "tools/external_run/dram.py",
            "data/v20/catalog.json",
            "data/v3/index.json",
            "data/v3/lock.json",
            "data/v5/cvdp-lock.json",
        ]
    ]
    index = {x["id"]: x for x in source.load(DB / "data/v3/index.json")["siliconbench"]}
    for k in sorted(SIL):
        p = source.SI / "tasks" / k
        require(
            source.cv.sha(p / "instruction.md") == index[k]["prompt_sha256"],
            k + " instruction changed",
        )
        for f in sorted(p.rglob("*")):
            require(not f.is_symlink(), "symlink in source")
            if f.is_file():
                source_files.append(f)
    return dict(
        source_list_sha256=source.cv.sha(INPUT),
        upstream=upstream,
        local_files={str(f.relative_to(DB)): source.cv.sha(f) for f in source_files},
    )


def check_runtime(lock, data):
    """The only accepted changes are the two documented, reviewed adapter pairs."""
    path = BASE / "runtime-change.json"
    require(sha(path.read_bytes()) == "36cbe27cdd784e2cd05e6744272313a73827b491eb0cbe6846fa17f4dd3ee94e",
            "runtime change manifest drift")
    versions = source.load(path)["versions"]
    for version, files in versions.items():
        for name, digest in files.items():
            stem = (DB / name).stem
            raw = (BASE / "adapters" / f"{stem}-{version}.py.txt").read_bytes()
            require(sha(raw) == digest, "archived runtime mismatch")
    keys = versions["v1"].keys()
    require({k: lock["local_files"][k] for k in keys} == versions["v1"], "initial version mismatch")
    actual = {k: data["local_files"][k] for k in keys}
    known = [version for version, hashes in versions.items() if hashes == actual]
    require(len(known) == 1, "unknown or mixed runtime pair")
    expected = {**lock, "local_files": {**lock["local_files"], **versions[known[0]]}}
    require(data == expected, "source hash lock mismatch")
    return known[0]


def verify(update):
    data = source_anchor()
    path = BASE / "source-lock.json"
    if not path.exists() and update:
        path.write_text(json.dumps(data, sort_keys=True, indent=2) + "\n")
    runtime = check_runtime(source.load(path), data)
    rows = [json.loads(l) for l in (BASE / "dispatch.jsonl").read_text().splitlines()]
    require(
        [r["id"] for r in rows] == list(TASKS), "missing, reordered or duplicate tasks"
    )
    for r in rows:
        k = r["id"]
        orig = make(k)
        require(
            {a: r[a] for a in orig if a not in ("ready", "blocked")}
            == {a: v for a, v in orig.items() if a not in ("ready", "blocked")},
            k + " identifier or prompt hash mismatch",
        )
        require(r["ready"] == (not r["blocked"]), k + " reason mismatch")
        ctrl = BASE / "controls" / f"{k}.json"
        if not ctrl.exists():
            require(not r["ready"], k + " missing control")
            continue
        c = source.load(ctrl)
        require(
            c["id"] == k
            and c["prompt_sha256"] == r["prompt_sha256"]
            and c["ok"] == r["ready"]
            and c["blocker"] == r["blocked"],
            k + " control/dispatch mismatch",
        )
        if c["ok"]:
            checks = {v["mode"]: v for v in c["controls"]}
            if k in QA:
                require(
                    set(checks) == {"identity", "wrong", "empty"},
                    k + " missing QA control",
                )
                for mode, v in checks.items():
                    require(
                        v["dual_pass"]
                        == (mode == "identity")
                        == (v["value"] > 0.40 and v["rouge2"] > 0.40),
                        k + " incorrect lexical threshold",
                    )
            else:
                require(
                    set(checks)
                    == ({"starter", "oracle"} if k in SIL else {"empty", "wrong"}),
                    k + " missing control",
                )
                for mode, v in checks.items():
                    require(
                        v.get("status") == "verdict"
                        and v.get("passed") == (mode == "oracle"),
                        k + " incorrect control verdict",
                    )
    from coverage_table import make_row

    with (BASE / "coverage.csv").open(encoding="utf-8-sig", newline="") as f:
        require(list(csv.reader(f))[1:] == [make_row(row) for row in rows], "coverage table drift")
    d = source.load(BASE / "dram/comparison.json")
    require(
        "10 passed" in (BASE / "dram/current-pytest.log").read_text(), "pytest missing"
    )
    require(
        len(d["tasks"]) == 10
        and d["model_score"] is None
        and d["depth"] == 1
        and d["origin"] == data["upstream"]["DRAMBench"],
        "DRAM protocol drift",
    )
    for i, v in enumerate(d["tasks"]):
        require(
            v["index"] == i
            and v["reference_self_jaccard"] == v["reference_self_timing_recall"] == 1.0
            and v["official_model_score"] is None,
            "DRAM self check",
        )
    check_leaderboard(list(csv.DictReader((BASE / "jwac/human.csv").open())))
    print(
        json.dumps(
            dict(
                verified=len(rows),
                ready=[v["id"] for v in rows if v["ready"]],
                controls=len(list((BASE / "controls").glob("*.json"))),
                dram_identity=len(d["tasks"]),
                pinned_local_files=len(data["local_files"]),
                runtime_pair=runtime,
            )
        )
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--initial-lock", action="store_true", help="write a new lock only if absent"
    )
    verify(parser.parse_args().initial_lock)
