"""Re-run imported GLM and DeepSeek submissions only in the original offline validators."""

from concurrent.futures import ThreadPoolExecutor
from protocol import HERE, ROOT, OUT, PRIV, sha, pack, read, put
from original.adapter import grade
from report import need


def check(r):
    h = r["prompt"]
    v = r["model"]
    d = ROOT / "private-dram/chipmax-20261227" / v
    receipt = read(d / (h + ".response"))
    need(sha(pack(receipt)) == r["response"] and receipt["status"] == "ok")
    q = read(d / (h + ".request"))
    need(sha(pack(q)) == r["request"] and q["effort"] == "max")
    path = PRIV / "replay" / v / (h + ".json")
    if path.is_file():
        return read(path)
    g = grade(r["id"], receipt["text"], False)
    proof = dict(
        model=v,
        id=r["id"],
        request=r["request"],
        response=r["response"],
        answer=sha(receipt["text"]),
        expected=r["pass"],
        replayed=g.get("pass"),
        positions=g.get("positions", []),
    )
    proof["matched"] = g["pass"] == r["pass"] and {
        a["id"]: a["pass"] for a in proof["positions"]
    } == {a["id"]: a["pass"] for a in r["positions"]}
    print(v, r["id"], proof["matched"], flush=True)
    if proof["matched"]:
        put(path, proof, True)
    return proof


def main():
    items = [
        r
        for r in read(HERE / "original/reuse.json")
        if r["model"] in ("glm54", "deepseek") and r["submitted"]
    ]
    with ThreadPoolExecutor(3) as pool:
        out = list(pool.map(check, items))
    need(len(out) == 9 and all(r["matched"] for r in out))
    put(OUT / "original_replay_glm_ds.json", dict(model_requests=0, results=out))


if __name__ == "__main__":
    main()
