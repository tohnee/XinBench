"""Report late, non-scoring diagnostics separately from the main cohort."""

from core import PRIV, read, check, now
from report import MODE, NAMES, emit_csv, emit_file
import os

W = {
    "WFR-MASK": [
        ("mean_nm", "平均高估 nm"),
        ("worst_lot_mean_nm", "最差批均值 nm"),
        ("matched_regret_nm", "同预算差距 nm"),
    ],
    "WFR-ALIGN": [
        ("accuracy", "正确率"),
        ("worst_lot_accuracy", "最差批正确率"),
        ("worst_outage_accuracy", "最差掉点正确率"),
        ("accuracy_regret", "正确率差距"),
    ],
    "WFR-BIN": [
        ("brier", "Brier"),
        ("gain_vs_naive", "比常数降低"),
        ("regret5", "同五档差距"),
        ("weighted_group_error", "加权组误差"),
    ],
    "WFR-LOT": [
        ("mean_wafers", "片/批"),
        ("false_release", "误放批"),
        ("false_hold", "误扣批"),
        ("error_regret_lots", "同预算多误判批"),
        ("avoidable_wafers_per_lot", "同误判可省片/批"),
    ],
}


def render():
    os.umask(0o077)
    a = read(PRIV / "robustness/summary.json")
    pvt = []
    wfr = []
    others = []
    for z in a["items"]:
        t = z["diagnostic"]
        i = z["id"]
        common = {
            k: z[k] for k in ("model", "mode", "id", "official", "receipt", "code")
        }
        if t["status"] != "ok":
            others.append({**common, "status": t["status"]})
            continue
        if i.startswith("WFR"):
            for k, label in W[i]:
                wfr.append(
                    dict(**common, metric=k, description=label, value=t["held"][k])
                )
        else:
            result = dict(**common, static_ok=not t["static_violations"])
            for g in ("baseline", "mix", "edge"):
                result[g + "_within"] = t[g]["within"]
                result[g + "_measured"] = t[g]["measured"]
                result[g + "_all"] = bool(result["static_ok"] and t[g]["all_within"])
                check(t[g]["measured"] == t[g]["planned"], "incomplete")
            check(
                int(result["baseline_all"]) == z["official"],
                "disagrees with frozen verifier",
            )
            pvt.append(result)

    def name(r):
        return NAMES[r["model"]] + " " + MODE[r["mode"]]

    def line(vals):
        return (
            "| "
            + " | ".join(
                "—" if x == None else f"{x:.6g}" if type(x) == float else str(x)
                for x in vals
            )
            + " |"
        )

    def header(cols):
        return [line(cols), line(["---"] + ["---:"] * (len(cols) - 1))]

    pvt.sort(key=lambda q: (q["model"], q["mode"] != "closed", q["id"]))
    wfr.sort(key=lambda q: (q["id"], q["model"], q["mode"] != "closed"))
    if pvt:
        emit_csv("stress-pvt.csv", pvt)
    if wfr:
        emit_csv("stress-wafer.csv", wfr)
    lines = [
        "# 新增工程诊断　不计入主榜",
        "",
        a["at"]
        + "　·　本次离线重放仅使用原卷。该分析在评测开始后设计，指标在诊断人员读取答卷前确定。下表不为未提交或超预算的卷子估分，不作为正式排名。",
        "",
        "## 1　电路多工况复验",
        "",
        "每题原 7 个工况不变。九道尺寸设计合计 63 个原工况、520 个参数范围内的额外交叉组合、62 个单因素越界应力点。每道各占一票，按累计条件下全部指标都达标的设计数计。第 10 题层次映射不在此表。原题未要求在新工况下达标。",
        "",
        *header(
            [
                "模式",
                "可复验 / 9",
                "原规格通过",
                "加交叉组合后全部达标",
                "再加越界点后全部达标",
                "交叉新增失守题号",
                "越界新增失守题号",
            ]
        ),
    ]
    for m in NAMES:
        for v in MODE:
            r = [x for x in pvt if x["model"] == m and x["mode"] == v]
            if not r:
                continue
            b = [x for x in r if x["baseline_all"]]
            w = [x for x in b if x["mix_all"]]
            e = [x for x in w if x["edge_all"]]
            miss = lambda l, u: "、".join(x["id"][-2:] for x in l if x not in u) or "无"
            lines.append(
                line(
                    [name(r[0]), len(r), len(b), len(w), len(e), miss(b, w), miss(w, e)]
                )
            )
    lines += [
        "",
        "[逐题工况命中数](stress-pvt.csv)中的 within 为各自工况组的动态指标通过数。表中的累计结果还要求静态约束通过。范围内组合也超出了原验收清单，验收之外的压力失守不能追溯改分。工况由紧凑电路模型构造，非晶圆抽样，不代表良率。",
        "",
        "## 2　晶圆决策在留出批次上的差距",
        "",
        "只报告原采样范围的汇总量。相同预算的差距采用这些样本内事后可达到的边界。选择偏差使其不能被解释为量产预期收益。",
    ]
    for i, meaning in [
        ("WFR-MASK", "最薄残氧厚度的高估，越小越好"),
        ("WFR-ALIGN", "掉点后的方位恢复，正确率越高越好"),
        ("WFR-BIN", "汇总概率校准，Brier 越低越好"),
        ("WFR-LOT", "68 批的序贯测试决策，权衡测片与两类错判"),
    ]:
        lines += [
            "",
            "### " + i + " ｜ " + meaning,
            "",
            *header(["模式", "原分"] + [l for k, l in W[i]]),
        ]
        for m in NAMES:
            for v in MODE:
                r = [
                    x
                    for x in wfr
                    if x["model"] == m and x["mode"] == v and x["id"] == i
                ]
                if r:
                    lines.append(
                        line([name(r[0]), r[0]["official"]] + [x["value"] for x in r])
                    )
    lines += [
        "",
        "[逐项度量](stress-wafer.csv) · [超预算答卷单独复核](overtime.csv) · [主榜](实测进度.md)",
        "",
        "同一片晶圆的多种掉点和姿态并非独立样本。BIN 只能观察十个组的聚合信息。LOT 的两种改善边界不能假定由同一决策同时实现。",
    ]
    lines += ["", "## 3　已完成但不能复验的答卷", ""]
    if not others:
        lines.append("未发现。只核对有完整正式终稿的答卷。")
    for r in others:
        lines.append("- " + name(r) + " " + r["id"] + " " + r["status"])
    emit_file("压力诊断.md", "\n".join(lines) + "\n")
    print("pvt", len(pvt), "wafer metrics", len(wfr), "unavailable", len(others))


if __name__ == "__main__":
    render()
