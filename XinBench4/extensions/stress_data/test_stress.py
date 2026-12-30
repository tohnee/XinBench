"""Offline post-hoc stress tests using only the owner's local witnesses."""

from pathlib import Path
import sys, json, unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import stress as s


def best():
    return json.loads((s.PRIV / "best.json").read_bytes())


class Stress(unittest.TestCase):
    def test_prompts(self):
        from questions import fifo, stack

        self.assertEqual([t["prompt"] for t in s.tasks()], [fifo(), stack()])

    def test_parse(self):
        for kind in ["ST-FIFO", "ST-STACK"]:
            for bad in (
                "[]",
                "{}",
                '{"plans":[],"plans":[]}',
                "x" * 5000,
                '{"cert": [NaN]}',
            ):
                self.assertIs(s.grade(kind, bad, False)["pass"], False)

    @unittest.skipUnless(
        (s.PRIV / "best.json").is_file(), "local sealed witnesses required"
    )
    def test_witness(self):
        for kind, x in best().items():
            for mode in [True, False]:
                self.assertIs(s.grade(kind, s.dump(x), mode)["pass"], True)
        for kind, x in json.loads((s.PRIV / "negative.json").read_bytes()).items():
            self.assertIs(s.grade(kind, s.dump(x), True)["pass"], True)
            self.assertIs(s.grade(kind, s.dump(x), False)["pass"], False)

    @unittest.skipUnless(
        (s.PRIV / "best.json").is_file(), "local sealed witnesses required"
    )
    def test_commitment(self):
        witnesses = best()
        with patch.object(s, "PRIV", s.DATA / "not-here"):
            for kind, x in witnesses.items():
                self.assertIs(s.grade(kind, s.dump(x), True)["pass"], True)
                self.assertIs(s.grade(kind, s.dump(x), False)["pass"], None)

    @unittest.skipUnless(
        (s.PRIV / "best.json").is_file(), "local sealed witnesses required"
    )
    def test_forgery(self):
        for idx in range(4):
            for col in range(3):
                q = best()["ST-FIFO"]
                q["cert"][idx][col] += 1
                self.assertIs(s.grade("ST-FIFO", s.dump(q), False)["pass"], False)
                self.assertIs(
                    s.grade("ST-FIFO", s.dump(q), True)["pass"], idx in (1, 3)
                )
        for idx in range(3):
            for col in range(4, 9):
                q = best()["ST-STACK"]
                q["plans"][idx][col] += 1
                self.assertIs(s.grade("ST-STACK", s.dump(q), False)["pass"], False)
                self.assertIs(s.grade("ST-STACK", s.dump(q), True)["pass"], False)
        q = best()["ST-FIFO"]
        q["order"][0] = True
        self.assertIs(s.grade("ST-FIFO", s.dump(q), True)["pass"], False)
        q = best()["ST-STACK"]
        q["plans"][1][0] = q["plans"][1][1]
        self.assertIs(s.grade("ST-STACK", s.dump(q), True)["pass"], False)


if __name__ == "__main__":
    unittest.main()
