"""Validate the exact offline dependency set. Explicit --download fetches missing pinned upstream archives only."""
import argparse,hashlib,json,os,subprocess,tempfile,urllib.request
from pathlib import Path
DATA=Path(__file__).resolve().parent
DB=Path(os.environ.get("DRAM_BENCH",DATA.parents[2]/"dram-bench")).resolve()
URLS={
    'vault/v12/timing/OpenHBM.tgz':'https://codeload.github.com/Netie-AI/OpenHBM/tar.gz/edd3e975bd81dfe272f72851273e46d3671dbf31',
    'vault/v6/pr481base.tgz':'https://codeload.github.com/enjoy-digital/litedram/tar.gz/eb6c39eff2f7a538503e9494c3b99be8b7c0a753',
    'vault/v6/pr481final.tgz':'https://codeload.github.com/enjoy-digital/litedram/tar.gz/4232944a8ce4b6049ae71745aa8d21e7f317d8f2',
    'vault/v7/DreamRAM.tgz':'https://codeload.github.com/harvard-acc/DreamRAM/tar.gz/5ba234cbe2c8b1460694917c7ae347d6c02a13ca',
}
def main():
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('--download',action='store_true')
    download=ap.parse_args().download
    if not (DB/'tools/v24/timing.py').is_file():raise SystemExit('Set DRAM_BENCH to the pinned DRAM-Bench tree.')
    status={}
    for name,h in json.loads((DATA/'evidence.json').read_text())['sha256'].items():
        p=DB/name
        if not p.exists() and download and name in URLS:
            p.parent.mkdir(parents=True,exist_ok=True)
            with urllib.request.urlopen(URLS[name],timeout=45) as f:
                raw=f.read(12_000_000)
            if hashlib.sha256(raw).hexdigest()!=h:raise SystemExit('archive checksum mismatch '+name)
            with p.open('xb') as f:f.write(raw)
        status[name]='missing' if not p.is_file() else ('match' if hashlib.sha256(p.read_bytes()).hexdigest()==h else 'changed')
    print(json.dumps(status,indent=2))
    if set(status.values())!={'match'}:raise SystemExit(1)
if __name__=='__main__':main()
