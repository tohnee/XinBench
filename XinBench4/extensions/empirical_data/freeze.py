"""Build a sealed local scorer from private reference policies fixed on calibration."""

from pathlib import Path
import hashlib
import json
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import empirical as em

REF = "0e074c6f3241ee5c4256be9d9b10c4cd792078158c1422f64ff2d0d7fa04474b"
# Full instructions are operator-side to avoid exposing the sampling design.
def specifications():
    return json.loads((em.PRIVATE / "spec.json").read_bytes())


def digest(data):
    return hashlib.sha256(data).hexdigest()


def save(path, x):
    data = (json.dumps(x, indent=2, ensure_ascii=False, sort_keys=True) + "\n").encode()
    if path.exists() and data != path.read_bytes():
        raise ValueError("frozen file drift: " + path.name)
    path.write_bytes(data)
    return digest(data)


def freeze():
    SPEC = specifications()
    raw = (em.PRIVATE / "reference.json").read_bytes()
    if digest(raw) != REF:
        raise ValueError("policy commitment drift")
    rules = json.loads(raw)
    cards, tasks, limits = {}, [], {}
    for name in em.NAMES:
        r = rules[name]
        w = em.parse(name, json.dumps({"w": r["w"]}))
        obs = em.score(name, w, em.load(name, "cal"))
        if not all(x <= b for x, b in zip(obs, r["max"], strict=True)):
            raise ValueError(name + " positive reference fails calibration")
        limits[name] = [
            x * r["ratio"] for x in em.score(name, w, em.load(name, "eval"))
        ]
        lane, prompt = SPEC[name]
        intro = '你只需要返回一个严格 JSON 对象 {"w":[数值,...]}，不得加说明、代码块或其他字段。不得调用私有数据。\n'
        suffix = (
            "\n所有损失越小越好。校准各项上限依次为 "
            + json.dumps(r["max"])
            + "。终验必须先满足全部校准上限，再在隔离数据上逐项不超过事先冻结的开发参考策略对应损失的 "
            + str(r["ratio"])
            + " 倍。比较容差 1e-12。P95 如涉及取升序第 ceil(.95*n) 个。"
        )
        tasks.append(dict(id="EMP-" + name, prompt=intro + prompt + suffix, lane=lane))
        cards[name] = dict(max=r["max"], ratio=r["ratio"], reference_sha256=REF)
    pin = save(em.PRIVATE / "limits.json", limits)
    for card in cards.values():
        card["limit_file_sha256"] = pin
    save(em.HERE / "cards.json", cards)
    data = (json.dumps(tasks, indent=2, ensure_ascii=False, sort_keys=True) + "\n").encode()
    if digest(data) != json.loads((em.HERE / "audit.json").read_bytes())["files"]["tasks.json"]:
        raise ValueError("private prompt digest mismatch")
    save(em.HERE / "tasks.json", tasks)


if __name__ == "__main__":
    freeze()
