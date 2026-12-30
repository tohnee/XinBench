"""Replay returned original answers above the limit, separately from official grades."""
from protocol import OUT, RUN, RULES, read, put, sha


def replay():
    path = OUT / "overbudget_diagnostic.json"
    prior = {x["receipt"]: x for x in read(path)} if path.exists() else {}
    rows = []
    for f in sorted(RUN.glob("*/*/*/receipt.json")):
        r = read(f)
        if r["suite"] != "original" or r["status"] != "over_budget" or not r.get("answer"):
            continue
        tag = sha(f.read_bytes())
        g = read(f.with_name("grade.json"))
        if (g["receipt"] != tag or g["pass"] is not False
                or sha(r["answer"]) != r["answer_sha256"]
                or not (r["usage"]["totalTokens"] > RULES["total_tokens"]
                        or r["usage"]["outputTokens"] > RULES["output_tokens"])):
            raise ValueError("inconsistent protocol-only rejection")
        row = dict(model=r["model"], mode=r["mode"], id=r["id"], receipt=tag,
                   answer=r["answer_sha256"], tokens=r["usage"]["totalTokens"],
                   public_probes=len(r["probes"]), decision=r["status"],
                   official=False, model_requests=0)
        old = prior.get(tag)
        if old and old["result"]["pass"] is not None:
            if any(old[k] != v for k, v in row.items()):
                raise ValueError("offline replay drift")
            row["result"] = old["result"]
        else:
            from original.adapter import grade
            result = grade(r["id"], r["answer"], False)
            row["result"] = {k: result[k] for k in ("status", "pass", "positions") if k in result}
        rows.append(row)
    if not set(prior).issubset({row["receipt"] for row in rows}):
        raise ValueError("missing previous receipt")
    put(path, rows)
    return rows


if __name__ == "__main__":
    for item in replay():
        print(item["id"], item["decision"], item["tokens"], item["result"]["pass"])
