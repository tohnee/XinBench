"""Run a public prompt inspection, candidate check or offline self-test."""

import argparse
import hashlib
import json
import sys

from . import grade, tasks


def check(ok):
    if not ok:
        raise RuntimeError("Engineering public self-test failed")


def selftest(questions):
    check(len(questions) == 5)
    bad = [
        "{}",
        "null",
        "[]",
        "",
        '{"edits":[],"reset":2,"reset":1}',
        '{"edits":[],"reset":NaN}',
        '{"edits":[],"reset":2.0}',
        '{"edits":[],"reset":true}',
        "[" * 2000,
        "x" * 16385,
    ]
    for key, prompt in questions.items():
        check(grade(key, "{}")["pass"] is None)
        for sample in bad:
            check(grade(key, sample, public=True)["pass"] is False)
        if key.startswith("LD-"):
            # Empty audit placeholders test only the public shape.
            a = {"audit": [None] * len(json.loads(prompt.splitlines()[-2]))}
            if key == "LD-475":
                a.update(read=[0] * 4, write=[0] * 4, merge=[0] * 8)
            elif key == "LD-491":
                a.update(on=[0] * 4, off=[0] * 4, phase=0)
            else:
                a.update(next=[0] * 8)
            check(grade(key, json.dumps(a), True)["feedback"] == "局部逻辑向量不符")
    # All experiments together form a non-minimal feasibility check.
    plans = []
    for p in json.loads(questions["AXI-DIAG"].splitlines()[-1]):
        ids = list(range(len(p["rows"])))
        codes = [0] * p["n"]
        for mask, _ in reversed(p["rows"]):
            codes = [
                2 * code + ((int(mask, 16) >> j) & 1) for j, code in enumerate(codes)
            ]
        plans.append({"detect": ids, "diagnose": ids, "codes": codes})
    check(grade("AXI-DIAG", json.dumps({"plans": plans}), True)["pass"] is True)
    plans[0]["codes"].reverse()
    check(grade("AXI-DIAG", json.dumps({"plans": plans}), True)["pass"] is False)
    check(
        grade("HBM-SDC", '{"edits":[],"reset":1}', True)["feedback"].startswith(
            "标称点不符针号"
        )
    )
    print(
        "5 public prompts, 50 malformed inputs, 6 probe checks and 5 unscored finals verified."
    )


def main():
    questions = {t["id"]: t["prompt"] for t in tasks()}
    parser = argparse.ArgumentParser(description=__doc__)
    choice = parser.add_mutually_exclusive_group()
    choice.add_argument("--show", choices=questions)
    choice.add_argument("--probe", choices=questions)
    choice.add_argument("--selftest", action="store_true")
    args = parser.parse_args()
    if args.selftest:
        selftest(questions)
    elif args.show:
        sys.stdout.buffer.write(questions[args.show].encode("utf-8"))
    elif args.probe:
        result = grade(args.probe, sys.stdin.read(16385), public=True)
        print(json.dumps(result, ensure_ascii=False))
    else:
        for key, prompt in questions.items():
            print(key, hashlib.sha256(prompt.encode()).hexdigest())


if __name__ == "__main__":
    main()
