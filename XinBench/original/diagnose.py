"""Non-scoring stage evidence. Original results and answer files are never modified."""

from pathlib import Path
import argparse, json, os, sys, tempfile, shutil, re, time

HERE = Path(__file__).resolve().parent
PY = HERE.parents[1] / "dram-bench/.venv/bin/python"
if __name__ == "__main__" and Path(sys.prefix) != PY.parent.parent:
    os.execv(PY, [str(PY), "-B", str(HERE / "diagnose.py"), *sys.argv[1:]])
from bridge import BASE, SIL, DB, source, card, workspace, sha, make, BY_ID
from control import setup, native

FUNCTIONAL = {"behavior", "functional", "simulation", "functional_check"}


def supported(rec):
    values = {x["mode"]: x for x in rec["controls"]}
    a = values.get("starter", {})
    b = values.get("oracle", {})
    if not (
        a.get("status") == "verdict"
        and a.get("passed") is False
        and a.get("stage") in FUNCTIONAL
    ):
        return None
    # Identify the specific failing executable. A generic timeout says nothing about progress.
    detail = b.get("detail", "").lower()
    downstream = (
        b.get("status") == "verdict"
        and (
            b.get("passed") is True
            or b.get("stage") in {"physical", "pnr", "synthesis"}
        )
    ) or (
        b.get("status") == "timeout" and "openroad" in detail and "timed out" in detail
    )
    return a["stage"] if downstream else None


def front_end(shell):
    """Use only the first original seed and the grader's built-in --skip-pnr."""
    entries = [(b"SEEDS=(101 202)", b"SEEDS=(101)"),
               (b'--result "${SEED_JSON}"', b'--skip-pnr --result "${SEED_JSON}"')]
    for old, new in entries:
        if shell.count(old) != 1 or new in shell:
            raise RuntimeError("unexpected upstream seed driver")
        shell = shell.replace(old, new)
    return shell


def one(k, c, edits, relaxed, meta, probe=False):
    if not relaxed and not probe:
        return native.evaluate(c, edits)
    grader = "tests/test.sh" if probe else "tests/private/grader/run.py"
    lock = source.load(BASE / "source-lock.json")["local_files"]
    with tempfile.TemporaryDirectory(dir="/private/tmp") as d:
        w = Path(d).resolve()
        folder = w / k
        shutil.copytree(c[2], folder, symlinks=True)
        for p in folder.rglob("*"):
            if p.is_symlink():
                raise RuntimeError("unexpected upstream symlink")
            if p.is_file():
                expected = lock[str((c[2] / p.relative_to(folder)).relative_to(DB))]
                if sha(p.read_bytes()) != expected:
                    raise RuntimeError("verifier drift")
        script = folder / grader
        old = script.read_bytes()
        if probe:
            new = front_end(old)
            source.need(b'add_argument("--skip-pnr"' in
                        (folder / "tests/private/grader/run.py").read_bytes())
            meta["stage_probe"] = dict(
                file=grader, original_sha256=sha(old), temporary_sha256=sha(new),
                seed=101, skip_pnr=True, upstream_grader_modified=False,
            )
        else:
            new, n = re.subn(
                rb"(r_or = subprocess\.run\(\[str\(OPENROAD\),[^\n]+timeout=)600(\))",
                rb"\g<1>1800\g<2>",
                old,
            )
            if n != 1 or new.replace(b"timeout=1800)", b"timeout=600)") != old:
                raise RuntimeError("no unique 600s OpenROAD invocation")
            meta["timeout_change"] = dict(
                file=grader,
                original_sha256=sha(old),
                temporary_sha256=sha(new),
                openroad_seconds=[600, 1800],
                outer_seconds=[1200, 4200],
            )
        script.write_bytes(new)
        dest = w / "solution"
        logs = w / "logs"
        logs.mkdir()
        native.apply_files(dest, source.public(c)["paths"], edits)
        rc, tail = native.run(
            [folder / "tests/test.sh", dest, logs],
            w,
            1200 if probe else 4200,
            True,
            ro=(folder,),
            rw=(dest, logs),
        )
        if rc or not (logs / "reward.json").is_file():
            raise RuntimeError("no complete verifier result")
        result = source.load(logs / "reward.json")
        source.need(
            result["task_id"] == k
            and result["verdict"] in ("PASS", "FAIL")
            and result["reward"] == int(result["verdict"] == "PASS")
        )
        seeds = [101] if probe else BY_ID["silicon/" + k]["seeds"]
        if result.get("seed_results"):
            native.seed_ids(result, seeds)
        if result["verdict"] == "PASS":
            if probe:
                source.need(result["seed_results"][0]["stage"] == "functional")
            source.need(
                len(result["seed_results"]) == len(seeds)
                and all(s["verdict"] == "PASS" for s in result["seed_results"])
            )
        state = native.runtime_check.silicon_status(
            result["verdict"],
            result.get("stage"),
            result.get("reason"),
            result.get("seed_results"),
            require_seed=True,
            tail=tail,
        )
        return dict(
            status=state,
            passed=(result["verdict"] == "PASS") if state == "verdict" else None,
            stage=result.get("stage", "done"),
            detail=result.get("reason", "")[-450:],
            log_hash=source.seal(result),
        )


def run(args, out):
    k = args.id
    if k not in SIL:
        raise ValueError("SiliconBench case required")
    ctrl = BASE / "controls" / f"{k}.json"
    if not ctrl.is_file():
        out.update(status="missing_control")
        return
    rec = source.load(ctrl)
    if rec["id"] != k or rec["prompt_sha256"] != make(k)["prompt_sha256"]:
        raise RuntimeError("control binding")
    stage = supported(rec)
    out.update(
        control_sha256=sha(ctrl.read_bytes()),
        prompt_sha256=rec["prompt_sha256"],
        verified_stage=stage,
    )
    if not stage:
        out.update(status="insufficient_stage_control")
        return
    c = card(k)
    if args.control:
        if args.answer:
            raise ValueError("conflicting answer and control")
        root = c[2] / (
            "solution/gold" if args.control == "oracle" else "environment/public"
        )
        body = {
            n: (root / n).read_text()
            for n in source.public(c)["paths"]
            if (root / n).is_file()
        }
        out["control_input_sha256"] = source.seal(body)
    else:
        if not args.answer:
            raise ValueError("answer file required")
        raw = Path(args.answer).read_bytes()
        out["answer_sha256"] = sha(raw)
        try:
            if len(raw) > 3000000:
                raise ValueError("oversize")
            body = workspace.submission("silicon/" + k, c, raw.decode())
            if not body or not set(body) <= set(source.public(c)["paths"]):
                raise ValueError("not allowed")
        except (ValueError, UnicodeError, TypeError, RecursionError):
            out.update(status="invalid_output")
            return
        if args.relaxed:
            path = BASE / "diagnostics" / f"{k}.extended.oracle.json"
            if (
                not path.exists()
                or source.load(path).get("diagnostic_verdict") is not True
                or source.load(path).get("control_sha256") != out["control_sha256"]
            ):
                out.update(status="no_extended_reference")
                return
    setup()
    # A full 600s timeout is already documented for the upstream oracle on seed 101.
    # For remaining tasks inspect this exact prefix only and never award a score.
    probe = (
        not args.relaxed and not args.full and stage == "functional"
        and k in {"case_23013", "case_23014", "case_25018"}
        and any(x["mode"] == "oracle" and "openroad" in x.get("detail","").lower()
                and x["status"] == "timeout" for x in rec["controls"])
    )
    seen = one(k, c, body, args.relaxed, out, probe)
    detail = seen.get("detail", "")
    out.update(
        status=seen["status"],
        stage=seen.get("stage"),
        log_hash=seen.get("log_hash"),
        detail_sha256=sha(detail),
        observed_rejection=False,
    )
    if seen["status"] != "verdict":
        out["reason"] = detail[-240:]
        return
    if re.search(
        r"(?i)timed?\s*out|timeout|missing tool|no such file|unable to open|permission denied|failed to start|cannot execute|segmentation fault|signal \d+|killed",
        detail,
    ):
        out.update(status="uncertain_environment")
        return
    if seen.get("passed") is False and seen.get("stage") == stage:
        # The testbench itself must report a failure. A generic compiler error is not enough.
        if re.search(
            r"(?i)\b(?:TB_FAIL|TEST_FAIL|mismatch|assertion failed|FAIL_[A-Z_]+|FATAL|simulation failed|testbench failed|checks=|got=)",
            detail,
        ):
            out.update(
                observed_rejection=True,
                diagnostic_verdict=False,
                diagnosis="functional_reject",
                evidence=detail.replace(str(DB), "<upstream>")[-430:],
            )
    if args.relaxed and seen.get("passed") is True:
        out.update(diagnostic_verdict=True, diagnosis="extended_all_seeds_pass")
    if probe and seen.get("passed") is True:
        out.update(stage="functional", diagnosis="seed101_pre_pnr_pass")
    if not out.get("diagnosis"):
        out["diagnosis"] = "no_supported_early_rejection"


def already_checked(args):
    """Reuse only a previously completed diagnostic bound to this exact current receipt."""
    if args.id not in SIL or args.relaxed or args.full or args.control or not args.answer:
        return
    artifact = BASE / "diagnostics" / (args.id + ".json")
    if not artifact.is_file():
        return
    rec = source.load(artifact)
    if rec.get("answer_sha256") != sha(Path(args.answer).read_bytes()):
        return
    from check_diagnostics import match
    from watch_silicon import check
    pair = check(args.id, BASE.parent / "results/00-sil" / args.id)
    if pair is None or pair[1] != rec.get("receipt_sha256"):
        return
    match(args.id, rec)
    source.need(rec["input_kind"] == "submission" and not rec["extended"])
    return rec


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("id")
    ap.add_argument("answer", nargs="?")
    ap.add_argument("--control", choices=["starter", "oracle"])
    ap.add_argument("--relaxed", action="store_true")
    ap.add_argument("--full", action="store_true", help="Disable a prefix-only probe")
    args = ap.parse_args()
    out = dict(
        id=args.id,
        passed=None,
        score=None,
        diagnostic_verdict=None,
        scope="diagnostic_only",
        input_kind=args.control or "submission",
        extended=args.relaxed,
        adapter_sha256=sha(Path(__file__).read_bytes()),
    )
    started = time.monotonic()
    gate = None
    try:
        if args.answer and not args.full and not args.relaxed and args.id in SIL:
            # Two local workers may have queued the same case. Only one simulates.
            import fcntl
            gate = (BASE / "controls" / (args.id + ".json")).open("rb")
            try:
                fcntl.flock(gate, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                fcntl.flock(gate, fcntl.LOCK_EX)
                # Wait for the parent process to publish the bound record atomically.
                for _ in range(100):
                    if (BASE / "diagnostics" / (args.id + ".json")).is_file():
                        break
                    time.sleep(0.1)
        existing = already_checked(args)
        if existing:
            print(json.dumps(existing, ensure_ascii=False, allow_nan=False), flush=True)
            return
        run(args, out)
    except Exception as e:
        out.update(
            status="infrastructure_error", reason=f"{type(e).__name__}: {str(e)[:190]}"
        )
    finally:
        if gate is not None:
            gate.close()
    out.setdefault("diagnosis", out["status"])
    out["seconds"] = round(time.monotonic() - started, 3)
    print(json.dumps(out, ensure_ascii=False, allow_nan=False), flush=True)


if __name__ == "__main__":
    main()
