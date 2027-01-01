"""Matched, descriptive summaries on fixed item sets. No imputation."""

from collections import Counter

ARMS = ["astra_closed", "astra_agent", "glm54_closed", "glm54_agent"]
P0 = set("LD-475 LD-491 LD-446 AXI-DIAG HBM-SDC DEV-IV".split())


def cohorts(cards):
    ids = {t["id"] for t in cards}

    def group(*names):
        return {t["id"] for t in cards if t["suite"] in names}

    return {
        "主集": ids,
        "旧版锚题": group("anchor", "legacy"),
        "新增历史原题": group("original"),
        "新编工程题": ids - group("anchor", "legacy", "original"),
        "P0 已准入": ids & P0,
        "DRAM 器件和调度": {i for i in ids if i.startswith("D-")},
        "量产测试代理": {i for i in ids if i.startswith(("CP-", "FT-"))},
        "晶圆及工厂决策": {i for i in ids if i.startswith(("WFR-", "FAB-"))},
        "HBM 封装代理": {i for i in ids if i.startswith("PKG-")},
        "电路与竞赛衍生": {i for i in ids if i.startswith(("XB5-CKT", "EDA-"))},
    }


def paired_summary(cards, pairs, rows, stamp, emit, write):
    summary = []
    detail = []
    statuses = []
    for k, ids in cohorts(cards).items():
        m = [
            [r[a] for a in ARMS]
            for r in pairs
            if r["id"] in ids and all(r[a] != None for a in ARMS)
        ]
        n = len(m)
        summary.append(
            dict(
                cohort=k,
                items=len(ids),
                matched=n,
                all_full=sum(min(q) == 1 for q in m),
                all_zero=sum(max(q) == 0 for q in m),
                same_partial=sum(0 < max(q) == min(q) < 1 for q in m),
                divergent=sum(min(q) != max(q) for q in m),
                **{a: sum(q[i] for q in m) if m else None for i, a in enumerate(ARMS)},
            )
        )
        for i, j in ((0, 1), (2, 3), (0, 2), (1, 3)):
            l, r = ARMS[i], ARMS[j]
            both = [
                (x[l], x[r])
                for x in pairs
                if x["id"] in ids and x[l] != None and x[r] != None
            ]
            detail.append(
                dict(
                    cohort=k,
                    left=l,
                    right=r,
                    n=len(both),
                    left_points=sum(x for x, y in both) if both else None,
                    right_points=sum(y for x, y in both) if both else None,
                    improved=sum(x < y for x, y in both),
                    same=sum(x == y for x, y in both),
                    worse=sum(x > y for x, y in both),
                )
            )
    emit("diagnostics.csv", summary)
    emit("matched.csv", detail)
    for a in ARMS:
        b = [
            x for x in rows if x["model"] + "_" + x["mode"] == a and x["score"] != None
        ]
        s = Counter(x["status"] for x in b)
        statuses.append(
            dict(
                arm=a,
                decided=len(b),
                full=sum(q["score"] == 1 for q in b),
                partial=sum(0 < q["score"] < 1 for q in b),
                judge_zero=sum(
                    q["score"] == 0 and q["status"] in ("complete", "reused") for q in b
                ),
                budget_zero=s["over_budget"],
                format_zero=s["invalid_output"],
                call_zero=s["excess_calls"],
                tool_used=sum((q["probes"] or 0) > 0 for q in b),
                tool_unused=sum(q["mode"] == "agent" and q["probes"] == 0 for q in b),
                tool_unknown=sum(
                    q["mode"] == "agent" and q["probes"] == None for q in b
                ),
            )
        )
    emit("outcomes.csv", statuses)
    lines = [
        "# XinBench 5.0　模式差异与难度审计",
        "",
        stamp + "　·　分数按独立题面等权，配对时排除任一侧未决的题。",
        "",
        "## 四个条件共同定分的题",
        "",
        "后四列为同一批题上的得分，分母均为共同题数。四项全过反映这四个条件下的饱和，四项全零也可能来自预算、格式或工具问题。组间有交叉，不能相加。",
        "",
        "| 题组 | 题数 | 共同 | 全过 | 全零 | 同为部分分 | 分数有别 | Astra 闭 | Astra Agent | GLM 闭 | GLM Agent |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]

    def line(vals):
        return (
            "| "
            + " | ".join(
                "—" if v == None else f"{v:g}" if isinstance(v, float) else str(v)
                for v in vals
            )
            + " |"
        )

    lines.extend(line(q.values()) for q in summary)
    lines.extend(
        [
            "",
            "## 同模型可用工具前后",
            "",
            "以下各对使用各自共同定分的题，不要求另一款模型也完成。改善与退步均按同题分数变化统计，净增是分数差。",
            "",
            "| 题组 | 模型 | 共同 | 闭卷得分 | Agent 得分 | 改善 | 相同 | 退步 | 净增 |",
            "|---|---|---:|---:|---:|---:|---:|---:|---:|",
        ]
    )
    for r in detail:
        if r["right"].endswith("agent") and r["left"].endswith("closed"):
            lines.append(
                line(
                    [
                        r["cohort"],
                        r["left"].split("_")[0],
                        r["n"],
                        r["left_points"],
                        r["right_points"],
                        r["improved"],
                        r["same"],
                        r["worse"],
                        r["right_points"] - r["left_points"] if r["n"] else None,
                    ]
                )
            )
    lines.extend(
        [
            "",
            "## 失分及工具使用",
            "",
            "| 条件 | 已定 | 满分 | 部分分 | 原判零分 | 超预算 | 无有效输出 | 调用超限 | 用过工具 | 可用未用 | 调用未知 |",
            "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
        ]
    )
    lines.extend(line(q.values()) for q in statuses)
    lines.extend(
        [
            "",
            "## 解释边界",
            "",
            "1. 每模型每题每模式只有一个位置。Agent 只开放公开测试，未用工具仍计入 Agent 条件。工具、思考时间和正式交付都可能改变分数。这里无法分离因果。",
            "2. 四条件只代表两个模型。题目同源，同题两种模式也有关联。分数有别是观测到的分歧，无法单独证明题目具备稳定的心理测量区分度。",
            "3. 旧版题曾用于比较，新增历史题从已知存档选取，部分旧卷沿用历史系统指令。检验难度优先阅读独立列出的 47 道新编题。未完成部分的构成受队列顺序影响。",
            "4. P0 六题为三项 LiteDRAM 修复、AXI 诊断、OpenHBM 约束和 DEV-IV。FAB-ION 缺原件，不进入本表。两个 SECOM 问题单独编号。",
            "5. 预算耗尽、无有效交付与工程错误分列。Astra 4.0 闭卷的历史缺卷保留空值，补充卷只出现在 ledger.csv 的 supplement 列。",
        ]
    )
    write("模式分析.md", "\n".join(lines) + "\n")
    return summary
