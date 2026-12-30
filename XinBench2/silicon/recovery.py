"""Bounded, serial, native-only recheck. A started role can never be reissued here."""
import argparse, fcntl, json, os, time
from replay import (HERE, OUT, Path, execute, need, ref, setup, sha, source, stamp, write)
from toolchain import capture

TARGETS = {"case_25017":"starter","case_23010":"submission","case_23014":"submission","case_23013":"oracle"}
ROLES = ("starter","oracle","submission")
ROOT = HERE/"recovery"

def native_record(k,role):
    return OUT/k/f"original.native.{role}.json"

def extra(k,role):
    return OUT/k/f"original.recovery.{role}.json"

def permit(k,role):
    return ROOT/f"{k}.{role}.json"

def link(p):
    return {"path":str(p.relative_to(HERE)),"sha256":sha(p.read_bytes())}

def plan(k,role):
    boundary=ROLES.index(TARGETS[k])
    index=ROLES.index(role)
    need(boundary<=index,"already completed under the native deadline")
    attempt=native_record(k,TARGETS[k])
    blocked=source.load(attempt)
    need(blocked["status"]=="timeout" and blocked["stage"]=="timeout")
    controls={}
    for pos,r in enumerate(ROLES[:index]):
        p=native_record(k,r) if pos<boundary else extra(k,r)
        if r=="starter":
            v=source.load(p)
            need(v["status"]=="verdict" and v["stage"] in ("functional","behavior") and v["grader_passed"] is False)
        else:
            v=source.load(p)
            need(v["status"]=="verdict" and v["grader_passed"] is True and len(v["reward"]["seed_results"])==2)
        controls[r]=link(p)
    need(not any(native_record(k,r).exists() for r in ROLES[boundary+1:]))
    return dict(id=k,role=role,backend="native",profile="original",outer_seconds=1200,
                prior_timeout=link(attempt),controls=controls,original_runner=link(HERE/"replay.py"),
                toolchain=link(HERE/"toolchain.json"),recovery_runner=link(Path(__file__).resolve()))

def once(k,role,args):
    from summarize import verify_record
    meta,edits,c=args
    p=extra(k,role)
    if p.exists():
        v=source.load(p)
        verify_record(p,v,*args)
        print(stamp(),k,role,"record already present",flush=True)
        return v
    note=plan(k,role)
    data=edits if role=="submission" else ref(c,role)
    grant=permit(k,role)
    note.update(started=stamp(),loadavg=list(os.getloadavg()),input_sha256=source.seal(data))
    # Atomic one-shot reservation. A lost result after interruption remains spent.
    with grant.open("x") as f:
        json.dump(note,f,ensure_ascii=False,sort_keys=True,indent=2)
        f.write("\n");f.flush();os.fsync(f.fileno())
    row=dict(**meta,role=role,profile="original",backend="recovery",execution_backend="native",
             input_sha256=note["input_sha256"],started=note["started"],reservation=link(grant),
             runner_sha256=note["original_runner"]["sha256"],grader_passed=None)
    print(stamp(),k,role,"starting",note["loadavg"],flush=True)
    t=time.monotonic()
    try:
        execute(c,data,"original","native",row)
    except Exception as exc:
        row.update(status="infrastructure",error=type(exc).__name__+": "+str(exc)[:480])
    row.update(finished=stamp(),seconds=round(time.monotonic()-t,3),finish_loadavg=list(os.getloadavg()))
    need(not p.exists())
    write(p,row)
    print(stamp(),k,role,row["status"],row.get("stage"),row["grader_passed"],row["seconds"],row.get("error",""),flush=True)
    return row

def run(k):
    from summarize import bind,verify_record
    need(k in TARGETS)
    args=bind(k)
    need(args[1] is not None)
    boundary=ROLES.index(TARGETS[k])
    for role in ROLES[:boundary+1]:
        p=native_record(k,role)
        verify_record(p,source.load(p),*args)
    for role in ROLES[boundary:]:
        v=once(k,role,args)
        if v["status"]!="verdict":break
        if role=="starter" and (v["grader_passed"] is not False or v["stage"] not in ("functional","behavior")):break
        if role=="oracle" and v["grader_passed"] is not True:break

if __name__=="__main__":
    cli=argparse.ArgumentParser()
    cli.add_argument("cases",nargs="+",choices=tuple(TARGETS))
    opt=cli.parse_args()
    setup()
    need(capture()==source.load(HERE/"toolchain.json"),"binary or host drift")
    ROOT.mkdir(exist_ok=True)
    with (HERE/"toolchain.json").open("rb") as gate:
        fcntl.flock(gate,fcntl.LOCK_EX|fcntl.LOCK_NB)
        for k in opt.cases:run(k)
