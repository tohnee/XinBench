"""Replay already-received answers against the original programs, without any provider."""

from concurrent.futures import ThreadPoolExecutor
import csv, hashlib, json
from adapter import ROOT, HERE, read, grade


def seal(x):
    return hashlib.sha256(
        json.dumps(
            x,
            ensure_ascii=False,
            sort_keys=True,
            separators=(",", ":"),
            allow_nan=False,
        ).encode()
    ).hexdigest()


def replay(item):
    folder = ROOT / "private-dram/chipmax-20261227"
    response = item["response"]
    expected = item["pass"]
    source = "first"
    positions = {p["id"]: p["pass"] for p in item["positions"]}
    if expected is None:
        path = ROOT / "output/Chip-Max-20261227/astra-supplement-8/positions.csv"
        with path.open(encoding="utf-8-sig") as f:
            rows = [
                t
                for t in csv.DictReader(f)
                if t["group"] == "supplement" and t["prompt"] == item["prompt"]
            ]
        if not rows or any(t["parent_request"] != item["request"] for t in rows):
            raise ValueError("unavailable original answer; no dispatch allowed")
        folder = folder / "astra-supplement-8"
        source = "supplement"
        response = rows[0]["response"]
        positions = {t["id"]: {"False": False, "True": True}[t["passed"]] for t in rows}
        expected = sum(positions.values()) / len(positions)
    rr = json.loads((folder / "astra" / (item["prompt"] + ".response")).read_text())
    if seal(rr) != response or rr["status"] != "ok":
        raise ValueError("response drift")
    result = grade(item["id"], rr["text"], False)
    actual = {x["id"]: x["pass"] for x in result.get("positions", [])}
    ok = result["pass"] == expected and actual == positions
    print(
        item["id"],
        source,
        ok,
        expected,
        result["pass"],
        [t["status"] for t in result.get("positions", [])],
        flush=True,
    )
    return dict(
        id=item["id"],
        source=source,
        response=response,
        expected=expected,
        matched=ok,
        result=result,
    )


def main():
    rows = [r for r in read("reuse.json") if r["model"] == "astra"]
    with ThreadPoolExecutor(2) as pool:
        results = list(pool.map(replay, rows))
    print("positions", sum(len(x["result"].get("positions", ())) for x in results))
    if all(r["matched"] for r in results):
        data = {"model": "astra", "requests": 0, "results": results}
        out = HERE / "offline-replay.json"
        if out.exists():
            # Tool logs and elapsed time may change. Check immutable output identities.
            reference = read(out.name)["results"]
            for fresh, stored in zip(results, reference, strict=True):
                if any(
                    fresh[k] != stored[k]
                    for k in ("id", "source", "response", "expected", "matched")
                ):
                    raise ValueError("replay disagreement")
                if fresh["result"]["answer"] != stored["result"]["answer"]:
                    raise ValueError("answer digest drift")
        else:
            with out.open("x") as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
                f.write("\n")
    else:
        raise RuntimeError("See unresolved verifier(s) above")


if __name__ == "__main__":
    main()
