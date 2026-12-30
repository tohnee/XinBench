"""Verify the existing local receipts and new grader records. Only writes summary.json."""
from collections import Counter, defaultdict
from replay import (HERE,OLD,OUT,BASE,DB,SIL,TOOLS,LOCK,sha,source,need,check,workspace,
                    card,make,ref,native,write,widen,stamp,setup)
import argparse,json,sys
from pathlib import Path
from protocol import facts
from recovery import TARGETS,extra,link,permit,plan

ROLES=("starter","oracle","submission")
SOURCE_PINS={
    "recovery.py":"efaa5da80892a9068d116d62c9aeab659aa5d3d2dbf9110f712ac8b179981fcd",
    "replay.py":"f26aa909f60c726ef3b79a6ae7d7b3ea7c1cd062e4432f3f182ccb22a9245b49",
    "physical.py":"a28d37f918ad56146b3b535c65cd429366a0aa04df9c538e09fd7424009d42c1",
    "guest.py":"6eb18af1c0b4187bdfbe2e4c516923b9c1af783d5756ef837157bd31eada5cd7",
    "early.py":"61e4ae12f06873e3a7f86bab04ab8b28c4155796faad9b1f2eb0a1e7452cca4e",
    "post6.py":"8498dc865ae59a14371b673eea099dabfc431e31df594789c09bf4a17fffdd53",
    "retry.py":"b7667f59295e17b531c249fbb1914ea9b042cff4c7186ecc50f3a69432606b51",
}

def bind(k):
    meta=source.load(HERE/"inputs"/(k+".json"))
    c=card(k); d,h=check(k,BASE.parent/"results/00-sil"/k)
    need(meta["id"]==k and d["answer_sha256"]==meta["answer_sha256"] and h==meta["receipt_sha256"],"receipt mismatch")
    need(meta["prompt_sha256"]==make(k)["prompt_sha256"] and meta["seeds"]==[101,202],"prompt or seed mismatch")
    root=c[2]
    paths={str(p.relative_to(DB)):sha(p.read_bytes()) for p in root.rglob("*") if p.is_file() and not p.is_symlink()}
    need(paths=={n:v for n,v in LOCK.items() if n.startswith(str(root.relative_to(DB))+"/")},"task changed")
    need(not any(p.is_symlink() for p in root.rglob("*")),"symbolic link")
    need(meta["task_tree_sha256"]==source.seal(paths) and meta["harness_sha256"]==sha((root/"tests/test.sh").read_bytes()))
    try:
        edits=workspace.submission("silicon/"+k,c,d["answer"])
    except ValueError:
        need(meta["contract"]=="invalid_unique_match" and k=="case_25018","unexpected malformed response")
        name=meta["file"];index=meta["edit_1based"]-1
        op=json.loads(d["answer"],object_pairs_hook=workspace.unique)[name]
        s=workspace.resolve({name:op[:index]},workspace.tree(root/"environment/public"))[name]
        need(meta["old_count"]==s.count(op[index]["old"])==0 and meta["required_count"]==1 and bool(op[index]["old"]))
        need(sha(op[index]["old"])==meta["old_sha256"])
        return meta,None,c
    need(edits and set(edits)<=set(source.public(c)["paths"]))
    need(meta["contract"]=="valid" and meta["edits_sha256"]==source.seal(edits),"edit digest")
    return meta,edits,c

def verify_record(path,row,meta,edits,c,diagnostic=False):
    role=row["role"];profile=row["profile"];backend=row["backend"]
    need(all(row.get(k)==v for k,v in meta.items()),"metadata mismatch")
    need(role in ROLES and profile in ("original","extended") and backend in ("native","linux","telemetry","other","post6","recovery"))
    if backend=="recovery":
        k=meta["id"]
        need(k in TARGETS and profile=="original" and row["execution_backend"]=="native" and not diagnostic)
        need(path==extra(k,role) and row["reservation"]==link(permit(k,role)))
        token=source.load(permit(k,role))
        need(all(token[n]==v for n,v in plan(k,role).items()),"original retry predecessor mismatch")
        need(token["input_sha256"]==row["input_sha256"] and token["started"]==row["started"])
        need(token["recovery_runner"]["sha256"]==SOURCE_PINS["recovery.py"])
    if diagnostic:
        need(path.name==meta["id"]+".json" and row["scope"]=="front_end_diagnostic_only")
        need(row["diagnostic_runner_sha256"]==SOURCE_PINS["early.py"] and row["passed"] is None and row["score"] is None)
        need(role=="submission" and profile=="original" and backend=="telemetry")
        for ctl in ("starter","oracle"):
            v=row["evidence_controls"][ctl]
            need(v["path"]==f'records/{meta["id"]}/original.telemetry.{ctl}.json' and sha((HERE/v["path"]).read_bytes())==v["sha256"])
    else:
        need(path.name==f"{profile}.{backend}.{role}.json")
    need(row["runner_sha256"]==SOURCE_PINS["replay.py"])
    need(row["input_sha256"]==source.seal(edits if role=="submission" else ref(c,role)),"wrong input")
    orig=(c[2]/"tests/private/grader/run.py").read_bytes()
    raw,changed=(orig,[]) if profile=="original" else widen(orig)
    if "grader_sha256" in row:
        need(row["original_grader_sha256"]==sha(orig) and row["grader_sha256"]==sha(raw))
        need(changed==row["timeouts"] and row["outer_seconds"]==(1200 if profile=="original" else 7200))
    if row["status"]=="infrastructure":
        need(row["grader_passed"] is None)
        return
    need(row["exit"]==0 and "grader_sha256" in row)
    result=row["reward"]; passed=result["verdict"]=="PASS"
    need(row["reward_sha256"]==source.seal(result) and result["task_id"]==meta["id"])
    need(result["verdict"] in ("PASS","FAIL") and result["reward"]==int(passed))
    need(row["stage"]==result.get("stage","done"))
    if backend not in ("native","recovery"):
        need(row["backend_sha256"]==SOURCE_PINS["post6.py" if backend=="post6" else "physical.py"])
        if backend=="post6":
            inv=source.load(HERE/"post6.json")
            need(row["openroad_sha256"]==inv["binary_sha256"] and row["wheel_sha256"]==inv["wheel_sha256"])
        if role!="starter" and passed:
            need(len(row["physical_calls"])==len(meta["seeds"]),"missing physical call")
            if backend=="linux":
                need(all(x["returncode"]==0 and x["version"].endswith("08f67ee5ec") for x in row["physical_calls"]))
    if row["status"]!="verdict":
        need(row["grader_passed"] is None)
        return
    need(native.runtime_check.silicon_status(result["verdict"],result.get("stage"),result.get("reason"),
             result.get("seed_results"),require_seed=True)=="verdict","not reliable")
    need(row["grader_passed"] is passed)
    if result.get("seed_results"):native.seed_ids(result,meta["seeds"])
    if passed:
        need(len(result["seed_results"])==len(meta["seeds"]) and all(x["verdict"]=="PASS" for x in result["seed_results"]))

def eligible(group):
    for role in ROLES:
        v=group.get(role)
        if v is None:return "awaiting_"+role,None
        if v["status"]!="verdict":return role+"_"+v["status"],None
        if role=="starter" and (v["grader_passed"] is not False or v["stage"] not in ("functional","behavior")):
            return "starter_not_distinguished",None
        if role=="oracle" and v["grader_passed"] is not True:return "oracle_rejected",None
    return "graded",group["submission"]["grader_passed"]

def physical_comparison(v):
    """Check independent Linux invocations. Never pass earlier outputs back into the tool."""
    calls=v.get("physical_calls",[])
    if v.get("backend")!="linux" or len(calls)!=2:return
    ins=[q["input_sha256"] for q in calls]
    names=[q["flow.tcl"] for q in ins]
    samples=HERE/"physical-inputs.json"
    raw=list(source.load(samples).values()) if samples.is_file() else []
    norm={x["tcl"]:x["normalized_tcl"] for x in raw if x["id"]==v["id"]}
    first=HERE/"first-pair.json"
    if v["id"]=="case_2001" and v["role"]=="oracle" and first.is_file():
        test=source.load(first)
        if names==[test["predicted_101_tcl"],test["actual_202_tcl"]]:
            norm[names[0]]=test["normalized_tcl"]
    known=all(n in norm for n in names)
    return dict(mapped_equal=ins[0]["mapped.v"]==ins[1]["mapped.v"],
                pdk_equal={k:q for k,q in ins[0].items() if k.startswith("pdk/")}==
                          {k:q for k,q in ins[1].items() if k.startswith("pdk/")},
                normalized_tcl_equal=(norm[names[0]]==norm[names[1]]) if known else None,
                raw_tcl_equal=names[0]==names[1],seconds=[q["seconds"] for q in calls])

def collect(k):
    meta,edits,c=bind(k)
    inp="inputs/"+k+".json"
    result={key:meta[key] for key in ["id","receipt_sha256","answer_sha256","prompt_sha256","contract","seeds","source"]}
    result["seed_policy"],result["original_blocker"]=facts(k)
    result.update(protocol="pending",passed=None,score=None,stage=None,evidence=[inp],attempts=[],
                  status="awaiting_control",receipt_status="complete",failure_source=None)
    files=sorted((OUT/k).glob("*.json"))
    if edits is None:
        need(not files,"simulation must not run on an invalid submission")
        result.update(protocol="contract",passed=False,score=0,status="contract_reject",stage="submission",failure_source="model_submission_contract",
                      reason="The old text in sequential edit 2 has 0 matches, exactly 1 required.")
        return result
    groups=defaultdict(dict)
    for path in files:
        row=source.load(path)
        verify_record(path,row,meta,edits,c)
        groups[(row["profile"],row["backend"])][row["role"]]=row
    diag=HERE/"diagnostics"/(k+".json")
    if diag.is_file():
        x=source.load(diag)
        verify_record(diag,x,meta,edits,c,diagnostic=True)
        if x["diagnosis"]=="entered_physical":need(x.get("physical_calls"))
        result["diagnostic"]=dict(diagnosis=x["diagnosis"],stage=x.get("stage"),passed=None,score=None,path=str(diag.relative_to(HERE)))
        result["evidence"].append(str(diag.relative_to(HERE)))
    verdicts=[]
    proof=HERE/"strict-controls"/(k+".json")
    if proof.is_file():
        br=source.load(proof)
        need(br["method"]=="original_native_controls_extended_submission" and br["id"]==k)
        need(br["receipt_sha256"]==meta["receipt_sha256"] and br["retry_sha256"]==SOURCE_PINS["retry.py"])
        originals=groups[("original","native")]
        need(eligible(originals)==("submission_timeout",None),"strict controls missing")
        for role in ROLES:
            p=OUT/k/("original.native."+role+".json")
            need(br["predecessors"][role]=={"path":str(p.relative_to(HERE)),"sha256":sha(p.read_bytes())})
        need(set(groups[("extended","native")]) <= {"submission"},"ambiguous extended controls")
        for role in ("starter","oracle"):groups[("extended","native")][role]=originals[role]
        result.update(control_protocol="original",retry_link=str(proof.relative_to(HERE)))
        result["evidence"].append(str(proof.relative_to(HERE)))
    if ("original","recovery") in groups:
        new=groups[("original","recovery")]
        originals=groups[("original","native")]
        first=TARGETS[k]
        need(eligible(originals)==(first+"_timeout",None),"missing strict timeout")
        need(first in new and set(new)<=set(ROLES[ROLES.index(first):]))
        for role in ROLES[:ROLES.index(first)]:
            new[role]=originals[role]
        result["recovery"]=dict(trigger=first+"_timeout",one_attempt_per_role=True,execution_backend="native",
                                reused_controls=list(ROLES[:ROLES.index(first)]),status=eligible(new)[0])
    def priority(item):
        (profile,backend),group=item
        return (profile!="original",backend=="recovery")
    for (profile,backend),group in sorted(groups.items(),key=priority):
        state,passed=eligible(group)
        view=dict(protocol=profile,backend=backend,status=state,passed=passed,roles={})
        for role,v in group.items():
            subfile=f"records/{k}/{v['profile']}.{v['backend']}.{role}.json"
            if v["backend"]=="recovery":
                result["evidence"].append(v["reservation"]["path"])
            if subfile not in result["evidence"]:result["evidence"].append(subfile)
            view["roles"][role]=dict(profile=v["profile"],status=v["status"],stage=v.get("stage"),grader_passed=v["grader_passed"],
                                      seed_stages=[dict(seed=seed,stage=observed.get("stage"),verdict=observed.get("verdict"))
                                                   for seed,observed in zip(meta["seeds"],v.get("reward",{}).get("seed_results",[]))],
                                      seeds_observed=len(v.get("reward",{}).get("seed_results",[])),seconds=v["seconds"],
                                      path=subfile,sha256=sha((HERE/subfile).read_bytes()))
            comparison=physical_comparison(v)
            if comparison is not None:view["roles"][role]["physical_inputs"]=comparison
        result["attempts"].append(view)
        if backend=="recovery":
            result["recovery"]["passed"]=passed
            if passed is not None:
                result["original_blocker"]["current_host"]="verified_in_bounded_recovery"
                result["original_blocker"]["next_condition"]="本机已按原时限完成一次有界恢复。初次记录保留，恢复不计为新答卷。"
            elif state.endswith("_timeout"):
                result["original_blocker"]["current_host"]="bounded_recovery_timeout"
                result["original_blocker"]["next_condition"]="降低本轮并发后，恢复尝试仍有环节超时。尚无本机原时限完整判决，不再重复。"
        if passed is None:
            if not verdicts: result.update(status=state)
            continue
        verdicts.append(passed)
        if len(verdicts)==1:
            model=group["submission"]
            result.update(protocol=profile,backend=backend,status="graded",passed=passed,score=int(passed),
                          stage=model["stage"],seeds_observed=len(model["reward"].get("seed_results",[])))
            if not passed:
                result["reason"]=model["reward"].get("reason","")[:260]
                result["failure_source"]="model_verifier_reject"
    need(len(set(verdicts))<=1,"inconsistent protocol results")
    if result["protocol"]=="pending":
        if result["status"].endswith("_timeout"):
            result["failure_source"]="timeout"
        elif result["status"]=="oracle_rejected":
            result["failure_source"]="environment_control"
        elif not result["status"].startswith("awaiting_"):
            result["failure_source"]="infrastructure_or_control"
    return result

def summarize():
    setup()
    for name,v in SOURCE_PINS.items():need(sha((HERE/name).read_bytes())==v,"replay code drift")
    rows=[collect(k) for k in sorted(SIL,key=lambda k:int(k.split("_")[1]))]
    need(len(rows)==8 and len({x["receipt_sha256"] for x in rows})==8)
    recovery=dict(target_order=list(TARGETS),model_requests=0,
                  recovered=[r["id"] for r in rows if r.get("backend")=="recovery"],
                  attempted=[r["id"] for r in rows if "recovery" in r])
    prior=HERE/"before-recovery-summary.json"
    if prior.exists():
        need(sha(prior.read_bytes())=="b92b5bb27c6932a38f748158b10bbe0ed66c75f438f5f4b0981e1db9cd2fb635","snapshot mismatch")
        baseline=source.load(prior)
        recovery.update(initial_counts=baseline["counts"],initial_summary=link(prior))
        for current,initial in zip(rows,baseline["rows"],strict=True):
            need(current["id"]==initial["id"] and current["receipt_sha256"]==initial["receipt_sha256"])
            need([a for a in current["attempts"] if a["backend"]!="recovery"]==initial["attempts"],"prior records changed")
            need(current["passed"]==initial["passed"],"recheck conflicts with earlier verdict")
    metrics={}
    for protocol in ("original","extended","contract","pending"):
        selection=[v for v in rows if v["protocol"]==protocol]
        metrics[protocol]=dict(n=len(selection),passed=sum(v["passed"] is True for v in selection),
             failed=sum(v["passed"] is False for v in selection),ungraded=sum(v["passed"] is None for v in selection))
    return dict(suite="SiliconBench",protocol_version="XinBench 2.0",as_of=stamp(),generation_requests=0,
                input_receipts=8,source_commit="00013f96c553e33902b1dfb569c1933facf8bf05",runner_hashes=SOURCE_PINS,
                counts=metrics,rows=rows,bounded_recovery=recovery)
if __name__=="__main__":
    cli=argparse.ArgumentParser();cli.add_argument("--audit",action="store_true");args=cli.parse_args()
    result=summarize()
    if args.audit:
        prior=source.load(HERE/"summary.json")
        result["as_of"]=prior["as_of"]
        need(result==prior,"summary mismatch")
    else:write(HERE/"summary.json",result)
    print(result["counts"])
    for row in result["rows"]:print(row["id"],row["protocol"],row["status"],row["stage"],row["passed"])
