"""XinBench 2.0. Offline SiliconBench replay with frozen inputs and isolated EDA."""
import argparse, datetime, fcntl, hashlib, json, os, re, shutil, sys, tempfile, time
from pathlib import Path
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
OLD=ROOT/"XinBench/original"
sys.path.insert(0,str(OLD))
from bridge import BASE, DB, V, SIL, BY_ID, card, make, workspace, source, sha
from watch_silicon import check
from external_run.engine import native
from concurrent.futures import ThreadPoolExecutor
WORK=HERE/".work"
OUT=HERE/"records"
T=V/"v20/isolated-tools"
TOOLS=T/"external-abc"
LOCK=source.load(OLD/"source-lock.json")["local_files"]
LOCK.update(source.load(OLD/"runtime-change.json")["versions"]["v2"])
need=source.need
def stamp():
    return datetime.datetime.now().astimezone().isoformat(timespec="seconds")
def write(path,obj):
    path.parent.mkdir(parents=True,exist_ok=True)
    tmp=path.with_suffix(f".tmp-{os.getpid()}")
    tmp.write_text(json.dumps(obj,indent=2,sort_keys=True,ensure_ascii=False,allow_nan=False)+"\n")
    tmp.replace(path)
def setup():
    os.environ["PATH"]=os.pathsep.join(map(str,[T/"external-run-bin",DB/".venv/bin",T/"iverilog-v13/bin",T/"oss-cad-suite/bin","/opt/homebrew/bin","/usr/bin","/bin","/usr/sbin","/sbin"]))
    os.environ["SILICONBENCH_TOOLS"]=str(TOOLS)
    for p in (WORK,OUT):p.mkdir(exist_ok=True)
    tempfile.tempdir=str(WORK)
    for n,v in LOCK.items():
        if n.startswith("tools/"):
            need(sha((DB/n).read_bytes())==v,"runner drift: "+n)
def bundle(k):
    need(k in SIL)
    c=card(k); src=c[2]
    names={str(p.relative_to(DB)):sha(p.read_bytes()) for p in src.rglob("*") if p.is_file() and not p.is_symlink()}
    need(names=={n:v for n,v in LOCK.items() if n.startswith(str(src.relative_to(DB))+"/")},"source lock")
    need(not any(p.is_symlink() for p in src.rglob("*")),"upstream symlink")
    d,h=check(k,BASE.parent/"results/00-sil"/k)
    meta=dict(id=k,receipt_sha256=h,answer_sha256=d["answer_sha256"],prompt_sha256=make(k)["prompt_sha256"],
              task_tree_sha256=source.seal(names),source="XinBench/results/00-sil/"+k+"/receipt.json",
              seeds=BY_ID["silicon/"+k]["seeds"],harness_sha256=sha((src/"tests/test.sh").read_bytes()))
    try:
        edits=workspace.submission("silicon/"+k,c,d["answer"])
        need(edits and set(edits)<=set(source.public(c)["paths"]),"invalid edit paths")
        meta.update(contract="valid",edits_sha256=source.seal(edits),edit_count=len(edits))
    except (ValueError,UnicodeError,TypeError,RecursionError):
        if k!="case_25018": raise
        key="code/sha512_acc_top.sv"
        body=json.loads(d["answer"],object_pairs_hook=workspace.unique)
        patch=body[key]
        files=workspace.tree(src/"environment/public")
        first=workspace.resolve({key:patch[:1]},files)[key]
        need(first.count(patch[1]["old"])==0,"unexpected mismatch")
        meta.update(contract="invalid_unique_match",file=key,edit_1based=2,old_count=0,
                    old_sha256=sha(patch[1]["old"]),required_count=1)
        edits=None
    write(HERE/"inputs"/(k+".json"),meta)
    return c,edits,meta
def ref(c,role):
    root=c[2]/("solution/gold" if role=="oracle" else "environment/public")
    return {n:(root/n).read_text() for n in source.public(c)["paths"] if (root/n).is_file()}
def widen(raw):
    # Change only numeric timeout literals, never inputs, cases, tests or thresholds.
    changes=[]
    def extend(m):
        old=int(m[1]); new={60:300,120:600,150:600,180:720,240:960,300:1200,600:2400}[old]
        changes.append([raw[:m.start()].count(b"\n")+1,old,new])
        return b"timeout="+str(new).encode()
    new=re.sub(rb"\btimeout=(\d+)\b",extend,raw)
    need(changes and re.sub(rb"\btimeout=\d+\b",b"timeout=X",raw)==re.sub(rb"\btimeout=\d+\b",b"timeout=X",new))
    return new,changes
def gradefile(w,c,profile):
    root=c[2]
    gp=Path("tests/private/grader/run.py")
    orig=(root/gp).read_bytes()
    report=dict(original_grader_sha256=sha(orig),grader_sha256=sha(orig),timeouts=[],outer_seconds=1200)
    if profile=="extended":
        target=w/root.name
        shutil.copytree(root,target)
        raw,changes=widen(orig)
        (target/gp).write_bytes(raw)
        report.update(grader_sha256=sha(raw),timeouts=changes,outer_seconds=7200)
        root=target
    else: need(profile=="original")
    return root,report
def execute(c,edits,profile,backend,out):
    k=c[2].name
    with tempfile.TemporaryDirectory(dir=WORK,prefix=k+"-") as td:
        w=Path(td).resolve()
        root,review=gradefile(w,c,profile)
        out.update(review)
        dest=w/"solution"; logs=w/"logs"; logs.mkdir()
        native.apply_files(dest,source.public(c)["paths"],edits)
        cmd=[root/"tests/test.sh",dest,logs]
        args=(cmd,w,review["outer_seconds"],True)
        kwargs=dict(ro=(root,),rw=(dest,logs))
        if backend=="native":
            rc,tail=native.run(*args,**kwargs)
        else:
            import physical
            rc,tail=physical.invoke(backend,w,root,args,kwargs,out)
        out.update(exit=rc,log_sha256=sha(tail))
        need(rc==0 and (logs/"reward.json").is_file(),"missing reward")
        r=source.load(logs/"reward.json")
        need(r["task_id"]==k and r["verdict"] in ("PASS","FAIL") and r["reward"]==int(r["verdict"]=="PASS"),"invalid reward")
        state=native.runtime_check.silicon_status(r["verdict"],r.get("stage"),r.get("reason"),r.get("seed_results"),require_seed=True,tail=tail)
        if r.get("seed_results"):
            native.seed_ids(r,out["seeds"])
        if r["verdict"]=="PASS":
            need(len(r["seed_results"])==len(out["seeds"]) and all(s["verdict"]=="PASS" for s in r["seed_results"]),"incomplete pass")
        out.update(status=state,stage=r.get("stage","done"),grader_passed=r["verdict"]=="PASS" if state=="verdict" else None,
                   reward_sha256=source.seal(r),reward=r)
def record(k,role,profile,backend,c,edits,meta):
    result=OUT/k/(profile+"."+backend+"."+role+".json")
    result.parent.mkdir(parents=True,exist_ok=True)
    if result.exists():
        r=source.load(result)
        need(r["answer_sha256"]==meta["answer_sha256"] and r["input_sha256"]==source.seal(edits))
        return r
    t=time.monotonic()
    row=dict(**meta,role=role,profile=profile,backend=backend,started=stamp(),input_sha256=source.seal(edits),
             grader_passed=None,runner_sha256=sha(Path(__file__).read_bytes()))
    print(stamp(),k,profile,backend,role,"starting",flush=True)
    try: execute(c,edits,profile,backend,row)
    except Exception as e:
        row.update(status="infrastructure",error=type(e).__name__+": "+str(e)[:500])
    row.update(finished=stamp(),seconds=round(time.monotonic()-t,3))
    write(result,row)
    print(stamp(),k,profile,backend,role,row["status"],row.get("stage"),row["grader_passed"],row["seconds"],row.get("error",""),flush=True)
    return row
def run(k,profile,backend):
    c,a,meta=bundle(k)
    if a is None:
        print(stamp(),k,meta["contract"],flush=True);return
    with (HERE/"inputs"/(k+".json")).open("rb") as gate:
        fcntl.flock(gate,fcntl.LOCK_EX)
        for role in ("starter","oracle","submission"):
            rec=record(k,role,profile,backend,c,ref(c,role) if role!="submission" else a,meta)
            if rec["status"]!="verdict" or (role=="starter" and rec["grader_passed"] is not False) or (role=="oracle" and rec["grader_passed"] is not True):
                return
def main():
    p=argparse.ArgumentParser()
    p.add_argument("cases",nargs="+",choices=sorted(SIL))
    p.add_argument("--profile",default="original",choices=["original","extended","inputs"])
    p.add_argument("--backend",default="native",choices=["native","linux","telemetry","other"])
    p.add_argument("-j",type=int,default=1,choices=[1,2])
    a=p.parse_args();setup()
    if a.profile=="inputs":
        for k in a.cases:bundle(k)
        return
    with ThreadPoolExecutor(a.j) as pool:
        list(pool.map(lambda k:run(k,a.profile,a.backend),a.cases))
if __name__=="__main__":main()
