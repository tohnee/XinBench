"""Replay a timed-out candidate with the same verified, stricter native controls."""
from replay import HERE,OUT,need,setup,source,sha,record,write,Path
from summarize import bind,verify_record,eligible
import argparse,fcntl

def binding(k):
    meta,edits,c=bind(k)
    need(edits is not None)
    g={};e={}
    for role in ("starter","oracle","submission"):
        path=OUT/k/f"original.native.{role}.json"
        v=source.load(path)
        verify_record(path,v,meta,edits,c)
        g[role]=v
        e[role]={"path":str(path.relative_to(HERE)),"sha256":sha(path.read_bytes())}
    need(eligible(g)==("submission_timeout",None),"stricter controls or timeout missing")
    need(g["oracle"]["grader_passed"] is True and len(g["oracle"]["reward"]["seed_results"])==2)
    need(g["starter"]["grader_passed"] is False and g["starter"]["stage"] in {"functional","behavior"})
    need(g["submission"]["stage"]=="timeout","ineligible original failure")
    return meta,edits,c,e
if __name__=="__main__":
    ap=argparse.ArgumentParser();ap.add_argument("case")
    k=ap.parse_args().case
    from replay import SIL
    need(k in SIL)
    setup()
    with (HERE/"inputs"/(k+".json")).open("rb") as gate:
        fcntl.flock(gate,fcntl.LOCK_EX)
        m,ed,c,proof=binding(k)
        write(HERE/"strict-controls"/(k+".json"),dict(id=k,predecessors=proof,receipt_sha256=m["receipt_sha256"],
            method="original_native_controls_extended_submission",retry_sha256=sha(Path(__file__).read_bytes())))
        record(k,"submission","extended","native",c,ed,m)
