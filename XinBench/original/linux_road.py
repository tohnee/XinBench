"""Reroute just OpenROAD to the pinned executable in an existing offline Linux guest.
No VM lifecycle operations. The upstream relay removes its private staging directory.
"""

import json, shutil, sys, tempfile, time, traceback
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from bridge import BASE, V, BY_ID, source, card, make
from external_run.engine import native
from external_run.physical import DRIVER, VERSION, relay

CASES = ("case_2001", "case_9014")


def evaluate(c, edits):
    case = c[2].name
    if case not in CASES:
        raise ValueError("unexpected Linux relay task")
    src = c[2]
    with tempfile.TemporaryDirectory(dir="/private/tmp") as td:
        w = Path(td).resolve()
        dest = w / "solution"
        native.apply_files(dest, source.public(c)["paths"], edits)
        tools = w / "tools"
        (tools / "bin").mkdir(parents=True)
        root = V / "v20/isolated-tools/external-abc"
        for n in ("oss-cad-suite", "iverilog-v13", "verilator-v5.038"):
            (tools / n).symlink_to(root / n)
        for p in (root / "bin").iterdir():
            if p.name != "openroad":
                (tools / "bin" / p.name).symlink_to(p)
        driver = tools / "bin/openroad"
        driver.write_text(DRIVER)
        driver.chmod(0o700)
        calls = []
        with ThreadPoolExecutor(1) as pool:
            r = pool.submit(
                native.runtime_check.with_tools,
                tools,
                native.run,
                [src / "tests/test.sh", dest, w / "logs"],
                w,
                1300,
                True,
            )
            while not r.done():
                for ready in w.glob(case + "_*/.start-physical"):
                    if (
                        ready.is_symlink()
                        or ready.parent.is_symlink()
                        or ready.parent.resolve().parent != w
                    ):
                        raise RuntimeError("invalid relay path")
                    if not (ready.parent / ".physical-exit").exists():
                        try:
                            calls.append(relay(ready.parent))
                        except Exception as e:
                            (ready.parent / ".physical-out").write_text(
                                "Linux OpenROAD infrastructure failure"
                            )
                            (ready.parent / ".physical-exit").write_text("71\n")
                            msg = (
                                str(getattr(e, "stderr", b""))[-256:]
                                if getattr(e, "stderr", None)
                                else str(type(e).__name__)
                            )
                            raise RuntimeError("Linux guest failed " + msg) from None
                time.sleep(0.2)
            code, log = r.result()
        if code:
            raise RuntimeError("verifier exit " + str(code))
        result = source.load(w / "logs/reward.json")
        source.need(
            result["task_id"] == case
            and result["verdict"] in ("PASS", "FAIL")
            and result["reward"] == int(result["verdict"] == "PASS")
        )
        source.need(
            calls or result.get("stage") not in ("physical", "done", None),
            "missing physical evidence",
        )
        source.need(
            all(x["started"] and (x["exit"] == 0 or x["errors"]) for x in calls),
            "guest version/exit",
        )
        if result["verdict"] == "PASS":
            seeds = BY_ID["silicon/" + case]["seeds"]
            native.seed_ids(result, seeds)
            source.need(
                calls
                and len(result["seed_results"]) == len(seeds)
                and all(s["verdict"] == "PASS" for s in result["seed_results"])
            )
        status = native.runtime_check.silicon_status(
            result["verdict"],
            result.get("stage"),
            result.get("reason"),
            result.get("seed_results"),
        )
        return dict(
            status=status,
            passed=(result["verdict"] == "PASS") if status == "verdict" else None,
            stage=result.get("stage", "done"),
            log_hash=source.seal(result),
            openroad=VERSION,
            calls=calls,
        )


def check(case):
    from control import setup

    setup()
    c = card(case)
    rec = dict(
        id=case,
        prompt_sha256=make(case)["prompt_sha256"],
        ok=False,
        controls=[],
        blocker="Linux OpenROAD control mismatch",
        execution="linux_openroad",
        version=VERSION,
    )
    t = time.monotonic()
    try:
        for mode in ["starter", "oracle"]:
            root = c[2] / (
                "environment/public" if mode == "starter" else "solution/gold"
            )
            edits = {
                n: (root / n).read_text()
                for n in source.public(c)["paths"]
                if (root / n).is_file()
            }
            v = evaluate(c, edits)
            v.update(mode=mode, answer_sha256=source.seal(edits))
            rec["controls"].append(v)
            print(
                case,
                mode,
                v["status"],
                v["passed"],
                v["stage"],
                len(v["calls"]),
                flush=True,
            )
        rec["ok"] = all(
            v["status"] == "verdict" and v.get("passed") == (v["mode"] == "oracle")
            for v in rec["controls"]
        )
        if rec["ok"]:
            rec["blocker"] = ""
    except Exception as e:
        rec["blocker"] = str(e)[:360]
        traceback.print_exc()
    rec["seconds"] = round(time.monotonic() - t, 3)
    out = BASE / "linux" / f"{case}.json"
    out.parent.mkdir(exist_ok=True)
    out.write_text(json.dumps(rec, indent=2) + "\n")
    if rec["ok"]:
        promote(case)


def promote(case):
    out = BASE / "linux" / f"{case}.json"
    source.need(source.load(out)["ok"])
    active = BASE / "controls" / out.name
    if active.exists() and source.load(active).get("execution") != "linux_openroad":
        previous = out.with_name("mac-" + out.name)
        if not previous.exists():
            shutil.copyfile(active, previous)
    tmp = active.with_suffix(".linux")
    shutil.copyfile(out, tmp)
    tmp.replace(active)


if __name__ == "__main__":
    for case in sys.argv[1:]:
        if case not in CASES:
            raise ValueError(case)
        check(case)
