"""Verify sealed receipts locally. Never invokes either provider."""

import io, csv, collections, re, os, html, itertools
from core import *
import native
from diagnostics import paired_summary

NAMES = {"astra": "GPT-6.3 Astra Max", "glm54": "GLM-5.4 Max"}
MODE = {"closed": "闭卷", "agent": "受限 Agent"}
CATS = {
    "anchor": "4.0 主集",
    "original": "新增历史原题",
    "legacy": "3.0 主集",
    "engineering": "RTL 与时序诊断",
    "manufacturing": "器件和制造",
    "circuits": "电路设计",
    "memory": "DRAM、NAND 和测试",
    "package": "HBM 封装与电测",
    "wafer": "晶圆厂与生产",
    "contest": "EDA 竞赛衍生",
}


def category(s, i):
    if s != "silicon":
        return s
    for k, prefix in [("package", "PKG-"), ("wafer", "WFR-"), ("contest", "EDA-")]:
        if i.startswith(prefix):
            return k
    return "memory"


def emit_file(name, b):
    if type(b) == str:
        b = b.encode()
    path = OUT / name
    stage = path.with_suffix(path.suffix + "." + str(os.getpid()) + ".tmp")
    stage.write_bytes(b)
    os.replace(stage, path)


def emit_csv(name, rows):
    f = io.StringIO()
    w = csv.DictWriter(f, list(rows[0].keys()), lineterminator="\n")
    w.writeheader()
    w.writerows(rows)
    emit_file(name, f.getvalue().encode("utf-8-sig"))


def stamp(t, r):
    return dict(
        id=t["id"],
        title=t["title"],
        lane=t["lane"],
        group=t["group"],
        suite=t["suite"],
        prompt=t["prompt"],
        **r,
    )


def result(m, v, t, audit):
    s, h = t["suite"], t["prompt"]
    d = folder(m, v, h)
    previous = reuse().get((m, v, h))
    base = dict(
        model=m,
        mode=v,
        effort="max",
        source="v5",
        status="not_sent",
        score=None,
        probes=None,
        tokens=None,
        seconds=None,
        receipt="",
        request="",
        grade="",
        supplement=None,
    )
    if previous:
        check(not d.exists(), "historical duplicate!")
        for k in previous.keys() & base.keys():
            base[k] = previous[k]
        if base["score"] is not None:
            base["score"] = float(base["score"])
        return stamp(t, base)
    if not d.exists():
        return stamp(t, base)
    if not (d / "ticket.json").exists():
        return stamp(t, dict(base, status="claim_hold"))
    ticket = read(d / "ticket.json")
    check(
        (m, v, h, s, t["id"], MODELS[m], "max", t["freeze"])
        == tuple(
            ticket[x]
            for x in (
                "model",
                "mode",
                "prompt",
                "suite",
                "id",
                "requested",
                "effort",
                "freeze",
            )
        ),
        "ticket mismatch",
    )
    base.update(status="in_progress", request=digest(d / "ticket.json"))
    if not (d / "receipt.json").is_file():
        if (d / "state.json").is_file():
            base["probes"] = len(read(d / "state.json")["probes"])
        return stamp(t, base)
    r = read(d / "receipt.json")
    check(
        all(
            r[k] == ticket[k]
            for k in (
                "id",
                "mode",
                "prompt",
                "model",
                "requested",
                "effort",
                "started",
                "freeze",
                "suite",
            )
        ),
        "identity drift",
    )
    u = r.get("usage") or {}
    base.update(
        status=r["status"],
        tokens=u.get("totalTokens"),
        probes=len(r["probes"]),
        seconds=r["seconds"],
        receipt=digest(d / "receipt.json"),
    )
    if "answer" in r:
        check(sha(r["answer"]) == r["answer_sha256"], "response drift")
    if (d / "grade.json").is_file():
        g = read(d / "grade.json")
        check(
            g["receipt"] == base["receipt"] and g["pass"] in (0, 0.5, 1), "grade drift"
        )
        check(
            r["status"]
            in ("complete", "invalid_output", "over_budget", "excess_calls"),
            "unsupported outcome",
        )
        if m == "astra":
            native.safe_setup(r["setup"])
            check(r.get("turn_sent") and r.get("thread_sha256"), "missing turn")
        else:
            check(
                r["calls"]
                and all(
                    c["http"] == 200
                    and c["model"].lower() == MODELS[m]
                    and c.get("effort_echo") in (None, "max")
                    for c in r["calls"]
                ),
                "bad provider",
            )
            if r["status"] == "complete":
                check(
                    sum(c["tokens"] for c in r["calls"]) == u["totalTokens"],
                    "bad usage",
                )
        if r["status"] == "complete":
            check(
                u["totalTokens"] <= 196608
                and u["outputTokens"] <= 65536
                and len(r["probes"]) <= 6
                and (v == "agent" or not r["probes"]),
                "budget drift",
            )
        if s == "original" and g.get("positions"):
            ps = g["positions"]
            check(
                [a["id"] for a in ps]
                == [a["key"] for a in adapter.index()[t["id"]]["positions"]],
                "position drift",
            )
            check(sum(y["pass"] for y in ps) / len(ps) == g["pass"], "aggregation")
        base.update(score=float(g["pass"]), grade=digest(d / "grade.json"))
    elif (d / "pending.json").exists():
        base["status"] = "grader_pending"
    elif r["status"] in ("complete", "over_budget", "invalid_output", "excess_calls"):
        base["status"] = "grading"
    if "code" in r and r["status"].startswith("http_"):
        base["status"] += "/" + str(r["code"])
    audit.append(
        dict(
            id=t["id"],
            model=m,
            mode=v,
            receipt=base["receipt"],
            status=base["status"],
            answer=r.get("answer_sha256"),
            usage={k: u.get(k) for k in ("totalTokens", "outputTokens")},
            turn=r.get("turn_sha256"),
            calls=[
                {
                    k: c.get(k)
                    for k in (
                        "request",
                        "http",
                        "response",
                        "model",
                        "effort_echo",
                        "step",
                        "tokens",
                        "output",
                        "finish",
                    )
                }
                for c in r["calls"]
            ],
        )
    )
    return stamp(t, base)


def fmt(n):
    return f"{n:g}"


def agg(a):
    decided = [r for r in a if r["score"] is not None]
    return dict(
        n=len(a),
        decided=len(decided),
        points=sum(r["score"] for r in decided) if decided else None,
        reused=sum(r["source"] != "v5" and r["score"] is not None for r in a),
        new=sum(r["source"] == "v5" and r["score"] is not None for r in a),
        waiting=sum(r["status"] == "not_sent" for r in a),
        active=sum(r["status"] in ("in_progress", "grading") for r in a),
        held=sum(
            r["score"] is None
            and r["status"] not in ("in_progress", "grading", "not_sent")
            for r in a
        ),
    )


def show(x):
    if x["points"] is None:
        return "—"
    return fmt(x["points"]) + "/" + str(x["decided"])


def report():
    OUT.mkdir(parents=True, exist_ok=True)
    cards = []
    audit = []
    for s in TARGETS:
        if freeze_path(s).exists():
            d = validate(s)
            for r in d["contract"]["inputs"]:
                cards.append(
                    dict(r, suite=s, group=category(s, r["id"]), freeze=d["sha256"])
                )
    check(
        len(cards)
        == len({x["id"] for x in cards})
        == len({x["prompt"] for x in cards}),
        "roster overlap",
    )
    rows = [result(m, v, t, audit) for m in MODELS for v in MODES for t in cards]
    for k in ("receipt", "request"):
        l = [r[k] for r in rows if r[k]]
        check(len(l) == len(set(l)), k + " duplicate")
    ids = [
        h
        for r in audit
        for h in (
            [r["turn"]]
            if r["turn"]
            else [c.get("request") for c in r["calls"] if c.get("request")]
        )
    ]
    check(len(ids) == len(set(ids)), "duplicate API payload")
    lookup = {(r["id"], r["model"], r["mode"]): r for r in rows}
    pairs = []
    for t in cards:
        a = [lookup[t["id"], m, v] for m in MODELS for v in MODES]
        first = dict(id=t["id"], title=t["title"], group=CATS[t["group"]])
        pairs.append(
            {
                **first,
                **{r["model"] + "_" + r["mode"]: r["score"] for r in a},
                **{r["model"] + "_" + r["mode"] + "_status": r["status"] for r in a},
            }
        )
    main = []
    tracks = []
    for m in MODELS:
        for v in MODES:
            a = [r for r in rows if r["model"] == m and r["mode"] == v]
            main.append(dict(model=NAMES[m], mode=v, **agg(a)))
            for k in CATS:
                b = [r for r in a if r["group"] == k]
                if b:
                    tracks.append(
                        dict(model=NAMES[m], mode=v, group=k, title=CATS[k], **agg(b))
                    )
    ts = now()
    paired = []
    for k, l, r in [
        ("闭卷", "astra_closed", "glm54_closed"),
        ("Agent", "astra_agent", "glm54_agent"),
        ("Astra", "astra_closed", "astra_agent"),
        ("GLM", "glm54_closed", "glm54_agent"),
    ]:
        common = [(a[l], a[r]) for a in pairs if a[l] != None and a[r] != None]
        paired.append(
            dict(
                label=k,
                left=l,
                right=r,
                n=len(common),
                left_points=sum(u for u, w in common),
                right_points=sum(w for u, w in common),
                left_higher=sum(u > w for u, w in common),
                same=sum(u == w for u, w in common),
                right_higher=sum(u < w for u, w in common),
            )
        )
    out = dict(
        at=ts,
        target=100,
        roster=len(cards),
        summary=agg(rows),
        models=main,
        tracks=tracks,
        paired=paired,
        labels=CATS,
        results=pairs,
    )
    out["diagnostics"] = paired_summary(cards, pairs, rows, ts, emit_csv, emit_file)
    positions = []
    for x in cards:
        if x["suite"] == "original":
            for a in adapter.index()[x["id"]]["positions"]:
                positions.append(
                    dict(
                        id=x["id"],
                        position=a["key"],
                        lane=a["lane"],
                        split=a["split"],
                        harness=a["harness"],
                    )
                )
    check(
        len(positions) == 19 and len(set(q["harness"] for q in positions)) == 17,
        "position manifest",
    )
    # Distinguish upstream verdicts from a zero imposed by the attempt budget.
    for t in cards:
        if t["suite"] != "original":
            continue
        subset = [a for a in positions if a["id"] == t["id"]]
        for m in MODELS:
            for v in MODES:
                x = lookup[t["id"], m, v]
                key = m + "_" + v
                judged = {}
                if x["source"] == "Chip-Max":
                    judged = {
                        z["id"]: (z["score"], z["grade"])
                        for z in reuse()[m, v, t["prompt"]]["positions"]
                    }
                elif x["status"] == "complete" and x["score"] != None:
                    for z in read(folder(m, v, t["prompt"]) / "grade.json").get(
                        "positions", []
                    ):
                        check(
                            any(
                                y["position"] == z["id"]
                                and y["harness"] == z["harness"]
                                for y in subset
                            ),
                            "harness drift",
                        )
                        judged[z["id"]] = (z["pass"], z["grade"])
                if judged:
                    check(
                        set(judged) == {z["position"] for z in subset}
                        and x["score"]
                        == sum(q for q, h in judged.values()) / len(judged),
                        "original detail",
                    )
                for y in subset:
                    val, grade = judged.get(y["position"], (None, None))
                    y[key] = int(val) if val != None else None
                    y[key + "_status"] = x["status"]
                    y[key + "_grade"] = grade
    emit_csv("originals.csv", positions)
    emit_csv("roster.csv", cards)
    emit_csv("ledger.csv", rows)
    emit_csv("leaderboard.csv", main)
    emit_csv("by-group.csv", tracks)
    emit_csv("paired.csv", pairs)
    emit_csv("common.csv", paired)
    emit_file("receipts.json", pack(audit) + "\n")
    emit_file("summary.json", pack(out) + "\n")
    board = [
        "# XinBench 5.0 实测快照",
        "",
        f"{ts}　·　已冻结 {len(cards)}/100 题　·　按题面、模型和模式去重。",
        "",
        "| 模型 | 模式 | 得分 / 已定 | 复用定分 | 新测定分 | 作答或判分中 | 未发 | 隔离或待核 |",
        "|---|---|---:|---:|---:|---:|---:|---:|",
    ]
    for r in main:
        board.append(
            "| "
            + " | ".join(
                map(
                    str,
                    [
                        r["model"],
                        MODE[r["mode"]],
                        show(r),
                        r["reused"],
                        r["new"],
                        r["active"],
                        r["waiting"],
                        r["held"],
                    ],
                )
            )
            + " |"
        )
    board += [
        "",
        "仅对两边都有正式判决的相同题目做下列配对。覆盖未齐时不排总名次。",
        "",
        "| 比较 | 左侧 | 右侧 | 共同题数 | 左得分 | 右得分 | 左高 | 持平 | 右高 |",
        "|---|---|---|---:|---:|---:|---:|---:|---:|",
    ]
    board.extend("| " + " | ".join(map(str, r.values())) + " |" for r in paired)
    board += [
        "",
        "## 各组已定成绩",
        "",
        "| 组别 | 题数 | Astra 闭卷 | Astra Agent | GLM 闭卷 | GLM Agent |",
        "|---|---:|---:|---:|---:|---:|",
    ]
    for k, name in CATS.items():
        a = [r for r in tracks if r["group"] == k]
        if a:
            board.append(
                "| " + " | ".join([name, str(a[0]["n"]), *map(show, a)]) + " |"
            )
    board += [
        "",
        "分母表示已定题数。历史缺卷、环境故障及未派发均留空。Astra 的 4.0 闭卷缺卷仍保留待定，历史补测另计。复用记录来自冻结的 3.0、4.0.1 和 Chip-Max 相同输入，保留原指令差异。",
        "",
        "[模式与难度](模式分析.md) · [历史原判映射](originals.csv) · [全表](ledger.csv) · [同题对照](paired.csv) · [原始指纹](roster.csv) · [新测收据摘要](receipts.json)",
    ]
    emit_file("实测进度.md", "\n".join(board) + "\n")
    if (HERE / "dashboard.html.in").exists():
        emit_file(
            "index.html",
            (HERE / "dashboard.html.in")
            .read_text()
            .replace("/*PAYLOAD*/", pack(out).replace("<", "\\u003c")),
        )
    print(ts, len(cards), out["summary"], flush=True)


if __name__ == "__main__":
    report()
