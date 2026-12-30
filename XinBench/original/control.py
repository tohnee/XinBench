"""Run only the pinned human references and empty or starter controls in the original isolation."""

import sys, time, os, json, tempfile, traceback
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from bridge import BASE, DB, V, QA, SIL, RTL, card, make, source, export
from external_run.engine import native


def setup():
    root = V / "v20/isolated-tools"
    os.environ["PATH"] = os.pathsep.join(
        str(x)
        for x in [
            root / "external-run-bin",
            DB / ".venv/bin",
            root / "iverilog-v13/bin",
            root / "oss-cad-suite/bin",
            "/opt/homebrew/bin",
            "/usr/bin",
            "/bin",
            "/usr/sbin",
            "/sbin",
        ]
    )
    os.environ["SILICONBENCH_TOOLS"] = str(root / "external-abc")
    folder = Path("/private/tmp/xin-original")
    folder.mkdir(exist_ok=True)
    tempfile.tempdir = str(folder)
    os.chdir(DB)


def check(k):
    c = card(k)
    out = BASE / "controls" / (k + ".json")
    record = {
        "id": k,
        "prompt_sha256": make(k)["prompt_sha256"],
        "ok": False,
        "blocker": "not completed",
        "controls": [],
    }
    started = time.monotonic()
    try:
        modes = (
            ("identity", "empty", "wrong")
            if k in QA
            else ("starter", "oracle")
            if k in SIL
            else ("empty", "wrong")
        )
        for mode in modes:
            if k in QA:
                answer = (
                    c[2]["output"]["response"]
                    if mode == "identity"
                    else ""
                    if mode == "empty"
                    else "no matching tokens"
                )
            elif k in SIL:
                base = c[2] / (
                    "solution/gold" if mode == "oracle" else "environment/public"
                )
                answer = {
                    n: (base / n).read_text()
                    for n in source.public(c)["paths"]
                    if (base / n).is_file()
                }
            else:
                answer = {
                    "rtl/sdram_controller.sv": ""
                    if mode == "empty"
                    else "module sdram_controller; endmodule\n"
                }
            t = time.monotonic()
            r = native.evaluate(c, answer)
            r.update(
                mode=mode,
                answer_sha256=source.seal(answer),
                seconds=round(time.monotonic() - t, 3),
            )
            if "detail" in r:
                r["detail"] = r["detail"].replace(str(DB), "<upstream>")[-450:]
            record["controls"].append(r)
            print(
                k,
                mode,
                r["status"],
                r.get("passed"),
                r.get("detail", "")[-140:],
                flush=True,
            )
        record["ok"] = all(
            (r["status"] == "metric" and r["dual_pass"] == (r["mode"] == "identity"))
            if k in QA
            else (r["status"] == "verdict" and r["passed"] == (r["mode"] == "oracle"))
            for r in record["controls"]
        )
        record["blocker"] = (
            ""
            if record["ok"]
            else "Control mismatch. "
            + str(
                [
                    (r["mode"], r["status"], r.get("passed"), r.get("stage"))
                    for r in record["controls"]
                ]
            )
        )
    except Exception as e:
        record["blocker"] = str(type(e).__name__) + ": " + str(e)[:250]
        print(k, record["blocker"], flush=True)
        traceback.print_exc()
    record["seconds"] = round(time.monotonic() - started, 3)
    out.write_text(json.dumps(record, ensure_ascii=False, indent=2) + "\n")


if __name__ == "__main__":
    setup()
    args = sys.argv[1:]
    if args == ["qa"]:
        for k in sorted(QA):
            check(k)
    elif args == ["rtl"]:
        check(RTL)
    elif args == ["silicon"]:
        with ThreadPoolExecutor(max_workers=3) as ts:
            list(ts.map(check, sorted(SIL)))
    elif args == ["export"]:
        export()
    else:
        raise ValueError("expected qa, rtl, silicon or export")
