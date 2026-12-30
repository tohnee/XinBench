"""Report original task availability and separate local ICLayout replay scores."""
from pathlib import Path
import csv
import hashlib
import json
import re

BASE = Path(__file__).resolve().parent


def describe(v):
    detail = v.get("detail", "")
    if v["status"] == "timeout":
        n = re.search(r"timed out after (\d+) seconds", detail)
        phase = (
            "OpenROAD" if "openroad" in detail else
            "仿真编译" if "sim_101.out" in detail or "verilator" in detail else
            "Yosys" if "yosys" in detail else "运行"
        )
        return phase + (" " + n[1] + " 秒" if n else "") + "超时"
    if v["status"] == "verdict":
        if v.get("passed"):
            return "通过"
        return {"behavior": "行为", "functional": "功能", "physical": "物理"}.get(
            v.get("stage"), "测试") + "阶段被拒"
    return v["status"]


def make_row(row):
    k = row["id"]
    path = BASE / "controls" / (k + ".json")
    reason = row["blocked"]
    state = "可判" if row["ready"] else "待判"
    evidence = []
    if path.exists():
        c = json.loads(path.read_text())
        if c["ok"] != row["ready"] or c["prompt_sha256"] != row["prompt_sha256"]:
            raise ValueError("rebuild dispatch.jsonl before exporting " + k)
        evidence.append(path.relative_to(BASE).as_posix())
        if k.startswith("case_"):
            controls = {v["mode"]: describe(v) for v in c["controls"]}
            reason = "初始工程" + controls.get("starter", "未完成") + "，参考解" + controls.get("oracle", "未完成")
            linux = BASE / "linux" / (k + ".json")
            if linux.exists():
                evidence.append(linux.relative_to(BASE).as_posix())
                if "TimeoutExpired" in json.loads(linux.read_text())["blocker"]:
                    reason += "。另一次 Linux OpenROAD 传输和执行总超时 580 秒"
        elif k.endswith(("fd_0017", "fd_0021")) and c["ok"]:
            reason = "原版 BLEU-2 与 ROUGE-2 均须严格大于 0.40，参考自比和两项负对照符合预期"
        elif c["ok"]:
            reason = "原版 Harbor 两项负对照被拒，原始数据未提供非空参考 RTL"
    elif row.get("kind") == "commercial":
        reason = "缺 Xcelium xrun 和商业仿真环境"
    elif k.startswith("freepdk45."):
        top = k.rsplit(".",1)[-1]
        rel = f"../layout/post/{top}/summary.json"
        s = json.loads((BASE / rel).read_text())
        expected = {"artifact","geometry","drc","lvs","parasitics","nominal"}
        location = BASE.parent / "results/00-layout" / k / "physical"
        if (s["id"] != k or s["case_sha256"] != row["input_files"]["case.toml"]
                or set(s["jobs"]) != expected or not s["source_exact_match"]
                or any(s["jobs"][job]["status"] != "passed" for job in expected)
                or s["score"]["components"]["G"] != 1 or s["score"]["maximum"] != 100
                or s["gds_sha256"] != hashlib.sha256((location / "layout.gds").read_bytes()).hexdigest()
                or s["validation_sha256"] != hashlib.sha256((location / "validation.json").read_bytes()).hexdigest()):
            raise ValueError("inconsistent layout record " + k)
        state = "官方交互未运行"
        evidence.append(rel)
        reason = (f"本机 JSON 转 GDSII，DRC、LVS、PEX 与标称后仿通过，"
                  f"原函数得分 {s['score']['value']:.6f}/100，独立报告")
    return [k, row["suite"], row["device"], row["label"], state,
            reason, " | ".join(evidence), row["prompt_sha256"], row["url"]]


if __name__ == "__main__":
    rows = [make_row(json.loads(r)) for r in (BASE / "dispatch.jsonl").read_text().splitlines()]
    with (BASE / "coverage.csv").open("w", encoding="utf-8-sig", newline="") as out:
        writer = csv.writer(out)
        writer.writerow(["题号", "基准", "对象", "任务", "原版判分", "对照结果或阻塞原因",
                         "对照文件", "题面SHA256", "原题"])
        writer.writerows(rows)
    print("rows", len(rows), "ready", sum(r[4] == "可判" for r in rows))
