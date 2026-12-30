"""No model calls. Local EDA cases are optional on machines without DRAM Bench."""

import unittest
from pathlib import Path

if __package__:
    from . import adapter, recount
else:
    import adapter, recount


class Snapshot(unittest.TestCase):
    def test_policy(self):
        self.assertEqual(recount.score([False, True]), 0.5)
        self.assertEqual(recount.score([True, True]), 1)
        self.assertEqual(recount.score([False]), 0)
        self.assertIsNone(recount.score([True, None]))
        for bad in ([], ["False"], [1], [None, False, True]):
            self.assertRaises(ValueError, recount.score, bad)

    def test_historical(self):
        results = recount.recount(
            recount.load("manifest.json"), recount.load("snapshot.json")
        )
        self.assertEqual(results["astra"]["core_decided"], 10)
        self.assertEqual(results["astra"]["points"], 659)
        self.assertEqual(results["glm54"]["points"], 513.5)
        self.assertEqual(results["deepseek"]["points"], 161.5)
        for m in ["opus", "fable", "kimi"]:
            self.assertEqual(results[m]["decided"], 0)

    def test_no_backfill(self):
        first = [
            r
            for r in recount.load("reuse.json")
            if r["model"] == "astra" and r["status"] == "hold"
        ]
        self.assertEqual(len(first), 1)
        self.assertTrue(first[0]["submitted"])
        self.assertIsNone(first[0]["pass"])
        extra = [
            r
            for r in recount.load("secondary.json")["rows"]
            if r["prompt"] == first[0]["prompt"]
        ]
        self.assertEqual([r["passed"] for r in extra], [False, False])

    def test_replay(self):
        data = recount.load("offline-replay.json")
        self.assertEqual(data["requests"], 0)
        self.assertTrue(all(row["matched"] for row in data["results"]))
        self.assertEqual(
            sum(len(r["result"]["positions"]) for r in data["results"]), 15
        )

    def test_corrupt_ledger(self):
        m = recount.load("manifest.json")
        x = recount.load("snapshot.json")
        x["ledger"][0][-1] = "False"
        self.assertRaises(ValueError, recount.recount, m, x)

    def test_bad_id(self):
        self.assertRaises(KeyError, adapter.grade, "../unauthorized", "hello")


@unittest.skipUnless(
    adapter.PY.is_file(), "requires preconfigured DRAM Bench workspace"
)
class Local(unittest.TestCase):
    def test_recovery(self):
        allrows = adapter.tasks(full=True)
        self.assertEqual(len(allrows), 932)
        self.assertEqual(sum(len(t["lanes"]) for t in allrows), 1212)

    def test_public_tools(self):
        row = adapter.tasks()[0]
        probe = adapter.grade(row["id"], "module candidate; endmodule", True)
        self.assertEqual([x["rc"] for x in probe["runs"]], [0, 0])
        self.assertIsNone(probe["pass"])
        self.assertNotIn(str(Path.home()), probe["feedback"])

    def test_bad_chipbench(self):
        row = adapter.tasks()[0]
        result = adapter.grade(row["id"], "module unknown_module; endmodule", False)
        self.assertIs(result["pass"], False)

    def test_guard(self):
        row = adapter.tasks()[1]
        result = adapter.grade(
            row["id"], 'module candidate; initial $display("debug"); endmodule', False
        )
        self.assertIn(result["positions"][0]["status"], ("policy_review", "verdict"))
        self.assertIsNot(result["pass"], True)


if __name__ == "__main__":
    unittest.main()
