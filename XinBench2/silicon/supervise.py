"""Read-only observer of our process-owned workspaces. Rebuild only from completed evidence.
This observer neither schedules model calls nor starts/stops EDA and guest processes.
"""
import argparse,datetime,hashlib,json,os,re,subprocess,sys,time
from pathlib import Path
ROOT=Path(__file__).resolve().parent
WATCH=ROOT/"monitor.json"
SAMPLES=ROOT/"physical-inputs.json"
def save(path,data):
    tmp=path.with_suffix(".writing-"+str(os.getpid()))
    tmp.write_text(json.dumps(data,ensure_ascii=False,sort_keys=True,indent=2)+"\n")
    tmp.replace(path)
def digest(data):
    return hashlib.sha256(data).hexdigest()
def stamp():
    return datetime.datetime.now().astimezone().isoformat(timespec="seconds")
def read(path,otherwise=None):
    if path.is_file():return json.loads(path.read_text())
    return otherwise
def snapshot():
    return sorted((p.name,p.parent.name,p.stat().st_mtime_ns) for p in (ROOT/"records").glob("*/*.json"))
def sample(old):
    now=[]
    for p in sorted((ROOT/".work").glob("case_*-*")):
        k=p.name.split("-")[0]
        row=dict(id=k,workspace_sha256=digest(p.name.encode()),finished_seeds=[])
        if not p.is_dir() or p.is_symlink():continue
        try:
            for f in sorted((p/"logs").glob("result_seed_*.json")):
                v=read(f,{})
                row["finished_seeds"].append(dict(seed=f.stem.split("_")[-1],verdict=v.get("verdict"),stage=v.get("stage")))
            row["phase"]="preparing_or_front_end"
            for f in (p/"solution").glob("*/*.tcl"):
                if f.is_symlink() or not f.resolve().is_relative_to(p) or f.name not in ("flow.tcl","pnr.tcl"):continue
                row["phase"]="pnr"
                row["pnr_script_age_s"]=round(time.time()-f.stat().st_mtime)
                if f.name!="flow.tcl":continue
                m=f.parent/"mapped.v"
                if m.is_symlink() or not m.is_file() or not m.resolve().is_relative_to(p):continue
                token=digest(f.parent.name.encode())
                if token not in old:
                    raw=f.read_bytes()
                    if not raw.endswith(b"\n") or b"write_def" not in raw:continue
                    old[token]=dict(id=k,workspace_sha256=row["workspace_sha256"],observed=stamp(),
                        prior_seeds=row["finished_seeds"],tcl=digest(raw),
                        normalized_tcl=digest(raw.replace(str(f.parent).encode(),b"<WORK>")),
                        mapped=digest(m.read_bytes()))
                    save(SAMPLES,old)
        except (OSError,ValueError):continue
        now.append(row)
    return now
def command(script,*extra):
    t=subprocess.run([sys.executable,"-B",str(ROOT/script),*extra],cwd=ROOT,stdout=subprocess.PIPE,
                     stderr=subprocess.STDOUT,text=True,timeout=240)
    if t.returncode:raise RuntimeError(t.stdout[-480:])
    return t.stdout[-380:]
def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("--max-seconds",type=int,default=9000)
    opt=ap.parse_args()
    start=time.monotonic();last=None;quiet=0;status={"started":stamp()}
    samples=read(SAMPLES,{})
    while True:
        try:
            files=snapshot();jobs=sample(samples)
            quiet=0 if jobs else quiet+1
            status.update(updated=stamp(),active=jobs,records=len(files),state="observing")
            save(WATCH,status)
            if files!=last or any("receipt_status" not in r for r in read(ROOT/"summary.json",{"rows":[{}]})["rows"]):
                status.update(summary=command("report.py"));last=files
                status.pop("last_error",None)
                print(stamp(),len(files),len(jobs),flush=True)
            if quiet>=5:
                command("report.py")
                command("summarize.py","--audit")
                status.update(state="completed",updated=stamp(),active=[])
                save(WATCH,status);break
        except Exception as exc:
            status.update(updated=stamp(),last_error=str(exc)[:600],state="retrying")
            save(WATCH,status)
            print(stamp(),"observer will retry",str(exc)[-180:],flush=True)
        if time.monotonic()-start>=opt.max_seconds:
            status.update(state="observation_timeout",updated=stamp())
            save(WATCH,status);break
        time.sleep(15)
if __name__=="__main__":main()
