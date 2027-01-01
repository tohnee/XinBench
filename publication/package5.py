"""Build the v5.0.0 public assets exclusively from verified release entries."""

from pathlib import Path
import hashlib
import re
import shutil
import subprocess
import sys
import zipfile
from urllib.parse import quote

ROOT = Path(__file__).resolve().parents[1]
TAG = "https://github.com/tohnee/XinBench/blob/v5.0.0/output/XinBench-5.0/"
PREFIX = "XinBench-5.0-"
E = ROOT / "output/XinBench-5.0"
X = ROOT / "XinBench5"
MANIFEST = ROOT / "publication/XinBench-5.0.sha256"


def digest(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def main():
    if len(sys.argv) != 2:
        raise SystemExit("Use package5.py DESTINATION, an empty or nonexistent folder.")
    dest = Path(sys.argv[1]).resolve()
    if dest.exists() and any(dest.iterdir()):
        raise ValueError("Destination is not empty")
    subprocess.run(
        [sys.executable, "-BS", str(ROOT / "publication/verify5.py")], check=True
    )
    dest.mkdir(exist_ok=True, parents=True)
    files = [
        ROOT / line.split("  ", 1)[1] for line in MANIFEST.read_text().splitlines()
    ] + [MANIFEST]

    def archive(title, base, content):
        with zipfile.ZipFile(dest / (PREFIX + title + ".zip"), "w") as z:
            for f in sorted(content):
                path = f.relative_to(base).as_posix()
                if f.is_symlink() or not f.is_file() or ".." in Path(path).parts:
                    raise ValueError("Untrusted path")
                entry = zipfile.ZipInfo(
                    PREFIX + title + "/" + path, date_time=(2027, 1, 1, 8, 0, 0)
                )
                entry.create_system = 3
                entry.external_attr = 0o100644 << 16
                z.writestr(
                    entry,
                    f.read_bytes(),
                    compress_type=zipfile.ZIP_DEFLATED,
                    compresslevel=9,
                )

    archive("Public", ROOT, files)
    archive("Results", E, [p for p in files if p.is_relative_to(E)])
    for n, t in [
        ("Astra63-Max.csv", "Astra63-Max.csv"),
        ("GLM54-Max.csv", "GLM54-Max.csv"),
        ("leaderboard.csv", "Leaderboard.csv"),
        ("catalog.csv", "Catalog100.csv"),
    ]:
        shutil.copyfile(E / n, dest / (PREFIX + t))
    for n, t in [
        ("index.html", "Questions58.html"),
        ("questions.jsonl", "Questions58.jsonl"),
    ]:
        shutil.copyfile(X / "public_exam" / n, dest / (PREFIX + t))

    # Standalone downloads have no neighboring files. Pin their links to the release.
    def url(name):
        if name.startswith("https://"):
            return name
        if "/" in name or not (E / name).is_file():
            raise ValueError(name)
        return TAG + quote(name)

    board = re.sub(
        'href="([^"]+)"',
        lambda m: 'href="' + url(m[1]) + '"',
        (E / "index.html").read_text(),
    )
    (dest / (PREFIX + "Dashboard.html")).write_text(board)
    for n, t in [("压力诊断.md", "Stress.md"), ("实测结论.md", "Report.md")]:
        report = re.sub(
            r"\]\(([^)]+)\)", lambda m: "](" + url(m[1]) + ")", (E / n).read_text()
        )
        (dest / (PREFIX + t)).write_text(report)
    listing = "".join(digest(p) + "  " + p.name + "\n" for p in sorted(dest.iterdir()))
    (dest / "SHA256SUMS").write_text(listing)
    print(listing, end="")


if __name__ == "__main__":
    main()
