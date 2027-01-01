"""Check official Zenodo exports. No inferred fallback data, no training or API calls."""
import argparse
import csv
import hashlib
import json
from pathlib import Path
import urllib.request

MD5={
    "x_train.csv":"65a5a9478c601ec8ed91b8f63fb29aa6",
    "x_valid.csv":"7d73cc1c6137112bd0d7475946282e1f",
    "y_train.csv":"7f6d34ba8ffb7b3490184fa6e1badd4c",
    "y_valid.csv":"4a6a5175050b860239a12ac6b5710fa6",
}
BASE="https://zenodo.org/records/11084332/files/"
RAW=Path(__file__).resolve().parents[2]/".operator/ion"


def main():
    cli=argparse.ArgumentParser()
    cli.add_argument("--download",action="store_true")
    args=cli.parse_args()
    report={}
    for name,expected in MD5.items():
        dest=RAW/name
        if not dest.is_file() and not args.download:
            raise FileNotFoundError(dest)
        data=dest.read_bytes() if dest.exists() else urllib.request.urlopen(BASE+name+"?download=1",timeout=120).read()
        if hashlib.md5(data).hexdigest()!=expected:
            raise ValueError(name+" does not match the Zenodo catalog")
        if not dest.exists():
            RAW.mkdir(parents=True,exist_ok=True)
            dest.write_bytes(data)
        with dest.open(encoding="utf-8-sig",newline="") as f:
            rows=csv.reader(f)
            header=next(rows)
            report[name]=dict(sha256=hashlib.sha256(data).hexdigest(),columns=header,n=sum(1 for _ in rows))
    for split in ("train","valid"):
        if report["x_"+split+".csv"]["n"]!=report["y_"+split+".csv"]["n"]:
            raise ValueError("unaligned arrays")
    print(json.dumps(report,indent=2))


if __name__=="__main__":
    main()
