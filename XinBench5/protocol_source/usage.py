"""Read sealed local receipts only. Count billed-risk contacts separately from positions."""

from core import (
    ROOT,
    OUT,
    PRIV,
    MODELS,
    MODES,
    RUN,
    check,
    key,
    read,
    pack,
    digest,
    now,
)
from report import emit_csv, emit_file, NAMES, MODE
from statistics import median
from math import ceil
from pathlib import Path
import collections, os


def percentile(a, p):
    return sorted(a)[ceil(p * len(a)) - 1] if a else None


def do():
    rows = []
    for m in MODELS:
        for v in MODES:
            for f in sorted((RUN / m / v).glob("*/receipt.json")):
                r = read(f)
                check(
                    r["model"] == m and r["mode"] == v and r["prompt"] == f.parent.name,
                    "ticket mismatch",
                )
                t = f.parent / "ticket.json"
                a = f.parent / "grade.json"
                check(
                    all(
                        r[k] == val
                        for k, val in read(t).items()
                        if k not in ("calls", "probes", "status")
                    ),
                    "receipt drift",
                )
                u = r.get("usage") or {}
                score = None
                if a.is_file():
                    verdict = read(a)
                    check(verdict["receipt"] == digest(f), "score mismatch")
                    score = float(verdict["pass"])
                rows.append(
                    {
                        "model": m,
                        "mode": v,
                        "id": r["id"],
                        "group": r["suite"],
                        "status": r["status"],
                        "score": score,
                        "started": r["started"],
                        "finished": r["finished"],
                        "seconds": r["seconds"],
                        "probes": len(r["probes"]),
                        "contacts": len(r["calls"])
                        if m == "glm54"
                        else int(bool(r.get("turn_sent"))),
                        "http_ok": sum(z.get("http") == 200 for z in r["calls"])
                        if m == "glm54"
                        else None,
                        "total_tokens": u.get("totalTokens"),
                        "output_tokens": u.get("outputTokens"),
                        "receipt": digest(f),
                    }
                )
    check(
        len({(x["model"], x["mode"], x["id"]) for x in rows}) == len(rows), "duplicates"
    )
    emit_csv("usage.csv", rows)
    doc = [
        "# XinBench 5.0 新增请求与预算审计",
        "",
        now() + "　·　只列已有终态收据的新增位置，排除复用、在途、原判工具与离线自测。",
        "",
        "| 模型 | 模式 | 题目位置 | 服务交互 | 已定 | 超预算 | token 有记录 | 累计 token | 输出 token | 时间中位数 s | P90 s | 最多试验 |",
        "|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]

    def line(a):
        return "| " + " | ".join(str(z) if z != None else "—" for z in a) + " |"

    for m in MODELS:
        for v in MODES:
            a = [x for x in rows if x["model"] == m and x["mode"] == v]
            u = [x for x in a if x["total_tokens"] != None]
            sec = [x["seconds"] for x in a]
            doc.append(
                line(
                    [
                        NAMES[m],
                        MODE[v],
                        len(a),
                        sum(x["contacts"] for x in a),
                        sum(x["score"] != None for x in a),
                        sum(x["status"] == "over_budget" for x in a),
                        len(u),
                        format(sum(x["total_tokens"] for x in u), ",") if u else None,
                        format(sum(x["output_tokens"] or 0 for x in u), ",")
                        if u
                        else None,
                        round(median(sec), 1) if sec else None,
                        round(percentile(sec, 0.9), 1) if sec else None,
                        max([x["probes"] for x in a], default=None),
                    ]
                )
            )
    doc += [
        "",
        "Astra 服务交互数按 turn/start 记录，GLM 按 HTTP 请求记录。Agent 单题可含多轮服务交互。两个接口计量语义不同，不能按 token 直接换算耗费、推理强度或服务商账单。墙钟包含启动及公开反馈，终验单独运行。P90 采用向上取整秩。",
        "",
        "## 新编 47 题的效率",
        "",
        "| 模型 | 模式 | 已定 | 满分 | 中位时间 s | 中位累计 token | 实际试验 | 6 次用满 |",
        "|---|---|---:|---:|---:|---:|---:|---:|",
    ]
    for m in MODELS:
        for v in MODES:
            a = [
                x
                for x in rows
                if x["model"] == m
                and x["mode"] == v
                and x["group"] not in ("legacy", "original")
                and x["score"] != None
            ]
            tokens = [x["total_tokens"] for x in a if x["total_tokens"] != None]
            doc.append(
                line(
                    [
                        NAMES[m],
                        MODE[v],
                        len(a),
                        sum(x["score"] == 1 for x in a),
                        round(median(x["seconds"] for x in a), 1) if a else None,
                        median(tokens) if tokens else None,
                        sum(x["probes"] for x in a),
                        sum(x["probes"] == 6 for x in a),
                    ]
                )
            )
    doc += [
        "",
        "[逐题新测用量](usage.csv) · [超预算离线复核](overtime.csv) · [全表](ledger.csv)",
        "",
        "超预算复核只使用已保留的完整终稿。无终稿时诊断留空，不替换首轮成绩。未决状态禁止自动重试。",
    ]
    emit_file("用量审计.md", "\n".join(doc) + "\n")
    print(len(rows), "receipts checked")


if __name__ == "__main__":
    os.umask(0o077)
    do()
