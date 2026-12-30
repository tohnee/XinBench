"""Post-run analysis only. No calls to model providers and no feedback to candidates."""

from protocol import HERE, OUT, RUN, read, sha, put, pack, now, MODES
from report import NAMES, MD, save_csv, need
from extensions import empirical as em
from pathlib import Path
import csv, statistics


def audit():
    cols = {
        "LAT": ["tRCD 图样损失", "tRP 图样损失"],
        "VOLT": ["绝对误差均值", "低估均方根"],
        "VTS": ["绝对误差均值", "绝对误差 P95"],
        "MESS": ["低中负载均值", "低中负载 P95", "拥塞段均值", "拥塞段 P95"],
        "ETCH": ["绝对误差均值", "绝对误差 P95"],
        "FIELD": [
            "1% 复检下放行告警率",
            "5% 复检下放行告警率",
            "5% 复检下至少提前七天告警漏检率",
        ],
    }
    limit = (em.PRIVATE / "limits.json").read_bytes()
    data = read(OUT / "evidence.json")
    metrics = []
    for r in data:
        if r["suite"] != "empirical" or r["score"] is None:
            continue
        name = r["id"][4:]
        f = RUN / r["model"] / r["mode"] / r["prompt"] / "receipt.json"
        need(sha(f.read_bytes()) == r["receipt"])
        card = read(em.HERE / "cards.json")[name]
        need(sha(limit) == card["limit_file_sha256"])
        try:
            w = em.parse(name, read(f)["answer"])
        except (TypeError, ValueError, KeyError, OverflowError):
            need(not r["score"])
            continue
        decisions = []
        for tag in ["cal", "eval"]:
            cap = (
                card["max"] if tag == "cal" else read(em.PRIVATE / "limits.json")[name]
            )
            results = em.score(name, w, em.load(name, tag))
            flags = [a <= b + 1e-12 for a, b in zip(results, cap, strict=True)]
            decisions.extend(flags)
            metrics.append(
                dict(
                    model=r["model"],
                    mode=r["mode"],
                    id=r["id"],
                    partition=tag,
                    accepted=all(flags),
                    missed="、".join(
                        d for d, t in zip(cols[name], flags, strict=True) if not t
                    ),
                )
            )
        need(all(decisions) == r["score"])
    save_csv(OUT / "measurement_checks.csv", metrics)
    details = list(csv.DictReader((OUT / "diagnostics.csv").open(encoding="utf-8-sig")))
    primary = [
        r
        for r in data
        if r["model"] == "astra" and r["suite"] in ["control", "physical", "empirical"]
    ]
    a = [
        x
        for x in details
        if x["model"] == "astra"
        and x["id"].startswith(("EMP-", "CTL-", "PHY-"))
        and x["mode"] == "agent"
    ]
    need(
        len(primary) == 28
        and all(t["score"] is not None for t in primary)
        and len(a) == 14
    )
    lines = [
        "# Astra Max 的 14 道新增工程题",
        "",
        f"本机核对时间 {now()}。同一批题面，两种模式各有 14 份终稿。控制器、版图和实测策略分别占 6、2 和 6 题。",
        "",
        "| 模式 | 得分 | 公开试验 | 总 token | 输出 token | 单题耗时中位数 |",
        "|---|---:|---:|---:|---:|---:|",
    ]
    for m in MODES:
        chosen = [x for x in primary if x["mode"] == m]
        lines.append(
            f"| {MD[m]} | {sum(r['score'] for r in chosen)}/14 | {sum(r['probes'] for r in chosen)} | {sum(r['tokens'] for r in chosen):,} | {sum(r['output_tokens'] for r in chosen):,} | {statistics.median(r['seconds'] for r in chosen):.1f} 秒 |"
        )
    lines += [
        "",
        "总 token 沿用客户端累计值，包含缓存输入。输出 token 按回执统计。并发任务的单题用时包含公开试验和服务等待，不含事后的离线终验。不能把 token 换算成真实账单。",
        "",
        "## 从首次试验到最终提交",
        "",
        "Agent 首案取第一份实际公开试验提交，离线送入相同终验判分器。仅为事后诊断，未向模型反馈任何留出结果。",
        "",
        "| 任务 | 闭卷终验 | Agent 首案终验 | Agent 终稿校准 | Agent 终稿终验 | 试验次数 |",
        "|---|---:|---:|---:|---:|---:|",
    ]
    for r in primary:
        if r["mode"] != "closed":
            continue
        d = next(x for x in a if x["id"] == r["id"])
        lines.append(
            f"| {r['title']} | {int(r['score'])} | {d['first_terminal'] or '—'} | {d['final_public']} | {d['final_terminal']} | {d['probes']} |"
        )
    lines += [
        "",
        "## 未达标的实测维度",
        "",
        "只列出未达标的维度。未披露私有校准样本、留出阈值、预测系数或逐设备信息。",
        "",
        "| 任务 | 模式 | 阶段 | 未达标维度 |",
        "|---|---|---|---|",
    ]
    for row in metrics:
        if row["model"] == "astra" and row["missed"]:
            lines.append(
                f"| {row['id']} | {MD[row['mode']]} | {'校准' if row['partition'] == 'cal' else '留出'} | {row['missed']} |"
            )
    lines += [
        "",
        "## 可支持的结论",
        "",
        "- 在控制器和物理设计这 8 题上，两种模式均满分。现有结果不能证明这部分已解决强模型饱和。",
        "- 在实测数据上，Agent 修正了电压保持和长时间保持外推的首案。时序表征和现场预警虽达到公开校准要求，留出仍未通过。这说明公开反馈与跨厂商、跨设备的泛化需要分开观察。",
        "- DDR4 现场预警的留出 7,175 个对象中，5% 复检容量下的放行告警率和长提前期漏检率均未达标。原始标签是后续登记告警，不能据此推算器件物理失效率。",
        "- 两种模式只在时序表征一题上有最终通过差异。单模型、单轮、14 题的观察不足以证明模式间稳定差异。",
        "",
        "[首次试验与终稿](diagnostics.csv) · [实测验收维度](measurement_checks.csv) · [配对表](paired.csv)",
    ]
    (OUT / "新增工程题分析.md").write_text("\n".join(lines) + "\n")


if __name__ == "__main__":
    audit()
