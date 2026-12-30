"""Run offline checks and build a machine-readable receipt without storing any solutions."""

import sys, subprocess, os, json, re, platform, importlib.metadata
from protocol import HERE, ROOT, OUT, PRIV, put, sha, read, now, SUITES, available, pack


def main():
    results = {}
    for suite, cmd in {
        "protocol": ["-m", "unittest", "discover", "-s", "tests"],
        "archive": ["-m", "unittest", "original.test_original"],
        "empirical": ["extensions/empirical_data/test_empirical.py"],
        "posthoc": ["extensions/stress_data/test_stress.py"],
        "controllers": ["extensions/control_data/selftest.py"],
        "physical_files": ["extensions/physical_data/restore.py"],
        "controller_locks": ["extensions/control_data/restore.py"],
        "archive_recount": ["original/recount.py"],
    }.items():
        r = subprocess.run(
            [sys.executable, "-B", *cmd],
            cwd=HERE,
            capture_output=True,
            text=True,
            timeout=420,
        )
        if r.returncode:
            raise RuntimeError((suite, (r.stdout + r.stderr)[-600:]))
        count = re.search(r"Ran (\d+) tests?", r.stdout + r.stderr)
        record = {"status": "pass"}
        if count:
            record["unittest_cases"] = int(count[1])
        if suite == "controllers":
            obj = json.loads(r.stdout)
            if obj != read(HERE / "extensions/control_data/validation.json"):
                raise ValueError("controller selftest drift")
            record.update(assertions=obj["tests"])
        results[suite] = record
        print(suite, record, flush=True)
    for k in SUITES:
        available(k)
    data = read(HERE / "extensions/empirical_data/full-replay.json")
    assert data["full"] and data["replayed_members"] == data["mapped_members"] == 21885
    tool = ROOT / "dram-bench/vault/v7/OpenSTA/build/sta"
    sta = subprocess.check_output([str(tool), "-version"], text=True).strip()
    put(
        OUT / "checks.json",
        dict(
            at=now(),
            model_requests=0,
            python=platform.python_version(),
            libs={
                name: importlib.metadata.version(name)
                for name in ["requests", "klayout", "scipy", "numpy", "pyarrow"]
            },
            tools={"sta": sta, "sta_sha256": sha(tool.read_bytes())},
            suites=results,
            smartmem=data,
            inputs={k: len(available(k)) for k in SUITES},
        ),
    )


if __name__ == "__main__":
    main()
