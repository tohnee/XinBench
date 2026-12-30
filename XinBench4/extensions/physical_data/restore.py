"""Checksum-only by default. Optional retrieval of fixed upstream files, never overwrites."""

from pathlib import Path
import argparse, hashlib, json, urllib.request

base = Path(__file__).resolve().parent
vault = base.parents[2] / "dram-bench/vault"
assets = json.loads((base / "sources.json").read_text())["sha256"]


def url(name):
    if name.startswith("v10/"):
        part = Path(name).stem
        return (
            "https://huggingface.co/datasets/jusjinuk/Rule2DRC/resolve/2e11260a7ef9f9fc77e4f935e5d9eb1266c1dff3/"
            + part
            + "/test-00000-of-00001.parquet"
        )
    if name.startswith("v11/place/"):
        return (
            "https://huggingface.co/datasets/fenggev566/PlaceReasoner-Bench/resolve/10492f7ceb75857ccfaa7a919ed60b25916d3fcc/"
            + name[len("v11/place/") :]
        )
    return (
        "https://raw.githubusercontent.com/fenggev56/PlaceReasoner-Beta/5a0c65b88f1931a4c3efb4d9c28f81251f296449/"
        + name[len("v11/B057/") :]
    )


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--download", action="store_true")
    fetch = ap.parse_args().download
    for rel, h in assets.items():
        path = vault / rel
        if not path.is_file() and fetch:
            with urllib.request.urlopen(url(rel), timeout=60) as r:
                raw = r.read(20000000)
            if hashlib.sha256(raw).hexdigest() != h:
                raise ValueError("download drift " + rel)
            path.parent.mkdir(exist_ok=True, parents=True)
            with path.open("xb") as f:
                f.write(raw)
        if hashlib.sha256(path.read_bytes()).hexdigest() != h:
            raise ValueError("source drift " + rel)
        print(rel, "OK")
