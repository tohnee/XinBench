"""Non-generation preflight. Describes available transports without exporting credentials."""

import os, sys, subprocess, json, requests
from pathlib import Path
import protocol as p


def credential(v):
    if v == "glm54":
        if os.environ.get("XINBENCH_GLM_KEY"):
            return os.environ["XINBENCH_GLM_KEY"].strip()
        if os.environ.get("XINBENCH_GLM_KEY_FILE"):
            f = Path(os.environ["XINBENCH_GLM_KEY_FILE"]).expanduser()
            if f.is_file() and not f.is_symlink() and not f.stat().st_mode & 0o077:
                return f.read_text().strip()
        # Previous local key returned 401. Never select it automatically.
        return None
    if v in ("opus", "fable"):
        return os.environ.get("ANTHROPIC_API_KEY")
    if v == "deepseek":
        return os.environ.get("DEEPSEEK_API_KEY")


def get(v):
    if v == "astra":
        import native

        a = native.quota()
        return {
            "status": "ready"
            if a.get("model") == p.MODELS[v]
            and a.get("ordinary") is True
            and "max" in a["efforts"]
            else "blocked",
            "model": a.get("model"),
            "cli": a.get("cli"),
            "efforts": a.get("efforts"),
        }
    if v == "kimi":
        base = p.ROOT / "dram-bench"
        env = {
            n: os.environ[n]
            for n in ("HOME", "USER", "PATH", "LANG", "TMPDIR")
            if n in os.environ
        }
        env.update(PYTHONDONTWRITEBYTECODE="1", PYTHONPATH=str(base / "tools"))
        cmd = [
            str(base / ".venv/bin/python"),
            "-c",
            "import json;from external_run.quota import usage;print(json.dumps(usage()))",
        ]
        q = json.loads(
            subprocess.check_output(
                cmd, cwd=base, env=env, timeout=50, stderr=subprocess.DEVNULL
            )
        )
        ok = (
            "5h" in q and "monthly" in q and all(z["percent"] < 100 for z in q.values())
        )
        return dict(status="ready" if ok else "quota", windows=q)
    key = credential(v)
    if not key:
        return dict(status="prior_key_401" if v == "glm54" else "no_official_key")
    if v == "deepseek":
        with requests.Session() as s:
            s.trust_env = False
            a = s.get(
                "https://api.deepseek.com/user/balance",
                headers={"Authorization": "Bearer " + key},
                allow_redirects=False,
                timeout=15,
            )
            if a.status_code != 200:
                return dict(status="http_" + str(a.status_code))
            d = a.json()
            return dict(
                status="ready"
                if d.get("is_available") is True
                and any(float(r["total_balance"]) > 0 for r in d["balance_infos"])
                else "no_balance"
            )
    return dict(status="credential_present")


def check(v):
    try:
        r = get(v)
    except Exception as e:
        r = dict(status="preflight_failed", error=type(e).__name__)
    return dict(r, at=p.now(), model=p.MODELS[v])


if __name__ == "__main__":
    import concurrent.futures

    with concurrent.futures.ThreadPoolExecutor(4) as pool:
        results = dict(zip(p.MODELS, pool.map(check, p.MODELS)))
    p.put(p.OUT / "availability.json", results)
    print(p.pack(results))
