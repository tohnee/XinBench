"""Monitor only completed records and publish an atomic report with no EDA calls."""
import argparse,json,time
from pathlib import Path
from report import build
from summarize import summarize, HERE, write

def publish():
    s=summarize()
    text=build(s)
    path=HERE/"README.md"
    temp=path.with_suffix(".new")
    temp.write_text(text)
    temp.replace(path)
    write(HERE/"summary.json",s)
    print(s["as_of"],s["counts"],flush=True)
    return s

def snapshot():
    return sorted((str(p),p.stat().st_mtime_ns) for p in (HERE/"records").glob("*/*.json"))

if __name__=="__main__":
    cli=argparse.ArgumentParser()
    cli.add_argument("--seconds",type=int,default=0)
    a=cli.parse_args()
    end=time.monotonic()+a.seconds
    old=None
    while True:
        files=snapshot()
        if not files==old:
            s=publish();old=files
            if not s["counts"]["pending"]["n"]:break
        if time.monotonic()>=end:break
        time.sleep(10)
