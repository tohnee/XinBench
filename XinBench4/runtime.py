"""Use the local ChatGPT subscription via native Codex, no API key or web."""

from pathlib import Path
import tempfile, os, shutil, json, subprocess, selectors, time
from datetime import datetime, timezone

MODEL = "gpt-6.3-astra"


def now():
    return datetime.now(timezone.utc).isoformat()


def cli():
    candidates = [
        os.environ.get("XIN_CODEX"),
        Path.home()
        / ".local/lib/node_modules/@openai/codex/node_modules/@openai/codex-darwin-arm64/vendor/aarch64-apple-darwin/bin/codex",
        os.environ.get("CODEX_APP_RUNTIME_CLI_PATH"),
        shutil.which("codex"),
    ]
    return str(next(p for p in candidates if p and Path(p).is_file()))


def env():
    return {
        k: v
        for k, v in os.environ.items()
        if k
        in (
            "HOME",
            "PATH",
            "USER",
            "LANG",
            "TMPDIR",
            "HTTPS_PROXY",
            "https_proxy",
            "HTTP_PROXY",
            "http_proxy",
            "SSL_CERT_FILE",
            "NO_PROXY",
            "no_proxy",
        )
    }


def quota():
    with tempfile.TemporaryDirectory() as path:
        p = subprocess.Popen(
            [cli(), "app-server"],
            cwd=path,
            env=env(),
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
        )
        with selectors.DefaultSelector() as poll:
            poll.register(p.stdout, selectors.EVENT_READ)
            try:
                rr = {}
                buf = b""
                for msg in [
                    {
                        "id": 1,
                        "method": "initialize",
                        "params": {
                            "clientInfo": {
                                "name": "xinbench",
                                "title": "XinBench",
                                "version": "1.0.0",
                            },
                            "capabilities": {"experimentalApi": True},
                        },
                    },
                    {"method": "initialized", "params": {}},
                    {"id": 2, "method": "account/rateLimits/read", "params": {}},
                    {"id": 3, "method": "model/list", "params": {}},
                ]:
                    p.stdin.write(json.dumps(msg).encode() + b"\n")
                    p.stdin.flush()
                    stop = time.monotonic() + 45
                    while "id" in msg and msg["id"] not in rr:
                        if time.monotonic() > stop:
                            raise TimeoutError()
                        if b"\n" not in buf:
                            if not poll.select(timeout=35):
                                raise TimeoutError()
                            piece = os.read(p.stdout.fileno(), 65536)
                            if not piece:
                                raise IOError()
                            buf += piece
                            continue
                        line, buf = buf.split(b"\n", 1)
                        d = json.loads(line)
                        if "id" in d:
                            rr[d["id"]] = d
                q = rr[2].get("result", {})
                lim = q.get("rateLimits", {})
                m = next(
                    (
                        x
                        for x in rr[3].get("result", {}).get("data", [])
                        if x.get("id") == MODEL
                    ),
                    {},
                )
                return {
                    "at": now(),
                    "cli": subprocess.check_output(
                        [cli(), "--version"], text=True
                    ).strip(),
                    "model": m.get("id"),
                    "efforts": [
                        x["reasoningEffort"]
                        for x in m.get("supportedReasoningEfforts", [])
                    ],
                    "ordinary": q.get("ordinaryUsageAllowed"),
                    "plan": lim.get("planType"),
                    "primary": lim.get("primary"),
                    "secondary": lim.get("secondary"),
                    "error_code": rr[2].get("error", {}).get("code"),
                }
            finally:
                p.terminate()
                try:
                    p.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    p.kill()
                    p.wait()


if __name__ == "__main__":
    print(json.dumps(quota()))
