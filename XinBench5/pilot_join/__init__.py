"""A standalone pilot. No network, model traffic or official ledger."""

import hashlib
import json
import os
from pathlib import Path
from threading import Lock

from .replay import PUBLIC, Invalid, parse, run


ID = "PJ-HBM-JOIN"
HERE = Path(__file__).resolve().parent
LOCKS = {
    "input.json": "7314d69b33308d4ac536cd597cce2b9abb5e5684cf45ece2bd746d2a11b59b8e",
    "contract.txt": "0eb3e4e754985f9b562a4ed5c5a3a98ced84851928bcdbedd481ed2027e0fe05",
    "events.json": "59efa2bf15ecac1bc912d8a2d5f4993f7c206aa3a76ad66de74cea49ec028640",
    "reference.json": "d23e900773719f3c301a483908206d6e6e01a4d9737030c552bfe5d310cfc572",
}


def read(folder, name):
    b = (folder / name).read_bytes()
    if hashlib.sha256(b).hexdigest() != LOCKS[name]:
        raise RuntimeError("pilot lock mismatch")
    return b.decode()


def tasks():
    prompt = read(HERE, "contract.txt") + read(HERE, "input.json")
    return [
        {
            "id": ID,
            "lane": "pilot-hbm",
            "title": "双工位封装补线、稳健配对与电测联排",
            "prompt": prompt,
        }
    ]


def reply(ok, text):
    return {"pass": ok, "feedback": text, "admitted": False, "official_score": None}


def grade(id, answer: str, public: bool = False):
    """Stateless verifier for a trusted harness. Use Session for probe metering."""
    if not public:
        return reply(None, "Pilot feedback only")
    if id != ID or type(public) is not bool:
        return reply(False, "无此试题或模式")
    try:
        data = json.loads(read(HERE, "input.json"))
        read(HERE, "contract.txt")
        try:
            obj = parse(answer)
            metric, _, _ = run(data, obj["plan"], PUBLIC)
        except Invalid as e:
            return reply(False, str(e))
        except (ValueError, OverflowError, RecursionError, TypeError):
            return reply(False, "仅接受工单、证书和指标组成的严格整数 JSON")
        if public:
            return reply(
                True,
                "静态约束通过。四种公开扰动下的合并峰值、工时和标称损耗为 "
                + str(metric)
                + "。未核证书及最优性。",
            )
        return reply(None, "Final verifier not distributed")
    except (OSError, RuntimeError, Invalid):
        return reply(None, "试验材料或独立验收异常，须复核")


class Session:
    """One in-memory session per trusted attempt. Do not expose the object to candidates."""

    def __init__(self, mode="agent"):
        if mode not in ("agent", "closed"):
            raise ValueError("mode")
        self._lock = Lock()
        self._probes = 6 if mode == "agent" else 0
        self._closed = False

    def probe(self, answer):
        with self._lock:
            if self._closed or self._probes == 0:
                return reply(False, "公开预算已耗尽或会话已关闭")
            self._probes -= 1
            return grade(ID, answer, True)

    def finish(self, answer):
        with self._lock:
            if self._closed:
                return reply(False, "终验已使用")
            self._closed = True
            return grade(ID, answer, False)
