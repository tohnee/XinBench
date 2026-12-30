"""Rebuild the public Max leaderboards without data access, tools or model requests."""
from pathlib import Path
import csv
import io
import json
import sys

OUT = Path(__file__).resolve().parents[1] / "output" / "XinBench-4.0"
NAMES = {
    "astra": "GPT-6.3 Astra", "glm54": "GLM-5.4", "deepseek": "DeepSeek V4.1 Flash",
    "kimi": "Kimi K3.1 Pro", "opus": "Claude Opus 5.6", "fable": "Claude Fable 5.2",
}
MODES = {"closed": "闭卷", "agent": "受限 Agent"}


def format_cell(r):
    if r["decided"] == 0:
        return "—"
    label = f"{r['points']:g}/{r['decided']}"
    if r["percent"] is not None:
        label += f" · {r['percent']:.2f}%"
    return label


def generate():
    summary = json.loads((OUT / "summary.json").read_bytes())
    rows = {(t["model"], t["mode"]): t for t in summary["table"]}
    if len(rows) != 12:
        raise ValueError("missing model or mode")
    md = [
        "# XinBench 4.0 · 六模型 Max 排行榜", "",
        "记录时间 " + summary["at"] + "。按预设顺序展示，六个模型尚未全部完成双模式。"
        "每格为得分 / 已定题数，仅完整覆盖时展示百分比。缺测用 — 表示。", "",
        "主集 25 题由 11 道存储原题和 14 道新增工程题构成。2 道事后追加压力题独立报告。"
        "同一输入对应两套判分器时各占半分，缺任一判决则整题待定。", "",
        "[CSV 汇总](leaderboard.csv) · [逐题实测与方法](实测报告.md) · [逐版本原判](原判分项.md) · "
        "[Astra 明细](astra-max.csv) · [配对数据](paired.csv) · [待定清单](缺测核对.md)", "",
    ]
    dst = io.StringIO(newline="")
    writer = csv.writer(dst)
    cols = ["main", "original", "new", "control", "physical", "empirical", "stress"]
    writer.writerow(["model", "mode", "effort"] +
                    [f"{group}_{key}" for group in cols for key in ("points","decided","n","percent")] +
                    ["main_pending", "main_reused", "main_probes"])
    for mode, title in MODES.items():
        md.extend([f"## {title}榜", "",
                   "| 模型 | 主集 25 | 原题 11 | 工程 14 | 控制器 6 | 版图 2 | 实测 6 | 压力 2 | 主集待定 |",
                   "|---|---:|---:|---:|---:|---:|---:|---:|---:|"])
        for model, name in NAMES.items():
            t = rows[model, mode]
            values = {**t["groups"], "main": t["main"], "new": t["new"]}
            pending = t["main"]["n"] - t["main"]["decided"]
            md.append("| " + " | ".join([name] + [format_cell(values[k]) for k in cols] + [str(pending)]) + " |")
            flat = []
            for k in cols:
                a = values[k]
                flat.extend([a["points"] if a["decided"] else "", a["decided"], a["n"], a["percent"]])
            writer.writerow([name, mode, "max"] + flat + [pending, t["reuse"], t["probes"]])
        md.extend(["", f"[{title}逐题明细]({mode}.csv)", ""])
    md.extend([
        "## 首轮、补测与模式差异", "",
        "- Astra 闭卷首轮缺少一份异步 FIFO 答卷。单独计入已留存的补测失败后，累计得分为 21/25（84.00%）。补测不回填首轮。",
        "- 24 道共同定分题上，闭卷 21 分，Agent 19 分。22 题持平，2 题下降。差异来自外存 AXI FIFO 超预算与 DRAM 时序表征留出未通过。",
        "- 外存 AXI FIFO 的终稿离线功能原判通过，但 439,112 token 超出 196,608 的计分上限，正式成绩计零。详见[原判摘要](overbudget_diagnostic.json)。",
        "- GLM 和 DeepSeek 只有部分历史 Max 原题答卷。Kimi 旧 R2 协议去重成绩 4/5，单列历史诊断。两款 Claude 在本轮没有可计成绩。",
        "- 六模型共 324 个位置，主集已判 58/300，压力组已判 4/24。其余 246 个未发送，16 个已隔离。各模型覆盖不齐，不能按局部命中率比较能力。", "",
        "[完整协议与适用范围](../../XinBench4/README.md) · [新增工程题分析](新增工程题分析.md)", ""])
    # A diagnostic never overwrites a missing or over-budget official result.
    evidence = json.loads((OUT / "evidence.json").read_bytes())
    astra = {(r["id"], r["mode"]):r for r in evidence if r["model"] == "astra"}
    diag = {r["receipt"]:r["result"]["pass"] for r in
            json.loads((OUT / "overbudget_diagnostic.json").read_bytes())}
    paired = io.StringIO(newline="")
    data = csv.writer(paired)
    data.writerow(["cohort","id","title","suite","closed_status","closed_first","closed_supplement",
                   "agent_status","agent_first","agent_budget_diagnostic_only",
                   "delta_on_common","agent_probes","closed_tokens","agent_tokens"])
    def numeric(v):
        return int(v) if isinstance(v, bool) else v
    for (task, mode), a in astra.items():
        if mode != "closed":
            continue
        b = astra[task, "agent"]
        x, y = a["score"], b["score"]
        delta = y - x if x is not None and y is not None else None
        data.writerow(["stress" if a["suite"] == "stress" else "main",task,a["title"],a["suite"],
                       a["status"],numeric(x),a["supplement"],b["status"],numeric(y),
                       numeric(diag.get(b["receipt"])),delta,b["probes"],a["tokens"],b["tokens"]])
    return {"astra-max.csv":paired.getvalue().encode("utf-8-sig"),
            "leaderboard.csv":dst.getvalue().encode("utf-8-sig"),
            "排行榜.md":("\n".join(md)).encode("utf-8")}


if __name__ == "__main__":
    if sys.argv[1:] not in ([], ["--write"]):
        raise SystemExit("usage: leaderboard4.py [--write]")
    for name, data in generate().items():
        target = OUT / name
        if "--write" in sys.argv:
            target.write_bytes(data)
        if target.read_bytes() != data:
            raise ValueError("leaderboard mismatch " + name)
        print(name, "OK")
