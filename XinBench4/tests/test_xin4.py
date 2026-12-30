import unittest, json, tempfile, pathlib, sys, csv
from unittest.mock import patch
from concurrent.futures import ThreadPoolExecutor

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
import run, protocol as p, report


class Identity(unittest.TestCase):
    def test_hashes(self):
        hs = []
        for s in p.SUITES:
            a = p.available(s)
            self.assertEqual(
                len(a),
                {
                    "original": 11,
                    "empirical": 6,
                    "control": 6,
                    "physical": 2,
                    "stress": 2,
                }[s],
            )
            hs.extend(p.sha(t["prompt"]) for t in a.values())
        self.assertEqual(len(set(hs)), 27)

    def test_prior(self):
        for x in p.read(p.HERE / "original/reuse.json"):
            if x["submitted"] or x["model"] == "kimi":
                self.assertIsNotNone(p.old(x["model"], x["prompt"], "closed"))
            path = p.HERE / "do_not_resend.json"
            logged = (
                path.exists()
                and [x["model"], "agent", x["prompt"]] in p.read(path)["attempts"]
            )
            self.assertEqual(
                p.old(x["model"], x["prompt"], "agent") is not None, logged
            )

    def test_claim(self):
        t = p.available("physical")["PHY-DRC"]
        h = p.sha(t["prompt"])
        with (
            tempfile.TemporaryDirectory() as tmp,
            patch.object(p, "RUN", pathlib.Path(tmp)),
            patch.object(p, "old", return_value=None),
        ):

            def attempt(mode):
                return p.claim("astra", "physical", t["id"], mode, h)

            with ThreadPoolExecutor(6) as pool:
                self.assertEqual(
                    sum(x is not None for x in pool.map(attempt, ["closed"] * 12)), 1
                )
            self.assertIsNone(attempt("closed"))
            self.assertIsNotNone(attempt("agent"))
            self.assertIsNone(attempt("agent"))

    def test_duplicate_json(self):
        for s in ["physical", "control", "empirical", "stress"]:
            self.assertIs(p.judge(s, "dummy", '{"x":1,"x":2}')["pass"], False)

    def test_supplement(self):
        (r,) = [
            x
            for x in report.rows()
            if x["id"] == "OR-42548040490b"
            and x["model"] == "astra"
            and x["mode"] == "closed"
        ]
        self.assertIsNone(r["score"])
        self.assertEqual(r["supplement"], 0.0)
        self.assertEqual(r["source"], "chipmax")

    def test_counts(self):
        self.assertIsNone(report.total([{"score": None}, {"score": False}])["percent"])
        self.assertEqual(report.total([{"score": 0.5}, {"score": True}])["percent"], 75)
        self.assertEqual(len(report.rows()), 324)

    def test_judge_exception(self):
        with patch("extensions.physical.grade", side_effect=OSError):
            self.assertIsNone(p.judge("physical", "PHY-STA", "{}")["pass"])


class Physical(unittest.TestCase):
    def setUp(self):
        self.ref = p.read(p.PRIV / "physical/solutions.json")

    def grade(self, k, a, public=False):
        return p.judge("physical", k, p.pack(a), public)["pass"]

    def test_reference(self):
        for i, d in self.ref.items():
            for public in [True, False]:
                self.assertIs(self.grade(i, d, public), True)

    def test_rule_shift(self):
        d = self.ref["PHY-DRC"]
        for i in range(4):
            for delta in (-1, 1):
                z = d["rules"].copy()
                z[i] += delta
                self.assertIs(self.grade("PHY-DRC", dict(d, rules=z)), False)

    def test_geometry(self):
        d = self.ref["PHY-DRC"]
        for x in [[x + 1 for x in d["x"]], d["x"][::-1], [True] * 12]:
            self.assertIs(self.grade("PHY-DRC", dict(d, x=x)), False)

    def test_placement(self):
        d = self.ref["PHY-STA"]
        for xy in [d["xy"][::-1], [[0, 0]] * 12, d["xy"][:-1], [[2, 1]] + d["xy"][1:]]:
            self.assertIs(self.grade("PHY-STA", dict(xy=xy)), False)


class Remote(unittest.TestCase):
    class Fake:
        def __init__(self, code, data):
            self.status_code = code
            self.content = p.pack(data).encode()

        def json(self, **kw):
            return json.loads(self.content, **kw)

    def result(self, items, model="glm-5.4", stop="end_turn", effort="max", id="cnt"):
        return self.Fake(
            200,
            dict(
                model=model,
                content=items,
                stop_reason=stop,
                role="assistant",
                type="message",
                id=id,
                usage=dict(input_tokens=120, output_tokens=41),
                reasoning_effort=effort,
            ),
        )

    def simulate(self, outputs, agent=False):
        r = dict(mode="agent" if agent else "closed", calls=[], probes=[])
        with patch("requests.Session.post", side_effect=outputs) as post:
            run.api(
                "glm54",
                "task",
                lambda z: {"feedback": "public"},
                r,
                lambda _: None,
                "fake-not-a-secret",
                "system",
            )
            self.assertEqual(post.call_count, len(outputs))
            for call in post.call_args_list:
                self.assertFalse(call.kwargs["allow_redirects"])
                obj = json.loads(call.kwargs["data"])
                self.assertEqual(obj["output_config"]["effort"], "max")
                self.assertEqual("tools" in obj, agent)
        return r

    def test_no_retry(self):
        for e in [401, 402, 429, 500]:
            self.assertEqual(
                self.simulate([self.Fake(e, {"error": {"code": 1308}})])["status"],
                "http_" + str(e),
            )

    def test_identity(self):
        for x in [dict(model="glm-5.5"), dict(effort="high")]:
            self.assertEqual(
                self.simulate([self.result([], **x)])["status"], "identity_mismatch"
            )

    def test_feedback(self):
        call = dict(
            type="tool_use",
            name="test_candidate",
            input={"candidate_json": "{}"},
            id="abc",
        )
        r = self.simulate(
            [
                self.result([call], stop="tool_use"),
                self.result([dict(type="text", text="{}")], id="next"),
            ],
            True,
        )
        self.assertEqual(
            (r["answer"], r["usage"]["totalTokens"], len(r["probes"])), ("{}", 322, 1)
        )
        self.assertEqual(
            self.simulate([self.result([call], stop="tool_use")])["status"],
            "protocol_error",
        )

    def test_reject_excess(self):
        calls = [
            dict(
                type="tool_use",
                name="test_candidate",
                input={"candidate_json": "{}"},
                id=str(k),
            )
            for k in range(7)
        ]
        rec = self.simulate([self.result(calls, stop="tool_use")], True)
        self.assertEqual(rec["status"], "excess_calls")
        self.assertLessEqual(len(rec["probes"]), 6)

    def test_env(self):
        import readiness

        with patch.dict(
            "os.environ", {"ANTHROPIC_AUTH_TOKEN": "non-official"}, clear=True
        ):
            self.assertIsNone(readiness.credential("opus"))
            self.assertIsNone(readiness.credential("glm54"))


if __name__ == "__main__":
    unittest.main()
