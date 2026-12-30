"""One optional recovery worker, limited to a completed, unambiguous original timeout."""
from pathlib import Path
import argparse,json,os,subprocess,sys,time
from replay import HERE, OUT, SIL, source, stamp, need

def plan(k):
    for role in ("starter","oracle","submission"):
        path=OUT/k/("original.native."+role+".json")
        if not path.exists():return "wait"
        rec=source.load(path)
        need(rec["role"]==role and rec["id"]==k)
        if rec["status"]=="timeout" and rec.get("stage")=="timeout":
            return "strict_retry" if role=="submission" else "calibrate_extended"
        if rec["status"]!="verdict" or (role=="starter" and rec["grader_passed"] is not False) or (role=="oracle" and rec["grader_passed"] is not True):
            return "no_recovery"
    return "completed_original"

if __name__=="__main__":
    ap=argparse.ArgumentParser()
    ap.add_argument("case",choices=sorted(SIL))
    ap.add_argument("--wait",type=int,default=3000)
    a=ap.parse_args()
    k=a.case;end=time.monotonic()+a.wait
    while True:
        if (HERE/".stop-recovery").exists() or time.monotonic()>end:sys.exit(0)
        if list((OUT/k).glob("extended.*.json")):sys.exit(0)
        action=plan(k)
        if action=="wait":
            time.sleep(15);continue
        print(stamp(),k,action,flush=True)
        if action=="strict_retry":cmd=[HERE/"retry.py",k]
        elif action=="calibrate_extended":cmd=[HERE/"replay.py","--profile","extended",k]
        else:sys.exit(0)
        os.execv(sys.executable,[sys.executable,"-B",*map(str,cmd)])
