"""Recompute diagnostics from evidence only; never requests a model or triggers EDA."""
import sys
sys.dont_write_bytecode=True
from mutations import HERE, compact, digest, emit, fixed, plan, read, require

def counts(rows):
    n=len(rows)
    public=sum(v["public"]["metrics"]["wrong"]>0 for v in rows)
    hidden=sum(v["hidden_wrong"]>0 for v in rows)
    final=sum(v["final"]["metrics"]["wrong"]>0 for v in rows)
    added=sum(v["public"]["passed"] and v["hidden_wrong"]>0 for v in rows)
    equivalent=sum(v["equivalent_wires"] for v in rows)
    structural=sum(v["structural_only"] for v in rows)
    uncertain=sum(not v["equivalent_wires"] and not v["final"]["metrics"]["wrong"] for v in rows)
    require(final+equivalent+uncertain==n)
    return dict(legal_variants=n,fields=sorted({(r["tag"].rsplit("-",1)[0]+"/"+r["edit"]["field"]) for r in rows}),
                public_observable=public,heldout_observable=hidden,combined_observable=final,
                added_after_public_pass=added,wire_equivalent=equivalent,function_unknown=uncertain,
                structural_only=structural)
def summary():
    d=read("records.json");p=read("plan.json")
    with fixed() as (s,b):
        require(p==plan(s,b) and d["plan_sha256"]==digest(p))
        require([x["id"] for x in d["tasks"]]==list(s.K))
        jobs=p["entries"];allrows=[];by={}
        for case in d["tasks"]:
            i=case["id"];rows=case["variants"]
            require(len(rows)==20 and all(case["gold_"+a]["passed"] for a in ("public","final")))
            require({v["edit"]["field"] for v in rows}==set(s.FIELDS[s.K[i]].split()))
            for row in rows:
                entry=jobs[len(allrows)]
                require(entry["tag"]==row["tag"] and entry["edit"]==row["edit"] and entry["id"]==i)
                for name in ("public","final"):
                    result=row[name];m=result["metrics"]
                    require(m["rtl_sha256"]==entry["rtl_sha256"] and m["operations"]==entry["operations"])
                    require(m["vector_sha256"]==case["gold_"+name]["metrics"]["vector_sha256"])
                    require(m["wrong"]+m["cycles_match"]==m["cycles"] and m["wrong"]>=0)
                    require(m["synthesis_run"]==(m["wrong"]==0))
                    expected=(not m["wrong"] and m["generic_cells"]<=m["max_cells"] and m["flip_flops"]>0 and not m["latches"])
                    require(expected==result["passed"])
                require(row["hidden_wrong"]==row["final"]["metrics"]["wrong"]-row["public"]["metrics"]["wrong"]>=0)
                require(not row["equivalent_wires"] or not row["final"]["metrics"]["wrong"])
                require(row["structural_only"]==(not row["final"]["passed"] and not row["final"]["metrics"]["wrong"]))
                allrows.append(row)
            by[i]=counts(rows)
        require(len(allrows)==len(jobs))
        return dict(plan_sha256=digest(p),records_sha256=digest(d),model_requests=d["model_requests"],
                    by_task=by,overall=counts(allrows),by_kind={k:counts([r for r in allrows if r["edit"]["kind"]==k])
                                                           for k in ("operator","guard")})
if __name__=="__main__":
    require(sys.argv[1:] in ([],["--check"]))
    v=summary()
    emit("summary.json",v,not sys.argv[1:])
    print(compact(v["overall"]))

