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


def glm_scope(rows):
    closed = {r["id"]: r for r in rows if r["model"] == "glm54" and r["mode"] == "closed"}
    note = ["GLM-5.4 闭卷的 PHY-DRC 首次请求在认证阶段被拒绝，未生成答卷。"]
    if closed["PHY-DRC"]["receipt"] != "498bbe958a4156e5c2fe591d6d840c244c3a170d9aea7f9d0efbdc631326bb35":
        note.append("该题另获一次正式 Max 请求，旧拒绝记录单独留档。")
    legacy = [i for i in ('OR-1d1fdca47ebf', 'OR-4217c4776936', 'OR-5d50e324fea9') if closed[i]["source"] == "xin4"]
    if legacy:
        note.append(f"另有 {len(legacy)} 道旧协议题各获一次独立 Max 请求（{'、'.join(legacy)}）。")
    note.append("每题每种模式只保留一条本榜记录，旧协议尝试不计入本榜。"
                "[原发布版记录](https://github.com/tohnee/XinBench/blob/v4.0.0/output/XinBench-4.0/receipts.json)")
    return "".join(note)


def coverage_notes(evidence):
    main = [r for r in evidence if r["suite"] != "stress"]
    stress = [r for r in evidence if r["suite"] == "stress"]
    unsent = sum(r["status"] == "not_sent" for r in evidence)
    held = sum(r["score"] is None and r["status"] != "not_sent" for r in evidence)
    def decided(rows):
        return sum(r["score"] is not None for r in rows)
    if decided(evidence) + unsent + held != len(evidence):
        raise ValueError("pending counts")
    result = [
        f"- 六模型共 {len(evidence)} 个位置，主集已判 {decided(main)}/{len(main)}，"
        f"压力组已判 {decided(stress)}/{len(stress)}。未发送 {unsent} 个，隔离 {held} 个。",
        "- 主集按独立输入计分。不同模型的已判题目可能不同，不宜据局部命中率排名。",
        "- " + glm_scope(evidence),
    ]
    for model, name in NAMES.items():
        sub = [r for r in main if r["model"] == model]
        old = sum(r["source"] == "chipmax" and r["score"] is not None for r in sub)
        fresh = [r for r in sub if r["source"] == "xin4"]
        if old or fresh:
            result.append(f"- {name} 主集沿用 {old} 份已定分的历史闭卷答卷，"
                          f"4.0 另有 {len(fresh)} 份请求记录，其中 {decided(fresh)} 份已定分。")
        pairs = {(r["id"], r["mode"]): r["score"] for r in sub}
        common = [(x, pairs[i, "agent"]) for (i, mode), x in pairs.items()
                  if mode == "closed" and x is not None and pairs[i, "agent"] is not None]
        if common:
            result.append(f"- {name} 主集共同定分 {len(common)} 题，"
                          f"闭卷 {sum(x for x, y in common):g} 分，Agent {sum(y for x, y in common):g} 分。"
                          f"Agent 提升 {sum(y > x for x, y in common)} 题，"
                          f"下降 {sum(y < x for x, y in common)} 题，持平 {sum(y == x for x, y in common)} 题。")
    return result


def generate():
    summary = json.loads((OUT / "summary.json").read_bytes())
    rows = {(t["model"], t["mode"]): t for t in summary["table"]}
    if len(rows) != 12:
        raise ValueError("missing model or mode")
    evidence = json.loads((OUT / "evidence.json").read_bytes())
    md = [
        "# XinBench 4.0 · 六模型 Max 排行榜", "",
        "记录时间 " + summary["at"] + "。按预设顺序展示。"
        "每格为得分 / 已定题数，仅完整覆盖时展示百分比。缺测用 — 表示。", "",
        "主集 25 题由 11 道存储原题和 14 道新增工程题构成。2 道事后追加压力题独立报告。"
        "同一输入对应两套判分器时各占半分，缺任一判决则整题待定。", "",
        "[CSV 汇总](leaderboard.csv) · [逐题实测与方法](实测报告.md) · [逐版本原判](原判分项.md) · "
        "[GLM 同题分析](GLM实测.md) · [GLM 明细](glm-max.csv) · [Astra 明细](astra-max.csv) · [配对数据](paired.csv) · [待定清单](缺测核对.md)", "",
    ]
    dst = io.StringIO(newline="")
    writer = csv.writer(dst)
    cols = ["main", "original", "new", "control", "physical", "empirical", "stress"]
    writer.writerow(["model", "mode", "effort"] +
                    [f"{group}_{key}" for group in cols for key in ("points","decided","n","percent")] +
                    ["main_pending", "main_reused", "main_probes"])
    for mode, title in MODES.items():
        md.extend([f"## {title} 榜" if mode == "agent" else f"## {title}榜", "",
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
        md.extend(["", f"[{title} 逐题明细]({mode}.csv)", ""])
    md.extend([
        "## 首轮、补测与模式差异", "",
        "- Astra 闭卷首轮缺少一份异步 FIFO 答卷。单独计入已留存的补测失败后，累计得分为 21/25（84.00%）。补测不回填首轮。",
        "- Astra 的两处模式差异来自外存 AXI FIFO 超预算和 DRAM 时序表征留出未通过。",
        "- Astra 的外存 AXI FIFO 终稿离线功能原判通过，累计用量 439,112 token 超过 196,608 的计分上限，"
        "正式成绩计零。详见[原判摘要](overbudget_diagnostic.json)。",
        "- Kimi 旧 R2 协议去重成绩 4/5，单列历史诊断。首轮缺测、超时和隔离均不作答错处理。", "",
        "## 覆盖与配对", "",
        *coverage_notes(evidence), "",
        "[完整协议与适用范围](../../XinBench4/README.md) · [新增工程题分析](新增工程题分析.md)", ""])
    # A diagnostic never overwrites a missing or over-budget official result.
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
    glm = {(r["id"],r["mode"]):r for r in evidence if r["model"] == "glm54"}
    g = io.StringIO(newline="")
    gw = csv.writer(g)
    gw.writerow(["cohort","id","title","suite","closed","agent","delta","closed_status",
                 "agent_status","agent_probes","closed_tokens","agent_tokens"])
    for (task,mode), a in glm.items():
        if mode != "closed":
            continue
        b = glm[task,"agent"]
        x, y = numeric(a["score"]), numeric(b["score"])
        gw.writerow(["stress" if a["suite"] == "stress" else "main",task,a["title"],a["suite"],
                     x,y,None if x is None or y is None else y-x,a["status"],b["status"],
                     b["probes"],a["tokens"],b["tokens"]])
    return {"glm-max.csv":g.getvalue().encode("utf-8-sig"),
            "astra-max.csv":paired.getvalue().encode("utf-8-sig"),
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
