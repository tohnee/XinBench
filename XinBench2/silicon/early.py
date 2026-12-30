"""Original, unmodified native runs with unresolved physical controls. Never score."""
from replay import (HERE,OUT,BASE,SIL,DB,setup,execute,card,source,ref,stamp,write,time,need,sha,ThreadPoolExecutor)
from summarize import bind, verify_record
from pathlib import Path

def run(k):
    dest=HERE/"diagnostics"/(k+".json")
    if dest.exists():
        return
    meta,edits,c=bind(k)
    links={}
    for role in ("starter","oracle"):
        p=OUT/k/("original.telemetry."+role+".json")
        r=source.load(p)
        verify_record(p,r,meta,edits,c)
        need(r["grader_passed"] is False and r["stage"]==("behavior" if role=="starter" else "physical"))
        links[role]=dict(path=str(p.relative_to(HERE)),sha256=sha(p.read_bytes()),stage=r["stage"])
    row=dict(**meta,role="submission",profile="original",backend="telemetry",
             evidence_controls=links,started=stamp(),input_sha256=source.seal(edits),
             grader_passed=None,runner_sha256=sha((HERE/"replay.py").read_bytes()),
             diagnostic_runner_sha256=sha(Path(__file__).read_bytes()),
             scope="front_end_diagnostic_only",passed=None,score=None)
    t=time.monotonic()
    try:
        execute(c,edits,"original","telemetry",row)
        row["diagnosis"]="not_established"
        if row["status"]=="verdict":
            if row.get("physical_calls"):
                row["diagnosis"]="entered_physical"
            elif row["stage"] in ("behavior","structural","functional","policy") and row["grader_passed"] is False:
                row["diagnosis"]="early_reject"
    except Exception as e:
        row.update(status="infrastructure",diagnosis="not_established",error=type(e).__name__+": "+str(e)[:240])
    row.update(finished=stamp(),seconds=round(time.monotonic()-t,3))
    write(dest,row)
    print(k,row["diagnosis"],row.get("stage"),row["seconds"],flush=True)

if __name__=="__main__":
    setup()
    with ThreadPoolExecutor(2) as pool:
        list(pool.map(run,["case_2001","case_9014"]))
