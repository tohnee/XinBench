"""Break down both modes without turning multiple verdicts into extra inputs."""

from protocol import HERE, OUT, read, put, now, MODES
from report import save_csv, MD, NAMES, need
from collections import Counter


def main():
    catalog = {
        r["id"]: r for r in read(HERE / "original/manifest.json")["inputs"] if r["core"]
    }
    evidence = read(OUT / "evidence.json")
    rows = []
    for t in evidence:
        if t["suite"] != "original":
            continue
        scores = {x["id"]: x for x in t["positions"]}
        task = catalog[t["id"]]
        for s in task["positions"]:
            a = scores.get(s["key"], {})
            rows.append(
                dict(
                    model=t["model"],
                    mode=t["mode"],
                    id=t["id"],
                    prompt=t["prompt"],
                    lane=s["lane"],
                    key=s["key"],
                    harness=s["harness"],
                    verdict=a.get("pass"),
                    status=a.get("status", t["status"]),
                    grade=a.get("grade"),
                    request=t["request"],
                    contribution_weight=1 / len(task["positions"]),
                )
            )
    need(len(rows) == 180)
    save_csv(OUT / "original_positions.csv", rows)
    old = read(HERE / "original/verified.json")["archive"]
    text = [
        "# 原版验收记录",
        "",
        "表内为通过位置数 / 已定分位置数。每个格使用对应原判，双版本分歧不在这里平均。独立输入得分归入分模式主榜。",
        "",
    ]
    for mode in MODES:
        text += [
            "## " + MD[mode] + (" 核心原判" if mode == "agent" else "核心原判"),
            "",
            "| 来源 | 位置 | " + " | ".join(NAMES.values()) + " |",
            "|---|---:|" + "---:|" * 6,
        ]
        for lane in [
            "CVDP Heavy",
            "CVDP RTL",
            "ChipBench",
            "RTLLM",
            "SiliconBench",
            "Verified Heavy",
            "Verified RTL",
        ]:
            groups = []
            for key in NAMES:
                xs = [
                    r
                    for r in rows
                    if r["mode"] == mode and r["model"] == key and r["lane"] == lane
                ]
                b = [r["verdict"] for r in xs if r["verdict"] is not None]
                groups.append(f"{sum(b)}/{len(b)}" if b else "—")
            text += [
                "| " + lane + " | " + str(len(xs)) + " | " + " | ".join(groups) + " |"
            ]
        text += [""]
    text += [
        "Astra 受限 Agent 的 SiliconBench 外存 AXI FIFO 正式计为预算失败，表中只计入预算内实际运行的版本判决。该题终稿的[离线功能原判](overbudget_diagnostic.json)独立保存。GLM 在同一题的工具交互中超预算，没有正式终稿，两者的预算失败都只在主榜计零。",
        "",
        "## 历史 Max 全库闭卷快照",
        "",
        "| 模型 | 通过 / 已定位置 | 去重得分 / 已定输入 | 未定输入 | 双版分歧 |",
        "|---|---:|---:|---:|---:|",
    ]
    snap = read(HERE / "original/snapshot.json")["totals"]
    for key in NAMES:
        a = snap[key]
        if a["decided_inputs"]:
            text.append(
                f"| {NAMES[key]} | {a['passed_positions']}/{a['decided_positions']} | {a['pass_points']:g}/{a['decided_inputs']} | {932 - a['decided_inputs']} | {a['split_verdicts']} |"
            )
        else:
            text.append(f"| {NAMES[key]} | — | — | 932 | — |")
    text += [
        "",
        "快照维持历史分母 1,212 个位置和 932 份去重输入。旧答卷和主集有关联，不能再相加。其余未判位置没有记作失败。",
        "",
    ]
    past = read(HERE / "original/past-replay.json")["results"]
    results = [r["result"] for r in past]
    g = [p["pass"] for r in results for p in r["positions"]]
    text += [
        "## 单列的历史样本",
        "",
        f"Kimi K3.1 Pro 有 {len(past)} 份旧 R2 等效预算答卷取得原判，通过 {sum(g)}/{len(g)} 个位置，去重后 {sum(r['pass'] for r in results):g}/{len(results)}。这组答卷不是本轮独立 Max 首轮。其余 Kimi 输入及旧 GLM 超时记录按收据保留。两份 Claude 试跑与本次核心题的实际提交交集为零。",
        "",
        "[180 行逐位置记录](original_positions.csv) · [主榜报告](实测报告.md)",
    ]
    refs = read(OUT / "original_replay_glm_ds.json")["results"]
    text += [
        "",
        "## 历史闭卷答卷离线回放",
        "",
        "| 记录 | 输入 | 版本化判决 | 通过判决 | 去重得分 |",
        "|---|---:|---:|---:|---:|",
    ]
    ast = read(HERE / "original/offline-replay.json")["results"]
    for label, group in [
        ("Astra 首轮", [x["result"] for x in ast if x["source"] == "first"]),
        (
            "Astra 历史缺卷补测",
            [x["result"] for x in ast if x["source"] == "supplement"],
        ),
        (
            "GLM 首轮",
            [dict(x, **{"pass": x["replayed"]}) for x in refs if x["model"] == "glm54"],
        ),
        (
            "DeepSeek 首轮",
            [
                dict(x, **{"pass": x["replayed"]})
                for x in refs
                if x["model"] == "deepseek"
            ],
        ),
        ("Kimi 旧 R2 诊断", results),
    ]:
        pp = [t["pass"] for e in group for t in e["positions"]]
        text.append(
            f"| {label} | {len(group)} | {len(pp)} | {sum(pp)} | {sum(x['pass'] for x in group):g} |"
        )
    need(all(x["matched"] for x in ast + refs))
    text += [
        "",
        "本节只核对历史闭卷存档，不含 4.0 新增作答。离线复算没有调用任何被评模型。Astra、GLM 和 DeepSeek 的逐版本回答与原判记录一致，Kimi 旧版结果只作附加诊断。",
        "",
        "[GLM 与 DeepSeek 逐题复算摘要](original_replay_glm_ds.json)",
    ]
    (OUT / "原判分项.md").write_text("\n".join(text) + "\n")


if __name__ == "__main__":
    main()
