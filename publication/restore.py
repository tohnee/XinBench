"""Rebuild the embedded historical archive in a Git checkout, with byte-level verification."""
import argparse, hashlib, json, os, shutil, tempfile, urllib.request, zipfile, zlib
from pathlib import Path

HERE=Path(__file__).resolve().parent
ROOT=HERE.parent
DATA=json.loads((HERE/'zip-metadata.json').read_text())
OUT=ROOT/'XinBench3/archive/XinBench-2.0-Public.zip'
URL='https://github.com/tohnee/XinBench/releases/download/v2.0.0/'+OUT.name
EXPECTED='7eda0c96ae587c2c257ba860ce79749ceb7867fd0b6c9057a834d716c089afd2'

def digest(file):
    with file.open('rb')as f:return hashlib.file_digest(f,'sha256').hexdigest()

def reconstruct(tmp):
    with zipfile.ZipFile(tmp,'w')as z:
        for name,*fields in DATA['files']:
            path=(ROOT/name).resolve(strict=True)
            if not path.is_relative_to(ROOT/'XinBench2'):raise ValueError(name)
            content=path.read_bytes()
            if hashlib.sha256(content).hexdigest()!=fields[-1]:raise ValueError('changed input '+name)
            info=zipfile.ZipInfo(name,tuple(fields[:6]))
            info.external_attr=fields[6];info.create_system=3
            z.writestr(info,content,compress_type=zipfile.ZIP_DEFLATED,compresslevel=5)

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--fetch',action='store_true',help='download and verify the v2.0.0 public asset instead of using local compression')
    args=parser.parse_args()
    if OUT.exists():
        if digest(OUT)!=EXPECTED:raise SystemExit('Existing archive differs. Preserve and inspect it before restoring.')
        print(OUT.name,'already verified');return
    OUT.parent.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=OUT.parent)as tmpdir:
        tmp=Path(tmpdir)/OUT.name
        if args.fetch:
            with urllib.request.urlopen(URL,timeout=180)as response,tmp.open('xb')as dst:shutil.copyfileobj(response,dst)
        else:reconstruct(tmp)
        if digest(tmp)!=EXPECTED:
            raise SystemExit('Archive digest mismatch. Local zlib '+zlib.ZLIB_RUNTIME_VERSION+
                ', original '+DATA['zlib']+'. Use --fetch for the verified release copy.' if not args.fetch else 'Invalid download hash')
        os.link(tmp,OUT)
    print(EXPECTED,OUT.name)
if __name__=='__main__':main()
