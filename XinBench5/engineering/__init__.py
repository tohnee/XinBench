"""XinBench 5.0 public-only engineering feedback. Standard library, no execution of submissions."""

import hashlib
import json
from pathlib import Path

SOURCE = Path(__file__).with_name("questions.jsonl")
INPUT_SHA256 = "9b18d899f9ab8e28bc2875057c36ca04c404f20a00409713b11158550adf86c8"


def tasks():
    """Return the original five prompts after checking exact UTF-8 bytes."""
    data = SOURCE.read_bytes()
    if hashlib.sha256(data).hexdigest() != INPUT_SHA256:
        raise RuntimeError("Question file differs from frozen input")
    return [json.loads(line) for line in data.splitlines()]


def _require(ok):
    if not ok:
        raise ValueError("Invalid candidate")


def _unique(pairs):
    d = dict(pairs)
    _require(len(d) == len(pairs))
    return d


def _reject(_):
    raise ValueError("Integer JSON only")


def _integers(v, n, lo, hi):
    return (
        type(v) is list
        and len(v) == n
        and all(type(x) is int and lo <= x <= hi for x in v)
    )


def _result(value, feedback):
    return {"pass": value, "feedback": feedback}


def _lite(issue, a, prompt):
    # Only the indices requested by the public probes are checked.
    examples = json.loads(prompt.splitlines()[-2])
    _require(type(a.get("audit")) is list and len(a["audit"]) == len(examples))
    if issue == "LD-475":
        _require(set(a) == {"read", "write", "merge", "audit"})
        for name in ("read", "write", "merge"):
            _require(_integers(a[name], 8 if name == "merge" else 4, 0, 1))
        ok = all(a["read"][j] and a["write"][j] == j % 2 for j in (0, 3))
        for j in (1, 6):
            observed = (j >> 1) & 1 if j & 4 else j & 1
            ok = ok and a["merge"][j] == observed
    elif issue == "LD-491":
        _require(set(a) == {"on", "off", "phase", "audit"})
        _require(type(a["phase"]) is int and a["phase"] in (0, 1))
        _require(
            _integers(a["on"], 4, 0, 3)
            and _integers(a["off"], 4, 0, 3)
            and not a["off"][2]
        )
        ok = True
        for field, c in [("on", 1), ("off", 0)]:
            count = sum(x * y for x, y in zip(a[field], [2, 2, c, 1]))
            ok = ok and count == 4 + c
    else:
        _require(set(a) == {"next", "audit"} and _integers(a["next"], 8, 0, 1))
        ok = all(
            a["next"][j] == int(bool(j & 2 or (j & 1 and not j & 4))) for j in (0, 2, 5)
        )
    return _result(
        ok,
        "仅验证补丁格式及部分局部向量，未核验 audit 或运行终验"
        if ok
        else "局部逻辑向量不符",
    )


def _axi(a, ps):
    _require(
        set(a) == {"plans"} and type(a["plans"]) is list and len(a["plans"]) == len(ps)
    )
    for i, (pool, x) in enumerate(zip(ps, a["plans"])):
        n = pool["n"]
        masks = [int(v, 16) for v, _ in pool["rows"]]
        _require(type(x) is dict and set(x) == {"detect", "diagnose", "codes"})
        for field in ("detect", "diagnose"):
            plan = x[field]
            _require(
                type(plan) is list
                and 0 < len(plan) <= len(masks)
                and _integers(plan, len(plan), 0, len(masks) - 1)
                and sorted(set(plan)) == plan
            )
            signatures = [
                sum(((masks[j] >> f) & 1) << k for k, j in enumerate(plan))
                for f in range(n)
            ]
            if 0 in signatures or (field == "diagnose" and len(set(signatures)) != n):
                return _result(False, f"池{i}的{field}未满足覆盖或区分")
        _require(_integers(x["codes"], n, 1, 2 ** len(masks) - 1))
        if x["codes"] != signatures:
            return _result(False, f"池{i}的诊断签名不符")
    return _result(True, "全部可行，最优性与平局顺序未判")


def _sdc(a, data):
    _require(
        set(a) == {"edits", "reset"}
        and type(a["reset"]) is int
        and a["reset"] in (1, 2, 3)
    )
    _require(type(a["edits"]) is list and len(a["edits"]) <= 8)
    rows = data["rows"]
    prev = -1
    for edit in a["edits"]:
        _require(_integers(edit, 7, -5000, 800000))
        i, m, v, dm, dv, mode, exc = edit
        _require(
            prev < i < 8
            and min(m, v) >= 200000
            and max(abs(dm), abs(dv)) <= 5000
            and 0 <= mode <= 3
            and 0 <= exc <= 2
        )
        rows[i] = edit[1:]
        prev = i
    failures = []
    for i, ((m, v, _, _, mode, exc), (s, d, u, e)) in enumerate(
        zip(rows, data["calibration"])
    ):
        if (
            5 * (m + v) != 3 * s + 2 * u
            or 5 * (m - v) != 3 * d + 2 * e
            or mode not in (1, 2)
            or exc
        ):
            failures.append(i)
    return _result(
        not failures and a["reset"] != 1,
        f"标称点不符针号 {failures}，复位完整 {a['reset'] != 1}，未验斜率和最小性",
    )


def grade(id, answer: str, public: bool = False):
    """Return public feedback only when explicitly selected. Never infer a final verdict."""
    if public is not True:
        return _result(None, "公开发行版不提供终验。")
    try:
        by_id = {t["id"]: t["prompt"] for t in tasks()}
        _require(
            type(id) is str
            and id in by_id
            and type(answer) is str
            and 0 < len(answer) <= 16384
        )
        a = json.loads(
            answer,
            object_pairs_hook=_unique,
            parse_float=_reject,
            parse_constant=_reject,
        )
        _require(type(a) is dict)
        prompt = by_id[id]
        if id.startswith("LD-"):
            return _lite(id, a, prompt)
        raw = json.loads(prompt.splitlines()[-1])
        if id == "AXI-DIAG":
            return _axi(a, raw)
        return _sdc(a, raw)
    except (ValueError, TypeError, RecursionError, OverflowError):
        return _result(False, "只接受规定字段、类型与范围的严格 JSON")
    except (OSError, RuntimeError) as exc:
        return _result(None, "环境或输入需复核 " + type(exc).__name__)
