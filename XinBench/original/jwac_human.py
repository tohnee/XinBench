"""Verify previously fetched public materials. No remote programs are executed."""

from pathlib import Path
import hashlib, csv, re, json, urllib.request, argparse, decimal, concurrent.futures

D = Path(__file__).resolve().parent / "jwac"
CACHE = Path("/private/tmp/xin-original")


def material(item, network=False):
    u = item["url"]
    if item.get("method") != "GET":
        return
    assert u.startswith("https://users.cs.utah.edu/~rajeev/jwac12/")
    dst = CACHE / (u.split("/")[-1] or "rules.html")
    if network and not dst.exists():
        with urllib.request.urlopen(u, timeout=25) as r:
            raw = r.read(2_000_000)
            assert hashlib.sha256(raw).hexdigest() == item["sha256"]
            dst.write_bytes(raw)
    raw = dst.read_bytes()
    assert (
        len(raw) == item["size"] and hashlib.sha256(raw).hexdigest() == item["sha256"]
    )


def rows():
    html = (CACHE / "results_table.html").read_text(encoding="latin1")
    groups = re.split(r"<table\s", html, flags=re.I)[1:]
    assert len(groups) == 4
    by_id = {}
    for field, g in zip(
        ["cycles", "edp_J_s", "pfp", "average_max_slowdown"], groups, strict=True
    ):
        items = re.findall(
            r'<tr><td align=center>\s*(\d+)\s*</td><td>\s*([.\dE+]+)\s*</td><td><a href="papers/paper_(\d+).pdf">\s*(.*?)\s*</a>',
            g,
            re.I,
        )
        assert len(items) == 8 and len(set(x[2] for x in items)) == 8
        for n, (rank, value, idx, title) in enumerate(items, 1):
            assert int(rank) == n
            r = by_id.setdefault(idx, dict(paper=idx, title=title))
            assert r["title"] == title
            r[field] = value
            r[field + "_rank"] = rank
    return list(by_id.values())


def audit(data):
    assert len(data) == 8 and len({r["paper"] for r in data}) == 8
    for field in ("cycles", "edp_J_s", "pfp", "average_max_slowdown"):
        ranked = sorted(data, key=lambda x: decimal.Decimal(x[field]))
        assert [int(x[field + "_rank"]) for x in ranked] == list(range(1, 9))
        print(field, ranked[0]["paper"], ranked[0][field])
    non_dominated = []
    for i in data:
        if not any(
            decimal.Decimal(d["cycles"]) < decimal.Decimal(i["cycles"])
            and decimal.Decimal(d["edp_J_s"]) < decimal.Decimal(i["edp_J_s"])
            for d in data
        ):
            non_dominated.append(i["paper"])
    assert set(non_dominated) == {"5", "2", "6"}
    print("cycles vs EDP nondominated:", non_dominated)


def main():
    p = argparse.ArgumentParser()
    p.add_argument(
        "--refresh",
        action="store_true",
        help="restore missing metadata and submitted source files into the local cache, no archive download",
    )
    p.add_argument(
        "--cache",
        action="store_true",
        help="verify every locally cached GET body against the original digest",
    )
    args = p.parse_args()
    anchors = json.loads((D / "anchors.json").read_text())
    assert (
        len([r for r in anchors if "/code/" in r["url"] and r.get("status") == 200])
        == 17
    )
    assert len([r for r in anchors if r.get("method") == "HEAD"]) == 3
    f = D / "human.csv"
    if args.cache or args.refresh:
        CACHE.mkdir(exist_ok=True)
        with concurrent.futures.ThreadPoolExecutor(4) as pool:
            list(pool.map(lambda x: material(x, args.refresh), anchors))
        raw = rows()
        if not f.exists():
            with f.open("w", newline="") as fp:
                w = csv.DictWriter(fp, fieldnames=list(raw[0]))
                w.writeheader()
                w.writerows(raw)
        assert list(csv.DictReader(f.open())) == raw
    audit(list(csv.DictReader(f.open())))


if __name__ == "__main__":
    main()
