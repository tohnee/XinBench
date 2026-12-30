"""Offline checks, no model traffic. Requires verified local evidence for positive controls."""

import hashlib
import json
from pathlib import Path
from unittest import TestCase, main, mock, skipUnless
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import empirical as em

NAIVE = {
    "LAT": [1, 2, 1, 1, 2, 1],
    "VOLT": [0, 1, 0],
    "VTS": [1, 0, 0],
    "MESS": [1, 1],
    "ETCH": [1, 0, 0, 0],
    "FIELD": [1, 0, 0, 0, 0, 0, 0],
}


def candidate(w):
    return json.dumps({"w": w})


class Contracts(TestCase):
    def test_tasks(self):
        tasks = em.tasks()
        self.assertEqual([t["id"] for t in tasks], ["EMP-" + n for n in em.NAMES])
        self.assertEqual(len(set(t["prompt"] for t in tasks)), 6)
        for t in tasks:
            self.assertFalse(
                any(
                    marker in t["prompt"]
                    for marker in (
                        "/Users/",
                        "reference.json",
                        "limits.json",
                        "private-xinbench",
                        "/vault/",
                    )
                )
            )

    def test_malformed(self):
        for name in em.NAMES:
            for bad in [
                "not json",
                '{"w":true}',
                "[]",
                "{}",
                '{"w":[],"w":[]}',
                '{"w":[-Infinity]}',
                '{"w":[NaN]}',
                candidate(NAIVE[name] + [0]),
                candidate([True] + NAIVE[name][1:]),
                json.dumps({"w": NAIVE[name], "v": 0}),
                "0" * 2049,
            ]:
                with self.subTest(name=name):
                    self.assertIs(em.grade("EMP-" + name, bad, True)["pass"], False)
        self.assertIs(em.grade("EMP-UNKNOWN", "{}", False)["pass"], None)
        self.assertIs(em.grade("EMP-ETCH", "{}", "False")["pass"], None)

    def test_semantic_bounds(self):
        for n, bad in {
            "LAT": [0, 0, 1, 0, 1, 1],
            "VOLT": [0, 0, 0],
            "VTS": [2, 2, -2],
            "MESS": [1, 0],
            "ETCH": [1, 1, 1, 2],
            "FIELD": [0] * 7,
        }.items():
            self.assertIs(em.grade("EMP-" + n, candidate(bad), False)["pass"], False)

    def test_missing_evidence_is_not_model_failure(self):
        with mock.patch.object(em, "PRIVATE", em.HERE / "absent-fixture"):
            for n in em.NAMES:
                self.assertIs(
                    em.grade("EMP-" + n, candidate(NAIVE[n]), False)["pass"], None
                )

    def test_checksum_failure(self):
        import tempfile

        with (
            tempfile.TemporaryDirectory() as d,
            mock.patch.object(em, "PRIVATE", Path(d)),
        ):
            (Path(d) / "VTS-cal.json").write_text("[]")
            self.assertIs(
                em.grade("EMP-VTS", candidate(NAIVE["VTS"]), True)["pass"], None
            )

    def test_toy_math(self):
        self.assertEqual(
            em.score("LAT", [0, 1, 1, 0, 1, 1], [[0, [1, 2, 4, 1]], [1, [4, 1, 0, 0]]]),
            [2, 0],
        )
        self.assertEqual(em.score("VOLT", [0, 1, 0], [[1, 1, 2]]), [1, 1])
        self.assertEqual(em.score("VTS", [1, 0, 0], [[0, 1, 2, 3]]), [0, 0])
        self.assertEqual(
            em.score("MESS", [1, 2], [[0, 0.5, 1, 3, 2], [1, 0.5, 1, 5, 2]]), [0] * 4
        )
        self.assertEqual(em.score("ETCH", [1, 0, 0, 0], [[5, 0, 0, 0, 6]]), [1, 1])
        # One review available at 1%, five at 5%, all appear on day two.
        early = ([2] + [0] * 6, 2)
        event = ([0] * 7, 1)
        normal = ([1] + [0] * 6, 0)
        days = [[normal] * 10, [early, event] + [normal] * 88]
        self.assertEqual(em.score("FIELD", NAIVE["FIELD"], days), [1 / 99, 1 / 95, 0])


@skipUnless(
    (em.PRIVATE / "reference.json").exists(),
    "offline private calibration bundle required",
)
class LocalRegression(TestCase):
    def test_all_accepted(self):
        raw = (em.PRIVATE / "reference.json").read_bytes()
        ref = json.loads(raw)
        cards = json.loads((em.HERE / "cards.json").read_bytes())
        for n in em.NAMES:
            self.assertEqual(
                hashlib.sha256(raw).hexdigest(), cards[n]["reference_sha256"]
            )
            for public in (True, False):
                r = em.grade("EMP-" + n, candidate(ref[n]["w"]), public)
                self.assertIs(r["pass"], True, n)
                if not public:
                    self.assertEqual(r["feedback"], "terminal accepted")

    def test_all_rejected(self):
        for n in em.NAMES:
            for public in (True, False):
                r = em.grade("EMP-" + n, candidate(NAIVE[n]), public)
                self.assertIs(r["pass"], False, n)
                if not public:
                    self.assertEqual(r["feedback"], "terminal rejected")

    def test_public_never_loads_holdout(self):
        orig = em.load

        def check(name, tag):
            self.assertEqual(tag, "cal")
            return orig(name, tag)

        with mock.patch.object(em, "load", check):
            for n in em.NAMES:
                self.assertIn(
                    "calibration only",
                    em.grade("EMP-" + n, candidate(NAIVE[n]), True)["feedback"],
                )


if __name__ == "__main__":
    main()
