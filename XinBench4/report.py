"""Recount from immutable evidence. Offline. No prompts, completions or identifiers in exported rows."""

import json, csv, statistics, html, sys
from collections import Counter, defaultdict
from protocol import HERE, OUT, RUN, PRIV, MODELS, MODES, read, put, pack, sha, now
from original.selection import CORE

NAMES = dict(
    astra="GPT‑6.3 Astra",
    glm54="GLM‑5.4",
    deepseek="DeepSeek V4.1 Flash",
    kimi="Kimi K3.1 Pro",
    opus="Claude Opus 5.6",
    fable="Claude Fable 5.2",
)
TRACK = {
    "original": "存储原题",
    "control": "控制器与协议",
    "physical": "版图与时序",
    "empirical": "硅片与制造实测",
    "stress": "追加压力",
}
MD = {"agent": "受限 Agent", "closed": "闭卷"}
TITLES = {
    "ST-FIFO": "跨 DDR5 与 HBM4 的调度优化",
    "ST-STACK": "四栈热约束与失效容错",
    "CTL-DDR5": "DDR5 时序反推",
    "CTL-HBM3": "HBM3 时序反推",
    "CTL-HBM4": "HBM4 时序反推",
    "CTL-OPENHBM": "OpenHBM 三模块 RTL",
    "CTL-LITEDRAM": "LiteDRAM MR6 修复",
    "CTL-DREAM": "DreamRAM 三栈容错",
    "PHY-DRC": "KLayout 规则与阵列修复",
    "PHY-STA": "SRAM 宏布局与路径时序",
}
STATUS = dict(ready="可用", unavailable="不可用", unverified="未确认")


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


def need(ok, msg="proof mismatch"):
    if not ok:
        raise ValueError(msg)


def rows():
    files = HERE / "original"
    manifest = read(files / "manifest.json")
    meta = {x["id"]: x for x in manifest["inputs"]}
    saved = {(r["model"], r["id"]): r for r in read(files / "reuse.json")}
    sources = read(files / "secondary.json")["rows"]
    prior = {
        (v["model"], v["id"])
        for v in read(files / "past.json")["records"]
        if v["generation"] in ["timeout", "incomplete", "no_receipt"]
    }
    allrows = []
    seen = set()
    for suite in TRACK:
        f = HERE / "freeze" / (suite + ".json")
        if not f.exists():
            continue
        freeze = read(f)
        contract = freeze["contract"]
        need(sha(pack(contract)) == freeze["sha256"])
        for x in contract["task_rows"]:
            i = x["id"]
            h = x["prompt"]
            need(h not in seen)
            seen.add(h)
            title = TITLES.get(i, x["lane"])
            if suite == "original":
                title = next(
                    CORE[u["key"]] for u in meta[i]["positions"] if u["key"] in CORE
                )
            for model in MODELS:
                for mode in MODES:
                    r = dict(
                        model=model,
                        mode=mode,
                        suite=suite,
                        id=i,
                        title=title,
                        lane=x["lane"],
                        prompt=h,
                        source="none",
                        status="not_sent",
                        score=None,
                        supplement=None,
                        probes=None,
                        seconds=None,
                        tokens=None,
                        output_tokens=None,
                        request="",
                        receipt="",
                        answer="",
                        grade="",
                        positions=[],
                        stage=freeze["sha256"],
                    )
                    old = saved.get((model, i)) if mode == "closed" else None
                    d = RUN / model / mode / h
                    if old and old["submitted"]:
                        need(not d.exists() and old["prompt"] == h)
                        r.update(
                            source="chipmax",
                            status=old["status"],
                            score=old["pass"],
                            request=old["request"],
                            receipt=old["response"],
                            positions=old["positions"],
                            grade=sha(pack(old["positions"])),
                        )
                        if r["score"] is None:
                            extras = [
                                z
                                for z in sources
                                if z["model"] == model
                                and z["prompt"] == h
                                and z["group"] == "supplement"
                            ]
                            if (
                                extras
                                and {z["id"] for z in extras}
                                == {t["id"] for t in old["positions"]}
                                and all(type(z["passed"]) is bool for z in extras)
                            ):
                                r["supplement"] = sum(
                                    z["passed"] for z in extras
                                ) / len(extras)
                    elif d.is_dir():
                        r.update(source="xin4", status="missing_receipt")
                        if (d / "ticket.json").exists():
                            q = read(d / "ticket.json")
                            need(
                                all(
                                    q[k] == v
                                    for k, v in dict(
                                        id=i,
                                        model=model,
                                        effort="max",
                                        prompt=h,
                                        mode=mode,
                                        suite=suite,
                                        freeze=freeze["sha256"],
                                    ).items()
                                )
                            )
                            r["request"] = sha((d / "ticket.json").read_bytes())
                            if (d / "receipt.json").exists():
                                rec = read(d / "receipt.json")
                                need(
                                    all(
                                        q[k] == rec[k]
                                        for k in (
                                            "id",
                                            "prompt",
                                            "model",
                                            "mode",
                                            "started",
                                            "freeze",
                                            "requested",
                                            "effort",
                                        )
                                    )
                                )
                                r.update(
                                    receipt=sha((d / "receipt.json").read_bytes()),
                                    status=rec["status"],
                                    seconds=rec["seconds"],
                                    probes=len(rec["probes"]),
                                    tokens=rec.get("usage", {}).get("totalTokens"),
                                    output_tokens=rec.get("usage", {}).get(
                                        "outputTokens"
                                    ),
                                    answer=rec.get("answer_sha256", ""),
                                )
                                if rec["status"] == "complete":
                                    need(
                                        sha(rec["answer"]) == r["answer"]
                                        and r["probes"]
                                        <= (0 if mode == "closed" else 6)
                                    )
                                    if model == "astra":
                                        from native import safe_setup

                                        safe_setup(rec["setup"])
                                        need(
                                            rec["events"].get("turn/started") == 1
                                            and rec["events"].get("turn/completed") == 1
                                        )
                                if (d / "grade.json").exists():
                                    g = read(d / "grade.json")
                                    need(
                                        g["receipt"] == r["receipt"]
                                        and g["pass"] in [True, False, 0.5]
                                    )
                                    r.update(
                                        score=g["pass"],
                                        grade=sha((d / "grade.json").read_bytes()),
                                        positions=g.get("positions", []),
                                    )
                                elif (d / "pending.json").exists():
                                    r["status"] = "grading_pending"
                                elif rec["status"] == "complete":
                                    r["status"] = "awaiting_grade"
                            elif (d / "state.json").exists():
                                r["status"] = "awaiting_receipt"
                    elif old and (model == "kimi" or (model, i) in prior):
                        r["status"] = "legacy_hold"
                    allrows.append(r)
    return allrows


def total(a):
    v = [x["score"] for x in a if x["score"] is not None]
    return dict(
        n=len(a),
        decided=len(v),
        points=sum(v),
        percent=round(100 * sum(v) / len(a), 2) if len(a) == len(v) and a else None,
    )


def fmt(x):
    return "—" if x is None else f"{x:g}"


def cell(a):
    b = total(a)
    if not b["decided"]:
        return "—"
    t = f"{b['points']:g}/{b['decided']}"
    if b["percent"] is not None:
        t += f" ({b['percent']:.2f}%)"
    return t


def save_csv(path, rows):
    with path.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=rows[0].keys())
        writer.writeheader()
        for x in rows:
            writer.writerow(
                {
                    k: pack(v)
                    if isinstance(v, (dict, list))
                    else int(v)
                    if type(v) == bool
                    else v
                    for k, v in x.items()
                }
            )


def pair(a):
    x = {(r["id"], r["mode"]): r for r in a}
    z = []
    for i in dict.fromkeys(r["id"] for r in a):
        b = x[i, "closed"]
        c = x[i, "agent"]
        u = b["score"]
        v = c["score"]
        z.append(
            dict(
                model=b["model"],
                id=i,
                suite=b["suite"],
                title=b["title"],
                closed=u,
                agent=v,
                delta=None if None in (u, v) else v - u,
                probes=c["probes"],
                closed_supplement=b["supplement"],
            )
        )
    return z


def outstanding(allrows, availability):
    """Read-only reconciliation against the same receipt locks as the runner."""
    from protocol import old, folder
    pending = []
    text = [
        "# 六模型 Max 缺测核对",
        "",
        "主集为 25 题，追加压力组为 2 题，闭卷和受限 Agent 分列。未发送只表示没有找到该模式的申请记录。未定分的旧答卷、旧请求和本轮尚未定分的票据均不允许自动重发。此表不会触发网络请求。",
        "",
        "| 模型 | 模式 | 主集已判 / 25 | 压力已判 / 2 | 未发送 | 隔离 | 预检快照 |",
        "|---|---|---:|---:|---:|---:|---|",
    ]
    for model in MODELS:
        for mode in MODES:
            a = [r for r in allrows if r["model"] == model and r["mode"] == mode]
            counts = Counter()
            for r in a:
                h = r["prompt"]
                locked = old(model, h, mode) is not None or folder(model, h, mode).exists()
                need(locked == (r["status"] != "not_sent"), "unreconciled request " + r["id"])
                if r["score"] is not None:
                    counts["stress" if r["suite"] == "stress" else "main"] += 1
                    continue
                state = "hold" if locked else "unclaimed"
                counts[state] += 1
                pending.append(dict(
                    model=model, mode=mode, id=r["id"], suite=r["suite"], prompt=h,
                    reason=r["status"], disposition=state, service=availability[model]["status"]))
            need(sum(counts.values()) == 27)
            service = availability[model]["status"]
            text.append(f"| {NAMES[model]} | {MD[mode]} | {counts['main']} | {counts['stress']} | {counts['unclaimed']} | {counts['hold']} | {STATUS.get(service, service)} |")
    text += [
        "",
        "预检状态只反映记录时的入口情况。Astra 缺卷有独立历史补测，Kimi 的闭卷原题有旧协议记录。入口恢复后仍保留逐题隔离。", "", glm_scope(allrows), "",
        "",
        "每一道未定分题可在[逐项清单](outstanding.csv)追查。hold 表示隔离，unclaimed 表示未找到同模式申请。派发前仍需核对评测端完整账本。",
        "",
        "[实测报告](实测报告.md) · [收据摘要](receipts.json) · [入口预检时间与状态](availability.json)",
    ]
    if pending:
        save_csv(OUT / "outstanding.csv", pending)
    (OUT / "缺测核对.md").write_text("\n".join(text) + "\n")


def build():
    OUT.mkdir(parents=True, exist_ok=True)
    allrows = rows()
    availability = read(OUT / "availability.json")
    outstanding(allrows, availability)
    save_csv(OUT / "ledger.csv", allrows)
    put(OUT / "evidence.json", allrows)
    dt = now()
    table = []
    text = [
        "# XinBench 4.0 · Max 实测",
        "",
        f"本机核验时间 {dt}。首轮按独立输入计分，双判取两版均值，任一版本未定则整题保留。分数列为得分 / 已定题数，只有覆盖整组时显示百分比。缺测用 — 表示。",
        "",
        "主集 25 题由 11 道原题和 14 道新增工程题构成。追加压力组单列。六个模型的目标协议使用相同档位请求与预算，各厂商实际推理量未必相等。模型按预设顺序列出。",
        "",
    ]
    for mode in MODES:
        selected = [r for r in allrows if r["mode"] == mode]
        save_csv(OUT / (mode + ".csv"), selected)
        text += [
            "## " + MD[mode] + (" 榜" if mode == "agent" else "榜"),
            "",
            "| 模型 | 原题 11 | 控制器 6 | 版图 2 | 实测数据 6 | 新增 14 | 主集 25 | 待定 | 追加压力 |",
            "|---|---:|---:|---:|---:|---:|---:|---:|---:|",
        ]
        for model in MODELS:
            a = [r for r in selected if r["model"] == model]
            main = [r for r in a if r["suite"] != "stress"]
            new = [r for r in main if r["suite"] != "original"]
            groups = {s: [r for r in a if r["suite"] == s] for s in TRACK}
            table.append(
                dict(
                    model=model,
                    mode=mode,
                    main=total(main),
                    new=total(new),
                    groups={s: total(b) for s, b in groups.items()},
                    probes=sum(r["probes"] or 0 for r in main),
                    reuse=sum(
                        r["source"] == "chipmax" and r["score"] is not None
                        for r in main
                    ),
                    availability=availability[model]["status"],
                )
            )
            text.append(
                "| "
                + " | ".join(
                    [NAMES[model]]
                    + [cell(groups[s]) for s in list(TRACK)[:4]]
                    + [
                        cell(new),
                        cell(main),
                        str(sum(r["score"] is None for r in main)),
                        cell(groups["stress"]),
                    ]
                )
                + " |"
            )
        text += [""]
    pairs = sum([pair([r for r in allrows if r["model"] == v]) for v in MODELS], [])
    save_csv(OUT / "paired.csv", pairs)
    text += [
        "## 同题模式对照",
        "",
        "只比较两个模式均有正式判决的主集题目。超预算按协议计零。追加压力组和历史补测不参加配对。",
        "",
    ]
    for v in MODELS:
        a = [
            t
            for t in pairs
            if t["model"] == v and t["suite"] != "stress" and t["delta"] is not None
        ]
        if a:
            n = len(a)
            text.append(
                f"- {NAMES[v]} 在 {n} 道共同题中，闭卷 {sum(t['closed'] for t in a):g} 分，Agent {sum(t['agent'] for t in a):g} 分。Agent 提升 {sum(t['delta'] > 0 for t in a)} 题、下降 {sum(t['delta'] < 0 for t in a)} 题、持平 {sum(t['delta'] == 0 for t in a)} 题。"
            )
    text += [
        "",
        "## Astra 逐题对照",
        "",
        "| 组别 | 任务 | 闭卷 | Agent | 公开试验次数 |",
        "|---|---|---:|---:|---:|",
    ]
    for t in pairs:
        if t["model"] == "astra":
            text.append(
                f"| {TRACK[t['suite']]} | {t['title']} | {fmt(t['closed'])} | {fmt(t['agent'])} | {fmt(t['probes'])} |"
            )
    text += ["", "## 复用与限制", "", glm_scope(allrows), "", "入口预检为时间快照，实际覆盖以逐题判决为准。各模型的异常计数包含追加压力组。", ""]
    for v in MODELS:
        a = [
            r
            for r in allrows
            if r["model"] == v and r["mode"] == "closed" and r["suite"] != "stress"
        ]
        if any(r["supplement"] is not None for r in a):
            b = [
                dict(r, score=r["score"] if r["score"] is not None else r["supplement"])
                for r in a
            ]
            text.append(
                f"- {NAMES[v]} 闭卷含历史缺卷补测的累计口径为 {cell(b)}。异步 FIFO 的一份补测答卷在两版均失败。该结果不回填首轮。"
            )
        issues = Counter(
            r["status"]
            for r in allrows
            if r["model"] == v and r["source"] == "xin4" and r["status"] != "complete"
        )
        text.append(
            f"- {NAMES[v]}　预检{STATUS.get(availability[v]['status'], '未确认')}。"
            + (" ".join(f"{k} × {n}" for k, n in issues.items()) if issues else "")
        )
    text += [
        "",
        "Kimi 另有旧 R2 答卷 5 份，离线重判通过 7/8 个位置，去重后 4/5。这组答卷使用旧 CLI 和预算约束，单独留档。未纳入本轮两个榜单。",
        "",
        "异步 FIFO 题面提及顶层 rtl/async_fifo.v，但原判仅允许改动三个支持模块。Astra 的 Agent 终稿同时修改了顶层，两版都在提交检查阶段拒绝。这一判决不能说明该电路功能是否正确。",
        "",
        "[GLM 补测与同题比较](GLM实测.md) · [Astra 新增题分析](新增工程题分析.md) · [七套原判分项](原判分项.md) · [首案离线诊断](diagnostics.csv)",
        "",
        "受限 Agent 最多进行 6 次公开试验，终验只看最后一次正式提交。原题反馈仅为公开片段的格式和编译信息。两种模式使用相同题面和终验程序。原题闭卷复用历史 Max 记录，客户端与运行时间有差异。SmartMem 是样本内登记告警预测，版图时序是 12 条派生路径的 OpenSTA 验收。单次结果不能外推到全体器件、生产良率或完整芯片签核。",
        "",
        "[逐题台账](ledger.csv) · [模式配对](paired.csv) · [闭卷](closed.csv) · [Agent](agent.csv) · [核验摘要](summary.json) · [服务预检](availability.json) · [缺测核对](缺测核对.md)",
    ]
    path = OUT / "overbudget_diagnostic.json"
    if path.exists() and read(path):
        text += ["", "## 预算失败与功能判决", "",
                 "Astra 客户端在终稿返回后校验用量，累计输入含缓存。196,608 token 是计分上限，实际服务用量可能超出。离线诊断不计入原判通过数或主榜。", ""]
        for item in read(path):
            r = next(x for x in allrows if x["receipt"] == item["receipt"])
            need(r["status"] == "over_budget" and r["score"] == 0 and r["answer"] == item["answer"])
            status = {True:"通过",False:"未通过",None:"待定"}.get(item["result"]["pass"], "版本分歧")
            text.append(f"- {NAMES[r['model']]} {MD[r['mode']]} · {r['title']}使用 {r['tokens']:,} token，主榜计 0 分。终稿离线原判{status}。")
        text += ["", "GLM 的外存 AXI FIFO 在第三次模型返回时累计 209,834 token，超出上限，模型请求继续调用工具，未提交终稿。该题计零，没有可复验的 GLM 终稿。 [Astra 预算外原判记录](overbudget_diagnostic.json)"]
    (OUT / "实测报告.md").write_text("\n".join(text) + "\n")
    put(
        OUT / "summary.json",
        dict(
            at=dt,
            table=table,
            ledger=sha((OUT / "ledger.csv").read_bytes()),
            evidence=sha((OUT / "evidence.json").read_bytes()),
        ),
    )
    print("\n".join(text[:15]))


if __name__ == "__main__":
    build()
