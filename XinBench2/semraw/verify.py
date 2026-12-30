"""Offline, read-only validation of the downloaded TIFF files and converted PNG frames."""

import hashlib
import json
from pathlib import Path

from PIL import Image

H = Path(__file__).resolve().parent


def need(cond, name):
    if not cond:
        raise ValueError(name)


def sha(blob):
    return hashlib.sha256(blob).hexdigest()


def read(p):
    return json.loads(p.read_bytes())


def main():
    seen = set()
    for code, n in [("00696", 60), ("00726", 34)]:
        p = H / ("BATH-" + code)
        m = read(p / "manifest.json")
        need(m["file_count"] == len(m["files"]) == n and m["version"] == "1", code)
        need(
            {q.name for q in (p / "tiff").iterdir()} == {r["name"] for r in m["files"]},
            "tiff list",
        )
        size = 0
        for row in m["files"]:
            f = p / "tiff" / row["name"]
            need(
                f.stat().st_size == row["bytes"]
                and sha(f.read_bytes()) == row["sha256"],
                f,
            )
            need(
                row["license"] == "CC BY 4.0" and row["url"].startswith(m["source"]), f
            )
            with Image.open(f) as im:
                need(
                    im.format == "TIFF"
                    and im.size == (row["width"], row["height"])
                    and im.mode == row["mode"] == "RGBA"
                    and im.n_frames == 1,
                    f,
                )
                raw = im.tobytes()
                need(sha(raw) == row["pixel_sha256"] and sha(raw) not in seen, f)
                seen.add(sha(raw))
            size += row["bytes"]
            if "png" in row:
                fp = p / "png" / row["png"]
                need(
                    sha(fp.read_bytes()) == row["png_sha256"]
                    and fp.stat().st_size == row["png_bytes"],
                    fp,
                )
                with Image.open(fp) as im:
                    need(
                        im.format == "PNG"
                        and im.size == (row["width"], row["height"])
                        and im.mode == "RGBA"
                        and im.tobytes() == raw,
                        fp,
                    )
        print(
            code,
            n,
            "TIFFs",
            size,
            "bytes; unique RGBA pixel hashes verified",
            flush=True,
        )
    labels = read(p / "source_labels.json")["images"]
    need(
        set(labels)
        == {r["png"] for r in m["files"]}
        == {f.name for f in (p / "png").iterdir()},
        "binding",
    )
    need(
        len(labels) == 34
        and sum("tick_centres_estimate" in r for r in labels.values()) == 13,
        "labels",
    )
    print("OK 34 lossless PNG pairs, 34 panel metadata entries, 13 scale estimates")


if __name__ == "__main__":
    main()
