"""Run as python3.12 -B -m circuits.verify from XinBench5/. No service calls."""

import hashlib
import json
from concurrent.futures import ThreadPoolExecutor

from . import calibration, grade, tasks
from .contracts import worst
from .fixtures import PUBLIC, PVT, SPECS
from .spice import HERE, simulate

DEV = {
    "X1": ("ss", "ss", 923, 97, 1.13, 1.10),
    "X2": ("ff", "ff", 1072, -22, 0.89, 0.91),
    "X3": ("ss", "ff", 953, 70, 1.12, 1.04),
    "X4": ("ff", "ss", 969, 54, 1.07, 1.11),
}


def check(expr):
    if not expr:
        raise AssertionError("control mismatch")


def replay(item):
    i, row = item
    for k, obs in {**row["public"], **row["dev"]}.items():
        check(simulate(i, row["design"], k) == obs)
    check(not all(r[-1] for r in worst(i, row["public"])))


def main():
    cards = tasks()
    check(len({t["prompt"] for t in cards}) == 10)
    frozen = json.loads((HERE.parent / "freeze/circuits.json").read_bytes())
    raw = json.dumps(
        frozen["contract"], ensure_ascii=False, sort_keys=True, separators=(",", ":")
    ).encode()
    check(
        hashlib.sha256(raw).hexdigest()
        == frozen["sha256"]
        == "38ee2d4ca097df6cfef55a7ef599deaff725b7024b7eadf8e0d040fd80b01b49"
    )
    for card, expected in zip(cards, frozen["contract"]["inputs"], strict=True):
        check(all(card[k] == expected[k] for k in ("id", "title", "lane")))
        check(hashlib.sha256(card["prompt"].encode()).hexdigest() == expected["prompt"])
    check(grade(cards[-1]["id"], "{}")["pass"] is None)
    check(grade(cards[-1]["id"], "{}", True)["status"] == "evaluator_only")
    print("10 frozen prompts verified. Task 10 is prompt-only.")
    for file, meta in json.loads((HERE / "models/index.json").read_bytes()).items():
        check(hashlib.sha256((HERE / file).read_bytes()).hexdigest() == meta["sha256"])
    cal = calibration()
    inputs = [(i, row) for i in SPECS for row in cal[str(i)]]
    PVT.update(DEV)
    try:
        with ThreadPoolExecutor(max_workers=4) as pool:
            list(pool.map(replay, inputs))
    finally:
        for name in DEV:
            del PVT[name]
    print("Calibration rows", len(inputs), "ngspice runs", len(inputs) * 7)
    for card in cards[:9]:
        for bad in (
            "null",
            "[]",
            "{}",
            '{"w":true}',
            '{"a":1,"a":2}',
            '{"wd":"1\\n.control"}',
            '{"wd":NaN}',
        ):
            check(not grade(card["id"], bad)["pass"])
    print("Rejected malformed inputs", 9 * 7)
    for i, card in enumerate(cards[:9], 1):
        raw = json.dumps(cal[str(i)][0]["design"])
        for public in [True, False]:
            result = grade(card["id"], raw, public)
            check(result["pass"] is False)
            obs = json.loads(result["feedback"])["measured"]
            check(set(obs) == set(PUBLIC if public else PVT))
            check(all(obs[k] == cal[str(i)][0]["public"][k] for k in PUBLIC))
    print("9 public and 9 full grader replays verified on calibration designs.")


if __name__ == "__main__":
    main()
