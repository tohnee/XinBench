"""Offline by default. Explicit dispatch only. Durable, mode-specific write-ahead claims."""

from pathlib import Path
import sys, os, time, tempfile, argparse, concurrent.futures, requests, re, fcntl
import native
import protocol as p
from protocol import (
    HERE,
    ROOT,
    PRIV,
    RUN,
    MODELS,
    BASE,
    STYLE,
    TOOL,
    SUITES,
    MODES,
    read,
    put,
    pack,
    now,
    sha,
)


from readiness import credential, check as preflight


def guard_spend():
    # Retain the existing cumulative limit from Chip-Max, including uncertain deliveries.
    import subprocess

    db = ROOT / "dram-bench"
    cmd = "from chipmax.run import spent,HOME,R2,p;print(spent(HOME/'deepseek')+spent(R2/'deepseek')+p.cost(p.BASE/'deepseek'))"
    used = int(
        subprocess.check_output(
            [str(db / ".venv/bin/python"), "-c", cmd],
            cwd=db,
            env={
                "PATH": os.environ["PATH"],
                "HOME": str(Path.home()),
                "PYTHONPATH": "tools",
                "PYTHONDONTWRITEBYTECODE": "1",
            },
            timeout=60,
        )
    )
    if used < 263920156:
        raise ValueError("missing lower bound")
    reserve = 196608 * 8
    for d in (RUN / "deepseek").glob("*/*"):
        f = d / "receipt.json"
        if not f.exists() or read(f)["status"] not in ["complete", "invalid_output"]:
            used += reserve
        else:
            usage = read(f)["usage"]
            used += 2 * usage["totalTokens"] + 6 * usage["outputTokens"]
    if used + reserve > 400_000_000:
        raise ValueError("DeepSeek budget hold")
    return used + reserve


def api(v, msg, probe, r, log, key, system):
    ds = v == "deepseek"
    mode = r["mode"]
    url = (
        "https://api.deepseek.com/v1/chat/completions"
        if ds
        else "https://open.bigmodel.cn/api/anthropic/v1/messages"
        if v == "glm54"
        else "https://api.anthropic.com/v1/messages"
    )
    headers = {"Content-Type": "application/json"}
    if not ds:
        headers["anthropic-version"] = "2023-06-01"
    if v in ["opus", "fable"]:
        headers["x-api-key"] = key
    else:
        headers["Authorization"] = "Bearer " + key
    msgs = [{"role": "user", "content": msg}]
    tool = dict(
        name=TOOL["name"],
        description=TOOL["description"],
        input_schema=TOOL["inputSchema"],
    )
    body = dict(model=MODELS[v], messages=msgs, max_tokens=65536, stream=False)
    if ds:
        msgs.insert(0, {"role": "system", "content": system})
        body.update(
            model="deepseek-flash", thinking={"type": "enabled"}, reasoning_effort="max"
        )
        tool = {
            "type": "function",
            "function": {
                "name": TOOL["name"],
                "description": TOOL["description"],
                "parameters": TOOL["inputSchema"],
            },
        }
    else:
        body.update(
            system=system,
            thinking={"type": "adaptive"},
            output_config={"effort": "max"},
        )
    if mode == "agent":
        body["tools"] = [tool]
    deadline = time.monotonic() + 1800
    used = out = 0
    with requests.Session() as c:
        c.trust_env = False
        c.mount("https://", requests.adapters.HTTPAdapter(max_retries=0))
        for step in range(7):
            body["max_tokens"] = min(65536 - out, 196608 - used)
            if body["max_tokens"] <= 0:
                r["status"] = "over_budget"
                return
            data = pack(body).encode()
            q = dict(started=now(), request=sha(data), step=step)
            r["calls"].append(q)
            r["status"] = "sent"
            log(r)
            left = deadline - time.monotonic()
            if left <= 0:
                raise TimeoutError()
            response = c.post(
                url,
                data=data,
                headers=headers,
                timeout=(10, left),
                allow_redirects=False,
            )
            q.update(
                http=response.status_code,
                response=sha(response.content),
                received=now(),
            )
            log(r)
            if response.status_code != 200:
                r["status"] = "http_" + str(response.status_code)
                try:
                    e = response.json().get("error", {})
                    code = str(e.get("code"))
                    if re.fullmatch("[0-9]{3,6}", code):
                        r["code"] = code
                    match = re.search(
                        r"20\d\d-\d\d-\d\d \d\d:\d\d:\d\d", str(e.get("message", ""))
                    )
                    if match:
                        r["reset"] = match[0]
                except Exception:
                    pass
                return
            a = response.json(object_pairs_hook=p.unique)
            if time.monotonic() > deadline:
                raise TimeoutError()
            echoed = a.get("reasoning_effort") or (a.get("output_config") or {}).get(
                "effort"
            )
            q.update(model=a["model"], effort_echo=echoed, session=sha(a["id"]))
            if (
                (not ds and a["model"].lower() != MODELS[v])
                or (
                    ds
                    and not re.fullmatch(
                        r"deepseek-(flash|v4\.1-flash(-\d+)?)", a["model"]
                    )
                )
                or echoed not in [None, "max"]
                or any(a.get(x) for x in ("fallback", "fallbacks", "fallback_model"))
            ):
                r["status"] = "identity_mismatch"
                return
            u = a["usage"]
            if ds:
                (turn,) = a["choices"]
                m = turn["message"]
                finish = turn["finish_reason"]
                n = u["total_tokens"]
                o = u["completion_tokens"]
                text = m.get("content") or ""
                calls = [
                    (
                        t["id"],
                        t["function"]["name"],
                        p.json.loads(t["function"]["arguments"]),
                    )
                    for t in m.get("tool_calls", [])
                ]
            else:
                if any((u.get("server_tool_use") or {}).values()):
                    raise ValueError("unapproved tool")
                o = u["output_tokens"]
                n = (
                    u["input_tokens"]
                    + o
                    + sum(
                        u.get(k, 0)
                        for k in [
                            "cache_read_input_tokens",
                            "cache_creation_input_tokens",
                        ]
                    )
                )
                finish = a["stop_reason"]
                content = a["content"]
                m = {"role": "assistant", "content": content}
                if not all(
                    t["type"] in ("thinking", "redacted_thinking", "tool_use", "text")
                    for t in content
                ):
                    raise ValueError("unexpected item")
                text = "".join(t["text"] for t in content if t["type"] == "text")
                calls = [
                    (t["id"], t["name"], t["input"])
                    for t in content
                    if t["type"] == "tool_use"
                ]
            if n <= 0 or o < 0 or n < o or key in text:
                raise ValueError("bad response")
            out += o
            used += n
            q.update(tokens=n, output=o, finish=finish)
            r["usage"] = dict(outputTokens=out, totalTokens=used)
            log(r)
            if out > 65536 or used > 196608:
                r["status"] = "over_budget"
                return
            if not calls:
                r.update(
                    answer=text,
                    answer_sha256=sha(text),
                    status="complete"
                    if finish in ["end_turn", "stop"]
                    else "invalid_output"
                    if finish in ["refusal", "length", "max_tokens", "content_filter"]
                    else "incomplete",
                )
                return
            if mode != "agent" or finish not in ["tool_use", "tool_calls"]:
                r["status"] = "protocol_error"
                return
            if len(calls) + len(r["probes"]) > 6:
                r["status"] = "excess_calls"
                return
            msgs.append(m)
            results = []
            for cid, name, args in calls:
                if name != "test_candidate":
                    raise ValueError("unexpected tool")
                candidate = args.get("candidate_json") if type(args) == dict else None
                result = probe(candidate)
                count = len(r["probes"]) + 1
                feedback = pack(dict(probe=count, remaining=6 - count, result=result))
                r["probes"].append(
                    dict(
                        index=count,
                        candidate=candidate,
                        result=result,
                        returned_sha256=sha(feedback),
                    )
                )
                log(r)
                if ds:
                    msgs.append(dict(role="tool", tool_call_id=cid, content=feedback))
                else:
                    results.append(
                        dict(type="tool_result", tool_use_id=cid, content=feedback)
                    )
            if not ds:
                msgs.append(dict(role="user", content=results))
            if v == "glm54" and step == 0 and calls and not results:
                raise ValueError("no results")
    r["status"] = "protocol_error"


def record_grade(d, r):
    if (d / "grade.json").exists():
        return
    if r.get("status") == "complete":
        if sha(r["answer"]) != r["answer_sha256"]:
            raise ValueError("answer drift")
        g = p.judge(r["suite"], r["id"], r["answer"])
    elif r.get("status") in ["invalid_output", "over_budget", "excess_calls"]:
        g = {"pass": False, "status": r["status"]}
    else:
        return
    if g["pass"] is None:
        put(d / "pending.json", g)
    else:
        put(
            d / "grade.json",
            dict(g, receipt=sha((d / "receipt.json").read_bytes()), graded=now()),
            True,
        )


def one(v, s, t, mode):
    h = sha(t["prompt"])
    d = p.folder(v, h, mode)
    i = t["id"]
    if v == "deepseek":
        guard_spend()
    r = p.claim(v, s, i, mode, h)
    if r is None:
        return "skip"

    def log(r):
        put(d / "state.json", r)

    def probe(text):
        z = p.judge(s, i, text, True)
        return {"pass": z.get("pass"), "feedback": str(z.get("feedback", ""))[:2000]}

    start = time.monotonic()
    try:
        if v == "astra":
            with (
                tempfile.TemporaryDirectory() as wd,
                native.Server(wd, time.monotonic() + 60) as a,
            ):
                if s == "original" and mode == "closed":
                    a.original_system = p.module(s).INSTRUCTION
                native.play(a, mode, t["prompt"], probe, r, log)
        else:
            sysmsg = (
                p.module(s).INSTRUCTION
                if s == "original" and mode == "closed"
                else BASE + " " + STYLE[mode]
            )
            if v == "kimi":
                from kimi_adapter import play

                play(t["prompt"], mode, probe, r, log, sysmsg)
            else:
                api(v, t["prompt"], probe, r, log, credential(v), sysmsg)
    except Exception as ex:
        r.update(status="held", reason=type(ex).__name__)
    r.update(finished=now(), seconds=round(time.monotonic() - start, 2))
    put(d / "receipt.json", r, True)
    print(
        now(),
        v,
        i,
        mode,
        r["status"],
        r.get("reason", ""),
        r.get("code", ""),
        r.get("reset", ""),
        "probes",
        len(r["probes"]),
        flush=True,
    )
    record_grade(d, r)
    return r["status"]


def main():
    os.umask(0o077)
    a = argparse.ArgumentParser()
    a.add_argument("model", choices=MODELS)
    a.add_argument("suites", nargs="+", choices=SUITES)
    a.add_argument("--mode", choices=["both", *MODES], default="both")
    a.add_argument("--jobs", type=int, default=1)
    a.add_argument("--dispatch", action="store_true")
    a.add_argument("--ids", nargs="+")
    f = a.parse_args()
    v = f.model
    if not 1 <= f.jobs <= dict(astra=4, glm54=1).get(v, 1):
        raise ValueError("concurrency")
    RUN.mkdir(exist_ok=True, parents=True)
    lock = (RUN / (v + ".lock")).open("a")
    fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    todo = []
    for s in f.suites:
        for t in p.available(s).values():
            if f.ids and t["id"] not in f.ids:
                continue
            for m in MODES if f.mode == "both" else [f.mode]:
                h = sha(t["prompt"])
                if p.old(v, h, m) is None and not p.folder(v, h, m).exists():
                    todo.append((v, s, t, m))
    print("unclaimed:", v, len(todo), flush=True)
    if not f.dispatch or not todo:
        return
    if (
        not (ROOT / "private-dram/chipmax-20261227").is_dir()
        or not (p.CHIP / "requests.csv").is_file()
    ):
        raise SystemExit(
            "no historical receipt index available to check for duplicate submissions"
        )
    if (HERE / "do_not_resend.json").exists():
        prior = read(HERE / "do_not_resend.json")["attempts"]
        if any(
            not (p.folder(k, h, m) / "ticket.json").is_file()
            for k, m, h in prior
            if k == v
        ):
            raise SystemExit("restore local ticket history first")
    gate = preflight(v)
    if gate["status"] not in ("ready", "credential_present"):
        sys.exit(gate["status"])
    if v == "kimi":
        import kimi_adapter
    if v in ("glm54", "opus", "fable", "deepseek") and not credential(v):
        sys.exit("official credential unavailable")
    queue = iter(todo)
    with concurrent.futures.ThreadPoolExecutor(max_workers=f.jobs) as pool:
        active = set()
        stop = False
        while True:
            while (
                len(active) < f.jobs
                and not stop
                and not (PRIV / ("PAUSE-" + v)).exists()
            ):
                item = next(queue, None)
                if item is None:
                    break
                active.add(pool.submit(one, *item))
            if not active:
                break
            finished, active = concurrent.futures.wait(
                active, return_when=concurrent.futures.FIRST_COMPLETED
            )
            for job in finished:
                if job.result() not in {
                    "skip",
                    "complete",
                    "invalid_output",
                    "over_budget",
                    "excess_calls",
                }:
                    stop = True


if __name__ == "__main__":
    main()
