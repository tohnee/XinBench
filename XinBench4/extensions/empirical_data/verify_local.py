"""Check frozen raw files and replay SmartMem feature extraction, without network access."""

import argparse
import json
import os
import struct
import sys
import tempfile
import zipfile
import zlib
from pathlib import Path
from build import PRIVATE, DRAM, HERE, sha


def read_pin(path, digest):
    blob = path.read_bytes()
    if sha(blob) != digest:
        raise ValueError("source drift: " + path.name)
    return blob


def verify(full=False):
    pins = json.loads((HERE / "manifest.json").read_bytes())
    manifest = json.loads(read_pin(PRIVATE / "source_manifest.json", pins["source_manifest_sha256"]))
    for name, info in manifest["files"].items():
        read_pin(DRAM / name, info["sha256"])
    for name, digest in manifest["partitions"].items():
        read_pin(PRIVATE / name, digest)
    # v18 source pulls in local modules with relative path checks.
    prev = Path.cwd()
    os.chdir(DRAM)
    sys.path.insert(0, str(DRAM.resolve() / "tools"))
    sys.dont_write_bytecode = True
    try:
        read_pin(
            Path("tools/v18/source.py"),
            "9d1f3cbcce153209a1d88c41e3c865e5f7338f40ba504ea0108135503f18329a",
        )
        from v18.source import reduce
    finally:
        os.chdir(prev)
    slices = json.loads(
        read_pin(
            DRAM / "data/v18/source.json",
            "e7c2ac54c6eb90129259088c52ff4054149cb81be5a42eca7977f1ccb5d6e41a",
        )
    )["ranges"]
    history = json.loads((DRAM / "vault/v18/history.json").read_bytes())
    queue = {r["id"]: r for r in history}
    if len(queue) != len(history):
        raise ValueError("duplicate cache member")
    checked = 0
    with tempfile.TemporaryFile(dir=PRIVATE) as f:
        for a, b, digest in json.loads((DRAM / "data/v6/field-lock.json").read_bytes())[
            "ranges"
        ]:
            f.seek(a)
            f.write(read_pin(DRAM / "vault/v6" / ("part-" + str(a)), digest))
        with zipfile.ZipFile(f) as archive:
            for stripe in range(8):
                sel = slices[stripe * 14 : (stripe + 1) * 14]
                buf = bytearray()
                for i, (start, size, digest) in enumerate(sel):
                    b = read_pin(DRAM / f"vault/v18/segment-{stripe}-{i}", digest)
                    if len(b) != size or start != sel[0][0] + len(buf):
                        raise ValueError("missing or partial slice")
                    buf.extend(b)
                group = []
                for member in archive.infolist():
                    offset = member.header_offset - sel[0][0]
                    if not (
                        0 <= offset <= len(buf) - 30
                        and member.filename.startswith("type_A/sn_")
                        and member.filename.endswith(".csv")
                    ):
                        continue
                    n, ext = struct.unpack_from("<HH", buf, offset + 26)
                    lo = offset + 30 + n + ext
                    hi = lo + member.compress_size
                    if hi > len(buf):
                        continue
                    if (
                        buf[offset : offset + 4] != b"PK\x03\x04"
                        or member.compress_type != 8
                        or member.flag_bits
                        or member.file_size >= 300_000_000
                        or buf[offset + 30 : offset + 30 + n]
                        != member.filename.encode()
                    ):
                        raise ValueError("unexpected ZIP member")
                    uid = sha(Path(member.filename).stem.encode())
                    r = queue.pop(uid)
                    if r["stripe"] != stripe:
                        raise ValueError("bad split mapping")
                    group.append((lo, hi, r, member))
                for i, (lo, hi, r, m) in enumerate(group):
                    if not full and i not in {0, len(group) // 2, len(group) - 1}:
                        continue
                    data = zlib.decompress(buf[lo:hi], -15)
                    if len(data) != m.file_size or zlib.crc32(data) != m.CRC:
                        raise ValueError("CRC mismatch")
                    replay = reduce(data)
                    if replay != {
                        k: v for k, v in r.items() if k not in ("id", "stripe")
                    }:
                        raise ValueError("feature mismatch")
                    checked += 1
                    del data
    if queue:
        raise ValueError("history entries not present in checked slices")
    return dict(
        verified_source_files=len(manifest["files"]),
        partitions=len(manifest["partitions"]),
        verified_segments=len(slices),
        mapped_members=len(history),
        replayed_members=checked,
        full=full,
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--full", action="store_true", help="decode and recompute every included member"
    )
    print(json.dumps(verify(parser.parse_args().full), sort_keys=True))
