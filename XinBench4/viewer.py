"""Self-contained viewer generated from signed-off local counts; no remote services."""

from report import NAMES, TRACK, STATUS
from protocol import HERE, OUT, read, pack
from pathlib import Path


def build():
    data = read(OUT / "summary.json")
    rows = read(OUT / "evidence.json")
    src = read(HERE / "original/manifest.json")
    store = read(HERE / "original/snapshot.json")
    data.update(names=NAMES, tracks=TRACK, states=STATUS, archive=store["totals"])
    data["results"] = [
        {
            k: r[k]
            for k in (
                "id",
                "model",
                "suite",
                "mode",
                "title",
                "score",
                "status",
                "source",
                "probes",
                "tokens",
                "seconds",
                "supplement",
                "prompt",
            )
        }
        for r in rows
    ]
    g = {(r[0], r[1]): r[-1] for r in store["ledger"]}
    data["items"] = [
        dict(
            i=x["id"],
            n=[z["key"] for z in x["positions"]],
            l=x["lanes"],
            p=x["prior"],
            c=x["core"],
            v={v: [g[v, z["key"]] for z in x["positions"]] for v in NAMES},
        )
        for x in src["inputs"]
    ]
    (OUT / "index.html").write_text(
        (HERE / "viewer.html.in")
        .read_text()
        .replace("/*DATA*/", pack(data).replace("<", "\\u003c"))
    )


if __name__ == "__main__":
    build()
