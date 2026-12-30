"""Verify the non-model evidence. Keep individual responses and holdout metrics private."""

import sys
import json
import hashlib
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import empirical as em
from test_empirical import NAIVE, candidate


def sha(data):
    return hashlib.sha256(data).hexdigest()


def evidence():
    files = [
        "../empirical.py",
        "tasks.json",
        "manifest.json",
        "cards.json",
        "build.py",
        "freeze.py",
        "verify_local.py",
        "test_empirical.py",
        "LICENSE-latency",
    ]
    proof = {
        "files": {f: sha((em.HERE / f).read_bytes()) for f in files},
        "selftest_only": True,
        "model_requests": 0,
        "tasks": {},
    }
    ref = json.loads((em.PRIVATE / "reference.json").read_bytes())
    for name in em.NAMES:
        pos = candidate(ref[name]["w"])
        neg = candidate(NAIVE[name])
        c = em.load(name, "cal")
        t = em.load(name, "eval")

        def n(a):
            if name == "LAT":
                return sum(max(p) > 0 for _, p in a)
            if name == "FIELD":
                return sum(map(len, a))
            return len(a)

        accepted = []
        rejected = []
        for trial in [True, False]:
            accepted.append(em.grade("EMP-" + name, pos, trial)["pass"] is True)
            rejected.append(em.grade("EMP-" + name, neg, trial)["pass"] is False)
        if not all(accepted + rejected):
            raise ValueError(name + " self-test mismatch")
        proof["tasks"]["EMP-" + name] = {
            "calibration_count": n(c),
            "holdout_count": n(t),
            "positive_accepted": True,
            "naive_rejected": True,
        }
    if proof["files"] != json.loads((em.HERE / "public_pins.json").read_bytes()):
        raise ValueError("public adapter drift")
    return proof


if __name__ == "__main__":
    proof = evidence()
    path = em.HERE / "audit.json"
    if path.exists() and any(json.loads(path.read_bytes())[k] != proof[k]
                             for k in ("selftest_only", "model_requests", "tasks")):
        raise ValueError("evidence drift")
    if not path.exists():
        raise FileNotFoundError("missing historical audit")
    print(
        "empirical self-test only: six positive controls admitted and six weak baselines rejected in each mode"
    )
