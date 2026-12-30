"""Write locally authorized exam-only prompts. Does not read private answers or labels."""

import os, hashlib, json
from protocol import HERE, PRIV, SUITES, read, available, put, pack, sha
from original.adapter import tasks


def export():
    os.umask(0o077)
    dest = PRIV / "exam"
    dest.mkdir(exist_ok=True, parents=True)
    manifest = {"local_use_only": True, "sets": {}}

    def save(name, items, n):
        path = dest / (name + ".jsonl")
        rows = [dict(id=t["id"], lane=t["lane"], prompt=t["prompt"]) for t in items]
        if (
            len(rows) != n
            or len(set(r["id"] for r in rows)) != n
            or len(set(sha(r["prompt"]) for r in rows)) != n
        ):
            raise ValueError("count mismatch")
        raw = "".join(pack(r) + "\n" for r in rows).encode()
        if path.exists():
            if path.read_bytes() != raw:
                raise ValueError("existing file differs " + name)
        else:
            with path.open("xb") as f:
                f.write(raw)
        manifest["sets"][name] = dict(n=n, sha256=sha(raw), bytes=len(raw))
        return {t["id"]: sha(t["prompt"]) for t in rows}

    main = save(
        "main25",
        [
            t
            for s in ["original", "control", "physical", "empirical"]
            for t in available(s).values()
        ],
        25,
    )
    stress = save("stress2", available("stress").values(), 2)
    cat = save("archive932", tasks(full=True), 932)
    for i, h in cat.items():
        if i in main and main[i] != h:
            raise ValueError("collision")
    full = main | stress | cat
    if not (
        len(main.keys() & cat.keys()) == 11
        and len(full) == len(set(full.values())) == 948
    ):
        raise ValueError("union")
    prior = read(HERE / "original/manifest.json")
    manifest.update(
        unique_across_sets=len(full),
        prior_overlaps=sum(t["prior"] is not None for t in prior["inputs"]),
    )
    put(HERE / "exam_manifest.json", manifest)
    print(pack(manifest))


if __name__ == "__main__":
    export()
