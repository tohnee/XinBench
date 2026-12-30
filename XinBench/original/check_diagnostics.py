"""Offline integrity check of non-scoring SiliconBench prefix diagnostics."""
import argparse
import json
import re
from bridge import BASE, SIL, source, sha, make, card, workspace
from diagnose import supported, front_end
from watch_silicon import check


def match(k, artifact):
    source.need(artifact["passed"] is artifact["score"] is None)
    source.need(artifact["scope"] == "diagnostic_only" and artifact["id"] == k)
    source.need(artifact["prompt_sha256"] == make(k)["prompt_sha256"])
    control = BASE / "controls" / (k + ".json")
    if artifact["control_sha256"] != sha(control.read_bytes()):
        control = BASE / "linux" / ("mac-" + k + ".json")
    source.need(artifact["control_sha256"] == sha(control.read_bytes()))
    bound = source.load(control)
    source.need(artifact["verified_stage"] == supported(bound))
    versions = [BASE / "diagnose.py", *list((BASE / "adapters").glob("diagnose-*.py.txt"))]
    source.need(artifact["adapter_sha256"] in {sha(f.read_bytes()) for f in versions})
    if "stage_probe" in artifact:
        t = (source.SI / "tasks" / k / "tests/test.sh").read_bytes()
        probe = artifact["stage_probe"]
        source.need(probe["seed"] == 101 and probe["skip_pnr"])
        source.need(probe["original_sha256"] == sha(t))
        source.need(probe["temporary_sha256"] == sha(front_end(t)))
    if "timeout_change" in artifact:
        m = artifact["timeout_change"]
        src = (source.SI / "tasks" / k / "tests/private/grader/run.py").read_bytes()
        new, n = re.subn(
            rb"(r_or = subprocess\.run\(\[str\(OPENROAD\),[^\n]+timeout=)600(\))",
            rb"\g<1>1800\g<2>",
            src,
        )
        source.need(artifact["extended"] and n == 1 and m["original_sha256"] == sha(src))
        source.need(m["temporary_sha256"] == sha(new))
        source.need(m["openroad_seconds"] == [600, 1800] and m["outer_seconds"] == [1200, 4200])
    if artifact["diagnostic_verdict"] is False:
        source.need(artifact["diagnosis"] == "functional_reject")
        source.need(artifact["observed_rejection"] and artifact.get("evidence"))
        source.need(artifact["stage"] == artifact["verified_stage"] and artifact["status"] == "verdict")
    if artifact["diagnostic_verdict"] is True:
        source.need(artifact["extended"] and artifact["diagnosis"] == "extended_all_seeds_pass")
    return bound


def audit(strict=False):
    base = BASE / "diagnostics"
    report = {}
    pending = []
    references = {}
    for k in sorted(SIL):
        for alias, mode in [("extended.oracle", "oracle"), ("early.starter", "starter")]:
            path = base / f"{k}.{alias}.json"
            if path.is_file():
                rec = source.load(path)
                bound = match(k, rec)
                source.need(rec["input_kind"] == mode)
                ctrl = next(c for c in bound["controls"] if c["mode"] == mode)
                source.need(rec["control_input_sha256"] == ctrl["answer_sha256"])
                references[path.stem] = rec.get("diagnosis", rec["status"])
        folder = BASE.parent / "results/00-sil" / k
        path = base / (k + ".json")
        if not (folder / "receipt.json").is_file():
            report[k] = "pending_receipt"
            pending.append(k)
            source.need(not path.exists(), "missing receipt")
            continue
        pair = check(k, folder)
        if pair is None:
            source.need(not path.exists(), "incomplete submission diagnostic")
            report[k] = "skipped_" + source.load(folder / "receipt.json")["status"]
            continue
        if not path.is_file():
            report[k] = "pending_diagnostic"
            pending.append(k)
            continue
        d, h = pair
        rec = source.load(path)
        bound = match(k, rec)
        source.need(rec["input_kind"] == "submission" and not rec["extended"])
        source.need(rec["receipt_sha256"] == h and rec["answer_sha256"] == d["answer_sha256"])
        desc = {"diagnosis": rec["diagnosis"], "stage": rec.get("stage")}
        if rec["diagnosis"] == "invalid_output":
            c = card(k)
            try:
                resolved = workspace.submission("silicon/"+k, c, d["answer"])
            except (ValueError, TypeError, UnicodeError, RecursionError):
                resolved = None
            source.need(not resolved or not set(resolved) <= set(source.public(c)["paths"]),
                        "submission parser no longer rejects this record")
            if k == "case_25018":
                key = "code/sha512_acc_top.sv"
                edits = json.loads(d["answer"], object_pairs_hook=workspace.unique)[key]
                files = workspace.tree(c[2] / "environment/public")
                s = workspace.resolve({key: edits[:1]}, files)[key]
                count = s.count(edits[1]["old"])
                source.need(count == 0, "replacement mismatch evidence changed")
                desc["first_failed_edit"] = dict(path=key, index_1based=2, old_match_count=count)
        oracle = next((c for c in bound["controls"] if c["mode"] == "oracle"), {})
        if rec.get("log_hash") and rec.get("log_hash") == oracle.get("log_hash"):
            desc["same_result_digest_as_oracle"] = True
        report[k] = desc
    if strict and pending:
        raise ValueError("not finished: " + str(pending))
    return {"status": "pending" if pending else "verified", "submissions": report, "controls": references}


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("--strict", action="store_true", help="require all receipts handled")
    print(json.dumps(audit(cli.parse_args().strict), indent=2))
