"""Verify the v4 public snapshot offline with only the Python standard library."""
import hashlib
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "output/XinBench-4.0"
X = ROOT / "XinBench4"


def require(condition, message):
    if not condition:
        raise ValueError(message)


def read(path):
    return json.loads(path.read_bytes())


def digest(blob):
    return hashlib.sha256(blob).hexdigest()


def main():
    pins = {}
    for row in (ROOT / "publication/XinBench-4.0.sha256").read_text().splitlines():
        h, name = row.split("  ", 1)
        f = ROOT / name
        require(f.resolve().is_relative_to(ROOT) and not f.is_symlink(), name)
        require(name not in pins and digest(f.read_bytes()) == h, "digest mismatch " + name)
        pins[name] = h
    print(f"Verified {len(pins)} public file digests.")
    env = [sys.executable, "-BS"]
    result = subprocess.check_output(env + ["XinBench4/recount.py"], cwd=ROOT)
    report = read(OUT / "recount.json")
    require(json.loads(result) == report and report["verified"], "recount")
    subprocess.run(env + ["publication/leaderboard4.py"], check=True, cwd=ROOT)
    subprocess.run(env + ["publication/inventory4.py"], check=True, cwd=ROOT,
                   stdout=subprocess.DEVNULL)
    print("Inventory, historical overlap and common-item counts verified.")
    for suite, name, n in [("control", "main5", 5), ("stress", "stress2", 2)]:
        cards = read(X / "public_exam" / (name + ".json"))
        freeze = read(X / "freeze" / (suite + ".json"))["contract"]
        expected = {t["id"]: t for t in freeze["task_rows"]}
        require(len(cards) == len(set(t["id"] for t in cards)) == n, "sample count")
        for t in cards:
            require(set(t) == {"id","lane","prompt"}, "unexpected sample metadata")
            require(digest(t["prompt"].encode()) == expected[t["id"]]["prompt"]
                    and t["lane"] == expected[t["id"]]["lane"], "sample drift")
    print("7 public prompts cross-checked against the original contracts.")
    print(f"{report['slots']} rows, {report['paired']} mode pairs, "
          f"{report['original_inputs']} original inputs, {report['api_calls']} API calls.")


if __name__ == "__main__":
    main()
