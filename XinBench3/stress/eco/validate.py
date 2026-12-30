"""Control replay and analytic cross-check. No network or models."""
import hashlib, itertools, json, sys, time
from pathlib import Path
import suite as s

def digest(data):
    return hashlib.sha256(data if isinstance(data,bytes) else data.encode()).hexdigest()
def require(ok,tag):
    if not ok:raise RuntimeError(tag)

def linear(a):
    # Evaluate each wire as an incidence mask over all 24 independent address inputs.
    cols=[1<<j for j in range(24)]
    for u,v in a["gates"]:cols.append(cols[u]^cols[v])
    direct=[sum(1<<k for k in bits)+(1<<(16+j)) for j,bits in enumerate(s.SUPPORTS)]
    values=[cols[j] for j in a["out"]]
    symbolic=direct==values
    # Cross-check power with a mask-vector dot product, independent of Verilog taps.
    totals=[]
    for address in s.workload():
        totals.append(sum(((m&address).bit_count()%2)<<i for i,m in enumerate(cols[24:])))
    return symbolic,sum((x^y).bit_count() for x,y in zip(totals,totals[1:]))

def repair(a):
    # Check the exact selected physical index, independently of any particular data pattern.
    for triple in itertools.combinations_with_replacement(range(9),3):
        sel={}
        for name,n in zip("abc",triple):
            g=n^(n//2)
            values=[g>>i&1 for i in range(4)]
            for op,*args in a["decode"]:
                p,q=([values[j] if j!=-1 else 0 for j in args]+[0])[:2]
                values.append(dict(A=p&q,O=p|q,X=p^q,N=1-p)[op])
            sel[name]=[values[j] if j!=-1 else 0 for j in a["t"]]
            if sel[name]!=[int(i<n) for i in range(8)]:return False
        for i in range(8):
            wires=[i+j for j in range(4)]
            for f,u,v in a["mux"]:wires.append(wires[u if sel[f][i] else v])
            if wires[a["out"]]!=i+sum(z<=i for z in triple):return False
    return True

def invalid():
    for i in s.IDS:
        for x in (None,[],{},True,dict(s.gold(i),unexpected="1")):
            require(s.evaluate(i,x,False)["metrics"].get("invalid"),"invalid type")
    for field,data in [("out",[False]*8),("out",[0.0]*8),("gates",[[0,24]]),("gates",[["0; end",1]]),
                       ("gates",[[0,-1]]),("gates",[[0,1]]*81)]:
        r=s.evaluate(s.X,{**s.gold(s.X),field:data},False)
        require(r["metrics"].get("invalid"),field)
    for field,data in [("out",-1),("t",[-3]*8),("mux",[["a",0,4]]),("mux",[[{},1,0]]),
                       ("mux",[["B",0,1]]),("decode",[["N",4]]),("decode",[["X",1,False]])]:
        r=s.evaluate(s.R,{**s.gold(s.R),field:data},True)
        require(r["metrics"].get("invalid"),field)

def run():
    invalid()
    out=dict(model_calls=0,tools={},files={},cases={})
    for name in ("suite.py","validate.py"):
        out["files"][name]=digest((s.ROOT/name).read_bytes())
    for name in ("iverilog","vvp","yosys"):
        p=Path(s.tool(name));q=p.parent.parent/"libexec"/name
        info=dict(version=s.call(s.ROOT,name,"-V").splitlines()[0],executable=digest(p.read_bytes()))
        if q.is_file():info["binary"]=digest(q.read_bytes())
        out["tools"][name]=info
    for case in s.cases():
        i=case["id"]
        entry=out["cases"][i]=dict(prompt_sha256=digest(case["prompt"]),controls={})
        pub=s.vectors(i,False);full=s.vectors(i,True)
        require(full[:len(pub)]==pub and len(pub)<len(full),"public prefix")
        for fn in (s.gold,s.bad,s.alternative,s.visible_only):
            design=fn(i)
            complete,toggles=linear(design) if i==s.X else (repair(design),None)
            require(complete==(fn!=s.visible_only),"symbolic mismatch")
            record=entry["controls"][fn.__name__]=dict(symbolic_function=complete)
            for hidden in (False,True):
                start=time.monotonic()
                r=s.evaluate(i,design,hidden);m=r["metrics"]
                expected=fn==s.gold or fn==s.visible_only and not hidden
                require(r["passed"]==expected and (r["score"]==100)==expected,"unexpected decision")
                require((m["wrong"]==0)==(complete or not hidden),"simulation mismatch")
                require(m.get("toggles")==toggles,"switching mismatch")
                require(m["vectors"]==len(full if hidden else pub),"count")
                require(bool(m["over"])==(fn in (s.bad,s.alternative)),"PPA control")
                if i==s.X and fn==s.alternative:require(set(m["over"])=={"toggles"},"toggle gate")
                if i==s.R and fn==s.bad:require(set(m["over"])=={"arrival"},"timing gate")
                record["final" if hidden else "public"]=r
                print(i,fn.__name__,"final" if hidden else "public",r["passed"],m["wrong"],round(time.monotonic()-start,3),flush=True)
    return out

if __name__=="__main__":
    require(sys.argv[1:] in ([],["--record"]),"expected --record for first calibration")
    path=s.ROOT/"controls.json"
    evidence=run()
    if sys.argv[1:]:
        with path.open("x") as f:
            json.dump(evidence,f,indent=2,ensure_ascii=False,sort_keys=True)
            f.write("\n")
    else:
        ref=json.loads(path.read_text())
        require(ref["files"]==evidence["files"] and ref["cases"]==evidence["cases"],"drift")
        print("matching tool inventory:",ref["tools"]==evidence["tools"])
    print("16 control executions, 23 invalid submissions, analytical checks OK")

