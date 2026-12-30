"""Attach protocol facts only after checking the pinned upstream shell, grader and run evidence."""
from pathlib import Path
from replay import card,sha,source,need,HERE,OUT

SKIP_LINES={"case_23010":738,"case_23013":365,"case_23014":374,"case_25010":752,
            "case_25017":765,"case_25018":761}
TIMEOUTS={"case_23010":("submission",830),"case_23013":("oracle",454),
          "case_23014":("submission",469),"case_25017":("starter",722)}

def facts(k):
    t=card(k)[2]
    sh=(t/"tests/test.sh").read_text().splitlines()
    gp=(t/"tests/private/grader/run.py").read_text().splitlines()
    need("SEEDS=(101 202)" in sh[67] and "GRADER_EXIT" in sh[80] and sh[82].strip()=="break")
    need("len(seeds) == expected_seeds" in sh[100] and 's.get("verdict") == "PASS"' in sh[100])
    has_skip=k in SKIP_LINES
    if has_skip:
        need("if args.skip_pnr or args.seed != 101:" in gp[SKIP_LINES[k]-1])
    else:
        need("args.skip_pnr" not in "\n".join(gp) and "args.seed != 101" not in "\n".join(gp))
    result=dict(default_order=[101,202],stop_after_first_verifier_failure=True,pass_requires_all=True,
                original_pnr_seeds=[101] if has_skip else [101,202],skip_line=SKIP_LINES.get(k))
    block=None
    if k in {"case_2001","case_9014"}:
        entries=[]
        for kind in ("telemetry","other","post6"):
            p=OUT/k/f"original.{kind}.oracle.json"
            if not p.exists():continue
            v=source.load(p)
            if v.get("stage")=="physical" and v.get("grader_passed") is False and any(
                "PDN-0008" in e for q in v.get("physical_calls",[]) for e in q.get("errors",[])):
                entries.append(dict(backend=kind,path=str(p.relative_to(HERE)),
                                    version=v["physical_calls"][0]["version"].strip()))
        if entries:
            limits=[]
            path=OUT/k/"extended.linux.oracle.json"
            if path.exists():
                limits=[q["seconds"] for q in source.load(path).get("physical_calls",[])]
            block=dict(role="oracle",stage="pdn",observed="PDN-0008",evidence=entries,
                       process_limit_s=600,linux_measured_s=limits,
                       current_host="no_validated_native_route",next_condition="未找到本机原限时路径。可另在原生 x86-64 机器验证官方构建，尚未实测。")
    elif k in TIMEOUTS:
        role,line=TIMEOUTS[k]
        p=OUT/k/f"original.native.{role}.json"
        if p.is_file() and source.load(p)["status"]=="timeout":
            v=source.load(p)
            reason=v["reward"].get("reason","")
            is_comp=k=="case_25017"
            sec=120 if is_comp else 600
            tool="verilator" if is_comp else "openroad"
            need("timeout="+str(sec) in gp[line-1] and tool in reason.lower() and v["stage"]=="timeout")
            if is_comp:need("comp_cmd" in gp[line-1] and "detail[:4000]" in gp[121])
            else:need("OPENROAD" in gp[line-1] and "timed out after 600 seconds" in reason)
            note={
                "case_23010":"同机原时限金标通过。负载下降时有机会在限时内取得答卷判决，当前未验证。",
                "case_23013":"原金标未在 600 秒内完成物理过程。降低并发可能改善，尚未证明本机可在原时限内完成全部控制。",
                "case_23014":"同机原时限金标通过。答卷触及物理时限，较低并发可能改善，当前未证明答卷在原时限内可完成。",
                "case_25017":"初始工程原时限内没有判决，低并发时的整体可行性仍未验证。"
            }[k]
            if is_comp:
                starter=OUT/k/"extended.native.starter.json"
                if starter.exists():
                    d=source.load(starter)
                    if d["seconds"]<120:
                        note=f"扩时初始工程全程 {d['seconds']:.3f} 秒，低于原编译上限。低并发有验证希望，未证明金标全部步骤都满足原限时。"
                    else:note="初始工程原时限内没有判决，低并发时的整体可行性仍未验证。"
            block=dict(role=role,stage="compile" if is_comp else "pnr",observed="timeout",
                       tool=tool,process_limit_s=sec,grader_line=line,attempt_wall_s=v["seconds"],
                       evidence=[dict(path=str(p.relative_to(HERE)))],current_host="possible_not_demonstrated",
                       next_condition=note)
    return result,block
