"""Small offline validation suite, including adverse input and accounting cases."""
import unittest
from copy import deepcopy
from replay import HERE, source, card, SIL, sha, widen, LOCK, DB, native
from protocol import facts
from unittest.mock import patch
import os
from summarize import eligible, bind, verify_record, physical_comparison, collect

class ReplayTests(unittest.TestCase):
    def test_contract_reject(self):
        meta,body,_=bind("case_25018")
        self.assertIsNone(body)
        self.assertEqual((meta["edit_1based"],meta["old_count"],meta["required_count"]),(2,0,1))

    def test_timeout_only(self):
        for k in SIL:
            gp=card(k)[2]/"tests/private/grader/run.py"
            orig=gp.read_bytes()
            self.assertEqual(sha(orig),LOCK[str(gp.relative_to(DB))])
            patched,edits=widen(orig)
            lines=patched.splitlines(keepends=True)
            for line,a,b in edits:
                self.assertLess(a,b)
                lines[line-1]=lines[line-1].replace(f"timeout={b}".encode(),f"timeout={a}".encode())
            self.assertEqual(b"".join(lines),orig)

    def test_controls(self):
        cases=dict(starter=dict(status="verdict",stage="functional",grader_passed=False),
                   oracle=dict(status="verdict",stage="done",grader_passed=True),
                   submission=dict(status="verdict",stage="structural",grader_passed=False))
        self.assertEqual(eligible(cases),("graded",False))
        for key in cases:
            x=deepcopy(cases)
            x[key].update(status="timeout",grader_passed=None)
            self.assertIsNone(eligible(x)[1])
        for key in ("starter","oracle"):
            x=deepcopy(cases)
            x[key]["grader_passed"]=not x[key]["grader_passed"]
            self.assertIsNone(eligible(x)[1])
        self.assertIsNone(eligible({"starter":cases["starter"]})[1])

    def test_full_seed_control(self):
        name="case_25010"
        args=bind(name)
        p=HERE/"records"/name/"original.native.oracle.json"
        if not p.exists():self.skipTest("requires local controls")
        r=source.load(p)
        verify_record(p,r,*args)
        self.assertTrue(r["grader_passed"])
        r["reward"]["seed_results"].pop()
        r["reward_sha256"]=source.seal(r["reward"])
        with self.assertRaises(ValueError):
            verify_record(p,r,*args)

    def test_two_seed_contract_and_environment(self):
        with patch.dict(os.environ, {"SEED":"317"}):
            self.assertNotIn("SEED", native.machine(HERE))
        for k in SIL:
            seeds,_ = facts(k)
            self.assertEqual(seeds["default_order"], [101,202])
            self.assertTrue(seeds["stop_after_first_verifier_failure"] and seeds["pass_requires_all"])
            expected = [101,202] if k in {"case_9014","case_2001"} else [101]
            self.assertEqual(seeds["original_pnr_seeds"], expected)
        for item in ({"seed":202},{"detail":"seed=202"}):
            with self.assertRaises(ValueError):
                native.seed_ids({"seed_results":[item]}, [101,202])

    def test_substitution_or_renaming(self):
        k="case_25010"
        args=bind(k)
        p=HERE/"records"/k/"original.native.submission.json"
        if not p.exists():self.skipTest("requires local answer")
        r=source.load(p)
        verify_record(p,r,*args)
        for key in ["answer_sha256","harness_sha256","input_sha256","runner_sha256","receipt_sha256","reward_sha256"]:
            with self.assertRaises(ValueError):
                verify_record(p,{**r,key:"0"*64},*args)

    def test_strict_controls_used_only_after_verified_timeout(self):
        k="case_23010"
        if not (HERE / "records" / k / "extended.native.submission.json").is_file():
            self.skipTest("needs original plus extended submission")
        r=collect(k)
        self.assertEqual(r["control_protocol"],"original")
        a,b=[v for v in r["attempts"] if v["backend"]!="recovery"]
        self.assertEqual(a["status"],"submission_timeout")
        self.assertIsNone(a["passed"])
        self.assertEqual(b["roles"]["submission"]["profile"],"extended")
        for mode in ("starter","oracle"):
            self.assertEqual(a["roles"][mode]["sha256"],b["roles"][mode]["sha256"])

    def test_recovery_preserves_old_attempts_and_uses_only_original(self):
        from recovery import TARGETS,plan,ROLES
        for k,boundary in TARGETS.items():
            row=collect(k)
            for role in ROLES[:ROLES.index(boundary)]:
                with self.assertRaises(ValueError): plan(k,role)
            if "recovery" not in row:continue
            first,second,third=row["attempts"]
            self.assertEqual([a["protocol"] for a in (first,second,third)],["original","original","extended"])
            self.assertEqual(first["status"],boundary+"_timeout")
            self.assertEqual(second["backend"],"recovery")
            self.assertEqual(row["protocol"],"original" if second["passed"] is not None else "extended")
            for role,entry in second["roles"].items():
                self.assertEqual(entry["profile"],"original")
                if ROLES.index(role)<ROLES.index(boundary):
                    self.assertEqual(entry,first["roles"][role])
                    continue
                path=HERE/entry["path"]
                rec=source.load(path)
                self.assertEqual(rec["timeouts"],[])
                self.assertEqual(rec["outer_seconds"],1200)
                self.assertEqual(rec["original_grader_sha256"],rec["grader_sha256"])
                altered=deepcopy(rec)
                altered["reservation"]["sha256"]="0"*64
                with self.assertRaises(ValueError): verify_record(path,altered,*bind(k))

    def test_physical_equivalence_is_not_a_verdict(self):
        q=dict(id="case_9014",backend="linux",role="submission",
               physical_calls=[dict(input_sha256={"mapped.v":"x","pdk/lib":"y","flow.tcl":k},
                                    seconds=42.0) for k in ["A","B"]])
        rep=physical_comparison(q)
        self.assertTrue(rep["mapped_equal"] and rep["pdk_equal"])
        self.assertFalse(rep["raw_tcl_equal"])
        self.assertIsNone(rep["normalized_tcl_equal"])
        self.assertNotIn("passed",rep)
        q["physical_calls"].pop()
        self.assertIsNone(physical_comparison(q))

if __name__=="__main__":unittest.main()
