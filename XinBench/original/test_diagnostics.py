"""Tests for conservative eligibility; no EDA process or candidate runs."""

import unittest
from diagnose import supported, BASE, source, front_end


def controls(
    stage="functional", starter="verdict", oracle="timeout", reason="OpenROAD timed out"
):
    return {
        "controls": [
            {"mode": "starter", "status": starter, "passed": False, "stage": stage},
            {
                "mode": "oracle",
                "status": oracle,
                "passed": None,
                "stage": "timeout",
                "detail": reason,
            },
        ]
    }


class StageControl(unittest.TestCase):
    def test_control_must_distinguish(self):
        self.assertIsNone(supported(controls(starter="timeout")))
        self.assertIsNone(supported(controls(stage="compile")))
        self.assertIsNone(supported(controls(oracle="environment_error")))
        self.assertIsNone(
            supported(controls(reason="compilation timed out after 120 seconds"))
        )
        self.assertIsNone(supported(controls(reason="OpenROAD unavailable")))
        self.assertIsNone(supported({"controls": []}))

    def test_validated_early_path(self):
        self.assertEqual(supported(controls()), "functional")
        self.assertEqual(supported(controls(stage="behavior")), "behavior")
        data = controls(stage="behavior")
        data["controls"][1].update(stage="physical", status="verdict", passed=False)
        self.assertEqual(supported(data), "behavior")

    def test_probe_scope(self):
        for k in ["case_23013","case_23014","case_25018"]:
            orig=(source.SI / "tasks" / k / "tests/test.sh").read_bytes()
            probe=front_end(orig)
            self.assertEqual(probe.count(b"--skip-pnr"),1)
            self.assertEqual(probe.replace(b"--skip-pnr ",b"").replace(
                b"SEEDS=(101)",b"SEEDS=(101 202)"), orig)
            with self.assertRaises(RuntimeError):
                front_end(probe)
        with self.assertRaises(RuntimeError):
            front_end(b"")

    def test_local_live_negative(self):
        p = BASE / "diagnostics/case_2001.early.starter.json"
        if not p.exists():
            self.skipTest("diagnostic control not run")
        seen = source.load(p)
        self.assertIsNone(seen["passed"])
        self.assertIsNone(seen["score"])
        self.assertFalse(seen["diagnostic_verdict"])
        self.assertEqual(seen["diagnosis"], "functional_reject")
        control = source.load(BASE / "controls/case_2001.json")
        self.assertEqual(seen["log_hash"], control["controls"][0]["log_hash"])


if __name__ == "__main__":
    unittest.main()
