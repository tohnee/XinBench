"""Offline SEM audit. Run python3 -IB tests/check_pixels.py [--xml PMC7101372.xml].
A local Europe PMC full-text XML can additionally verify the published source values.
The -IBS path decodes PNGs using only the standard library, checking the frozen TIFF
digests. With Pillow installed, -IB additionally decodes every original TIFF directly.
"""

import argparse
import ast
import io
import json
import math
import re
import statistics
import struct
import sys
import zlib
from fractions import Fraction as Q
from pathlib import Path
from xml.etree import ElementTree

sys.path.insert(0, str(Path(__file__).resolve().parent))
from independent import ROOT, agree, digest, load, require

try:
    from PIL import Image
except ImportError:
    Image = None
STAGE = ROOT / "lab/data/sem"
BATH = ROOT / "semraw/BATH-00726"
LOCK = "97f70b428c1e670da61a5735cc53ba072d23d8656b17a8d74ff23d0923d337da"
XML = "14baf642266921a2f885d1c151de36a5b9c54f97345ec2562a49b4f01535b0d5"
ORDER = [
    ["1.b", "1.i"],
    ["3.a_low_inset", "3.b_low_inset"],
    ["3.a_up_inset", "3.b_up_inset"],
    ["1.a", "1.f"],
    ["1.e"],
    ["4.a_inset"],
]
# Direct transcription of Table 1 and Fig. 3 of Coulon et al. (2020), DOI 10.1038/s41598-020-62539-1.
DEPTH = {"1.a": 550, "1.b": 3000, "1.f": 700, "1.i": 5900}
PITCH = [1500, 500]
ETCH = [2350, 2400]
HOURS = [1, 2]


def publication(xml):
    labels = load(BATH / "source_labels.json")
    require(
        labels["xml_sha256"] == XML
        and labels["paper_doi"] == "10.1038/s41598-020-62539-1",
        "paper provenance",
    )
    for p, v in DEPTH.items():
        data = labels["images"]["Figure" + p + ".png"]["paper"]
        require(
            data["reported_depth_nm"] == v and data["duration_min"] == 60,
            "Table 1 label " + p,
        )
    for i in (0, 1):
        for panel in (ORDER[1][i], ORDER[2][i]):
            data = labels["images"]["Figure" + panel + ".png"]["paper"]
            require(
                [
                    data["pitch_nm"],
                    data["reported_depth_approx_nm"],
                    data["duration_min"],
                ]
                == [PITCH[i], ETCH[i], 60 * HOURS[i]],
                "Fig3 label " + panel,
            )
    if xml is not None:
        raw = xml.read_bytes()
        require(digest(raw) == XML, "XML checksum")
        r = ElementTree.fromstring(raw)
        require(
            labels["paper_doi"] in [q.text for q in r.findall(".//article-id")], "DOI"
        )
        (t,) = [
            q for q in r.findall(".//table-wrap") if q.findtext("label") == "Table 1"
        ]
        by_panel = {
            z[0]: z
            for tr in t.findall(".//tr")
            if (z := ["".join(s.itertext()) for s in tr.findall("td")])
        }
        for p, v in DEPTH.items():
            require(int(by_panel[p][5]) == v, "XML " + p)
        (fig,) = [q for q in r.findall(".//fig") if q.findtext("label") == "Figure 3"]
        text = " ".join("".join(fig.find("caption").itertext()).split())
        entries = re.findall(
            r"\(([ab])\) ([\d.]+) (µm|nm) pitch after (\d+) h SATE \(~([\d.]+) µm etch depth\)",
            text,
        )
        require(len(entries) == 2, "Figure 3 numeric observations")
        for i, (name, pitch, unit, h, d) in enumerate(entries):
            require(
                name == "ab"[i]
                and Q(pitch) * (1000 if unit == "µm" else 1) == PITCH[i]
                and int(h) == HOURS[i]
                and Q(d) * 1000 == ETCH[i],
                "cross-check XML Fig 3",
            )
        print("OK published XML, Table 1 and Fig.3")
    else:
        print(
            "OK local Table 1 and Fig.3 transcription; supply --xml for publisher XML check"
        )


def png_rgba(b, w, h):
    # Non-interlaced RGBA8. Reconstruct PNG filter prediction independently of Pillow.
    require(
        b[:8] == b"\x89PNG\r\n\x1a\n"
        and struct.unpack_from(">IIBBBBB", b, 16) == (w, h, 8, 6, 0, 0, 0),
        "PNG layout",
    )
    data = bytearray()
    offset = 8
    while offset < len(b):
        n, tag = struct.unpack_from(">I4s", b, offset)
        payload = b[offset + 8 : offset + 8 + n]
        require(
            zlib.crc32(tag + payload) == struct.unpack_from(">I", b, offset + 8 + n)[0],
            "chunk CRC",
        )
        if tag == b"IDAT":
            data.extend(payload)
        offset += 12 + n
    source = io.BytesIO(zlib.decompress(bytes(data)))
    stride = 4 * w
    prior = bytearray(stride)
    result = bytearray()
    for _ in range(h):
        kind = source.read(1)[0]
        line = bytearray(source.read(stride))
        require(kind <= 4 and len(line) == stride, "scanline")
        if kind:
            for i in range(stride):
                a = line[i - 4] if i >= 4 else 0
                b0 = prior[i]
                c = prior[i - 4] if i >= 4 else 0
                if kind == 1:
                    pred = a
                elif kind == 2:
                    pred = b0
                elif kind == 3:
                    pred = (a + b0) // 2
                else:
                    pa = abs(b0 - c)
                    pb = abs(a - c)
                    pc = abs(a + b0 - 2 * c)
                    pred = a if pa <= pb and pa <= pc else b0 if pb <= pc else c
                line[i] = (line[i] + pred) % 256
        result.extend(line)
        prior = line
    require(source.read() == b"", "unexpected extra data")
    return bytes(result)


def assets(rows, public):
    files = {f["png"]: f for f in load(BATH / "manifest.json")["files"]}
    red = {}
    for i, (row, pub) in enumerate(zip(rows, public, strict=True)):
        require([x["panel"] for x in row["assets"]] == ORDER[i], "panel order")
        require(
            (row["id"], row["prompt"]) == (pub["id"], pub["prompt"]), "frozen question"
        )
        for a, b in zip(row["assets"], pub["images"], strict=True):
            panel = a["panel"]
            fname = "Figure" + panel + ".png"
            m = files[fname]
            path = BATH / "png" / fname
            require(
                ROOT / a["file"] == path
                and b["file"] == "inputs/" + a["sha256"] + ".png",
                "published asset path",
            )
            payload = path.read_bytes()
            require(
                digest(payload) == m["png_sha256"] == a["sha256"] == b["sha256"]
                and (ROOT / "lab" / b["file"]).read_bytes() == payload,
                "PNG " + panel,
            )
            original = BATH / "tiff" / m["name"]
            require(
                digest(original.read_bytes()) == m["sha256"]
                and m["name"] == path.stem + ".tif",
                "TIFF SHA",
            )
            w, h = m["width"], m["height"]
            rgba = png_rgba(payload, w, h)
            require(digest(rgba) == m["pixel_sha256"], "archived pixel hash")
            if Image is not None:
                with Image.open(original) as im:
                    require(
                        im.mode == "RGBA"
                        and im.size == (w, h)
                        and im.tobytes() == rgba,
                        "TIFF pixels " + panel,
                    )
            red[panel] = [rgba[r * 4 * w : (r + 1) * 4 * w : 4] for r in range(h)]
    require(len(red) == 10, "ten distinct inputs")
    print(
        "OK 10 assets: lock -> public SHA -> source PNG -> RGBA -> original TIFF",
        "direct pixel comparison" if Image else "manifest pixel + file hashes",
        flush=True,
    )
    return red


def connected(lines):
    # Horizontal run-lengths; merge adjacent scanlines touching vertically or diagonally.
    width = len(lines[0])
    parents = []
    runs = []
    above = []

    def find(a):
        while parents[a] != a:
            parents[a] = parents[parents[a]]
            a = parents[a]
        return a

    for y, scan in enumerate(lines):
        here = []
        for hit in re.finditer(rb"[\x00-\x2c]+", scan):
            l, r = hit.span()
            idx = len(parents)
            parents.append(idx)
            here.append((l, r, idx))
            runs.append((y, l, r))
            for a, b, j in above:
                if a <= r and l <= b:
                    parents[find(idx)] = find(j)
        above = here
    components = {}
    for i, (y, l, r) in enumerate(runs):
        v = components.setdefault(find(i), [0, 0, 0, False])
        n = r - l
        v[0] += n
        v[1] += n * (l + r - 1) // 2
        v[2] += n * y
        v[3] |= l == 0 or r == width or y in (0, len(lines) - 1)
    return sorted(
        (n, Q(x, n), Q(y, n))
        for n, x, y, boundary in components.values()
        if n >= 100 and not boundary
    )


def solve(red):
    d1, d2 = DEPTH["1.b"], DEPTH["1.i"]
    yield [d1, d2, round(100 * (Q(d2, d1) - 1))]
    yield [*PITCH, round(10 * Q(PITCH[0], PITCH[1]) ** 2)]
    rates = [Q(d, h) for d, h in zip(ETCH, HOURS)]
    yield [*map(round, rates), round(180000 * (1 / rates[1] - 1 / rates[0]))]
    shallow = [DEPTH["1.a"], DEPTH["1.f"]]
    yield [*shallow, sum(n for n, v in enumerate(shallow, 1) if v >= 620)]
    for n, panel, end, span in [(5, "1.e", 399, 191), (6, "4.a_inset", 251, 125)]:
        holes = connected(red[panel][: end + 1])
        area = [q[0] for q in holes]
        d = [math.sqrt(4 * x / math.pi) * 2000 / span for x in area]
        print(
            "PIXEL",
            n,
            "8-connected areas",
            area,
            "min centroid",
            tuple(round(float(k), 3) for k in holes[0][1:]),
        )
        if n == 5:
            answer = [
                len(area),
                round(statistics.median(d)),
                round(max(d)),
                round(100 * (1 - Q(area[0], area[-1]))),
            ]
        else:
            require(area[0] < area[1], "ambiguous smallest hole")
            _, x, y = holes[0]
            answer = [
                len(area),
                1 + int(y >= 100) + int(y >= 175),
                round(x),
                round(min(d)),
                round(statistics.median(d)),
            ]
        yield answer, area


def frozen_grader(binding):
    # Only extract the pinned, side-effect-free arithmetic function; never import runner or dispatch.
    scope = {}
    for path, names in [
        (ROOT / "engine/common.py", {"unique", "bad", "parse"}),
        (ROOT / "lab/protocol.py", {"grade"}),
    ]:
        pinned = binding["code" if path.parent.name == "engine" else "extension"][
            path.name
        ]
        require(digest(path.read_bytes()) == pinned, "frozen code changed")
        fns = [
            f
            for f in ast.parse(path.read_bytes()).body
            if isinstance(f, ast.FunctionDef) and f.name in names
        ]
        require(len(fns) == len(names), "missing grade function")
        scope["json"] = json
        exec(compile(ast.Module(body=fns, type_ignores=[]), str(path), "exec"), scope)  # noqa: S102 - exact locked grade functions only
    return scope["grade"]


def boundaries(row, expected, judge):
    limits = list(map(int, re.findall(r"允许绝对误差 (\d+)", row["prompt"])))
    agree(limits, row["tolerances"], "displayed tolerances")
    require(
        len(expected) == len(limits)
        and "含端点" in row["prompt"]
        and judge(row, json.dumps(expected))["passed"],
        "reference",
    )
    for i, t in enumerate(limits):
        for sign in (-1, 1):
            for delta in (t, t + 1):
                trial = expected.copy()
                trial[i] += sign * delta
                actual = judge(row, json.dumps(trial))
                require(
                    actual["passed"] == (delta == t)
                    and actual["fields"]
                    == [(k != i or delta == t) for k in range(len(expected))],
                    "boundary test",
                )
    return 4 * len(expected)


def main(xml):
    lock = load(STAGE / "lock.json")
    b = lock["binding"]
    require(digest(b) == lock["digest"] == LOCK and b["stage"] == "sem", "SEM lock")
    rows = load(STAGE / "key.json")
    public = load(STAGE / "questions.json")
    require(
        digest(rows) == b["key"]
        and digest(public) == b["public"]
        and [q["id"] for q in rows] == b["ids"]
        and len(rows) == 6,
        "frozen inputs",
    )
    publication(xml)
    grade = frozen_grader(b)
    red = assets(rows, public)
    checks = 0
    for n, (row, calc) in enumerate(zip(rows, solve(red), strict=True), 1):
        if n >= 5:
            calc, area = calc
            agree(area, row["areas"], "contour areas")
        agree(calc, row["answer"], row["id"])
        checks += boundaries(row, calc, grade)
        print(row["id"], "OK", calc, "tolerance", row["tolerances"])
    print(
        "OK 6/6 keys and",
        checks,
        "inclusive/one-unit-outside boundary checks. No responses read.",
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--xml", type=Path)
    main(p.parse_args().xml)
