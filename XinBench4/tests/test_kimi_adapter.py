"""Synthetic fixtures only. No remote service, credentials or live CLI."""

import copy
import importlib.util
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

spec = importlib.util.spec_from_file_location(
    "xbkimi", Path(__file__).resolve().parents[1] / "kimi_adapter.py"
)
k = importlib.util.module_from_spec(spec)
spec.loader.exec_module(k)


def events(text="answer", system="test", msg="item"):
    u = dict(inputOther=2, inputCacheRead=8, inputCacheCreation=4, output=3)

    def ev(t, **kw):
        return dict(type=t, **kw)

    def loop(t, **kw):
        return ev("context.append_loop_event", event=ev(t, **kw))

    return [
        ev(
            "profile.bind",
            modelAlias=k.MODEL,
            profileName="hardware-examinee",
            thinkingEffort="max",
            systemPrompt=system,
            activeToolNames=[],
            agentsMdPaths=[],
        ),
        ev("turn.prompt", input=[dict(type="text", text=msg)]),
        ev(
            "turn.ended",
            reason="completed",
            replyModel={"model": "k3.1-pro"},
            requestId="one",
            modelSteps=[dict(step=1, model="k3.1-pro")],
        ),
        ev("prompt.completed", reason="completed"),
        loop("step.begin"),
        loop("content.part", part=dict(type="text", text=text)),
        loop("step.end", finishReason="end_turn", usage=u),
        ev("usage.record", model=k.MODEL, usage=u),
    ]


def claim(mode):
    return dict(
        mode=mode,
        model="kimi",
        effort="max",
        status="claimed",
        prompt=k._sha("item"),
        calls=[],
        probes=[],
    )


class Adapter(unittest.TestCase):
    def test_wire(self):
        got = k._receipt(events(), "item", "test", "answer")
        self.assertEqual(
            (got["tokens"], got["output"], got["bound_effort"]), (17, 3, "max")
        )

    def test_reject_wrong_profiles(self):
        for key, bad in [
            ("thinkingEffort", "high"),
            ("modelAlias", "another"),
            ("activeToolNames", ["shell"]),
            ("agentsMdPaths", ["README"]),
            ("systemPrompt", "bad"),
        ]:
            data = events()
            data[0][key] = bad
            with self.assertRaises(ValueError):
                k._receipt(data, "item", "test", "answer")

    def test_no_retry_or_fallback(self):
        for event in [
            dict(type="tool.call"),
            dict(type="turn.retry"),
            events()[2],
            events()[7],
        ]:
            with self.assertRaises(ValueError):
                k._receipt(events() + [event], "item", "test", "answer")

    def test_cli_mock(self):
        sid = "session_" + "a" * 36
        body = "\n".join(
            map(
                k._pack,
                [
                    dict(type="session.resume_hint", session_id=sid),
                    dict(role="assistant", content="answer"),
                ],
            )
        ).encode()
        with (
            tempfile.TemporaryDirectory() as folder,
            patch.object(k, "SESSIONS", Path(folder)),
            patch.object(k.subprocess, "Popen") as popen,
        ):
            wire = Path(folder) / "wd_1" / sid / "agents/main/wire.jsonl"
            wire.parent.mkdir(parents=True)
            wire.write_text("\n".join(map(k._pack, events())))
            popen.return_value.returncode = 0
            popen.return_value.communicate.return_value = (body, b"")
            q = {}
            self.assertEqual(k._invoke("item", "test", float("inf"), q), "answer")
            self.assertEqual(q["bound_effort"], "max")
            self.assertEqual(popen.call_count, 1)
            env = popen.call_args.kwargs["env"]
            self.assertEqual(env["KIMI_LOOP_MAX_ATTEMPTS_PER_STEP"], "1")
            self.assertTrue(
                set(env)
                <= set(k.FLAGS) | {"HOME", "PATH", "USER", "TMPDIR", "LANG", "NO_PROXY"}
            )
            self.assertIn("tools: []", k.PROFILE)

    def simulate(self, mode, outputs, output=3, duplicate=False):
        rec = claim(mode)
        logs = []
        inputs = []
        probed = []

        def invoke(text, system, deadline, q):
            i = len(inputs)
            inputs.append(text)
            self.assertEqual(logs[-1]["calls"][-1]["step"], i)
            self.assertEqual(logs[-1]["status"], "sent")
            q.update(
                session="same" if duplicate else f"s{i}",
                request_id_hash=f"h{i}",
                tokens=output + 14,
                output=output,
            )
            if isinstance(outputs[i], BaseException):
                raise outputs[i]
            return outputs[i]

        def test(a):
            probed.append(a)
            return {"pass": False, "feedback": "public verdict", "private": "secret"}

        with patch.object(k, "_invoke", side_effect=invoke):
            k.play(
                "item", mode, test, rec, lambda r: logs.append(copy.deepcopy(r)), "test"
            )
        self.assertEqual(len(probed), len(rec["probes"]))
        self.assertEqual(rec, logs[-1])
        return rec, inputs

    tool = '{"tool":"test_candidate","candidate_json":"abc"}'

    def test_closed(self):
        r, ins = self.simulate("closed", ["done"])
        self.assertEqual(
            (r["status"], r["answer"], ins), ("complete", "done", ["item"])
        )
        with self.assertRaises(ValueError):
            k.play("item", "closed", None, r, None, "test")

    def test_closed_reject_tool(self):
        r, _ = self.simulate("closed", [self.tool])
        self.assertEqual((r["status"], r["probes"]), ("protocol_error", []))

    def test_agent(self):
        r, ins = self.simulate("agent", [self.tool, "done"])
        self.assertEqual((r["status"], r["answer"]), ("complete", "done"))
        self.assertTrue(r["external_tool_protocol"])
        self.assertIn("public verdict", ins[1])
        self.assertNotIn("secret", ins[1])
        self.assertEqual(r["usage"], dict(totalTokens=34, outputTokens=6))

    def test_max_calls(self):
        r, ins = self.simulate("agent", [self.tool] * 7)
        self.assertEqual(
            (r["status"], len(r["probes"]), len(set(ins))), ("excess_calls", 6, 7)
        )

    def test_held_on_transport(self):
        r, ins = self.simulate("agent", [TimeoutError()])
        self.assertEqual((r["status"], len(ins)), ("held", 1))

    def test_no_dup_session(self):
        r, _ = self.simulate("agent", [self.tool, "done"], duplicate=True)
        self.assertEqual(r["status"], "held")

    def test_over_budget(self):
        r, _ = self.simulate("agent", [self.tool, "done"], output=33000)
        self.assertEqual(r["status"], "over_budget")

    def test_other_tools(self):
        for raw in (
            '{"tool":"shell","candidate_json":"x"}',
            '{"tool":"test_candidate","candidate_json":"x","extra":1}',
            '{"tool":"test_candidate","tool":"shell"}',
        ):
            r, _ = self.simulate("agent", [raw])
            self.assertEqual((r["status"], r["probes"]), ("held", []))


if __name__ == "__main__":
    unittest.main()
