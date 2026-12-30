"""Serial post-freeze mutation diagnostics. No answer, run or model dependency."""
from __future__ import annotations
import ast, hashlib, importlib.util, itertools, json, os, re, sys, tempfile
from pathlib import Path
from contextlib import contextmanager
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent
BASE=HERE.parents[1]
RTL=BASE/"rtl"
FILES=("suite.py","dram.sv","fifo.sv","ecc.sv","nand.sv")
# Fixed engineering omissions. One conjunctive guard inhibits a single output.
PROBES={
 "dram":[("safe0","hit0&!same0&ge3&!ge4"),("safe1","u0&u1&hit0&hit1&w0"),
         ("pick1","u0&u1&hit1&hit0&!same1"),("service","ge2&!ge3&!v0&!v1")],
 "fifo":[("a0","last&pop&v1&!rr"),("a1","last&pop&!v0&!rr"),
         ("take","empty&rr&!v0&v1"),("lead1","empty&pop&v0&v1&rr")],
 "ecc":[("fix","!nz&odd&rd&protect&anyw"),("commit","badword&full&high&!rd"),
        ("scrub","!anyw&!nz&odd"),("poison","high&odd&protect&!anyw")],
 "nand":[("ack","limit&wp&hi1&sv"),("expire","lasttry&rb&sv&!wp"),
         ("retry","req&rb&sv&sf&!limit"),("fail","limit&cancel&highwait")]
}

def compact(obj):
    return json.dumps(obj,ensure_ascii=False,sort_keys=True,allow_nan=False,separators=(",",":"))
def digest(data):
    if not isinstance(data,bytes):data=compact(data).encode()
    return hashlib.sha256(data).hexdigest()
def require(ok,msg="invariant"):
    if not ok:raise RuntimeError(msg)
def read(p):return json.loads((HERE/p).read_bytes())
def emit(p,v,new):
    if new:
        with (HERE/p).open("x") as f:
            json.dump(v,f,sort_keys=True,ensure_ascii=False,indent=2)
            f.write("\n")
    else:require(v==read(p),str(p)+" drift")

@contextmanager
def fixed():
    """Create a byte-identical copy because suite.py creates simulator scratch under its ROOT."""
    root=BASE/"freeze.json"
    hashes=json.loads(root.read_bytes())["hashes"]
    toolhome=BASE.parent/"dram-bench/vault/v20/isolated-tools"
    oldpath=os.environ.get("PATH","")
    try:
        os.environ["PATH"]=os.pathsep.join([str(toolhome/x/"bin") for x in ["iverilog-v13","oss-cad-suite"]]+[oldpath])
        with tempfile.TemporaryDirectory(prefix=".frozen-",dir=HERE) as d:
            w=Path(d)
            for file in FILES:
                data=(RTL/file).read_bytes()
                require(digest(data)==hashes["rtl/"+file],file+" drift")
                (w/file).write_bytes(data)
            spec=importlib.util.spec_from_file_location("xb3_rtl_copy",w/"suite.py")
            suite=importlib.util.module_from_spec(spec)
            spec.loader.exec_module(suite)
            require(suite.ROOT==w)
            yield suite,dict(freeze_sha256=digest(root.read_bytes()),rtl_files={n:hashes["rtl/"+n] for n in FILES})
    finally:os.environ["PATH"]=oldpath

def variants(s,i):
    """Choose positions before evaluation by digest, round-robin over output fields."""
    base=s.gold(i);fields=s.FIELDS[s.K[i]].split();pool={}
    for f in fields:
        edits=[]
        for j,c in enumerate(base[f]):
            if c not in "!^|&":continue
            for rep in ([""] if c=="!" else sorted(set("&|^")-{c})):
                edits.append(dict(field=f,offset=j,old=c,new=rep))
        pool[f]=sorted(edits,key=lambda e:digest(["xb3-rtl-mut-v1",i,e]))
    chosen=[]
    while len(chosen)<16:
        for f in fields:
            if pool[f]:chosen.append(dict(kind="operator",**pool[f].pop(0)))
            if len(chosen)==16:break
        require(any(pool.values()) or len(chosen)==16)
    chosen.extend(dict(kind="guard",field=f,condition=g) for f,g in PROBES[s.K[i]])
    require(set(q["field"] for q in chosen)==set(fields))
    seen=set()
    for j,edit in enumerate(chosen,1):
        a=base.copy();f=edit["field"];v=a[f]
        if edit["kind"]=="operator":
            p=edit["offset"];require(v[p]==edit["old"])
            a[f]=v[:p]+edit["new"]+v[p+1:]
        else:a[f]="("+v+")&!("+edit["condition"]+")"
        require(a!=base and digest(a) not in seen)
        seen.add(digest(a))
        design,n=s.render(s.K[i],a)
        desc=dict(tag=i+f"-{j:02d}",id=i,edit=edit,answer_sha256=digest(a),rtl_sha256=digest(design.encode()),operations=n)
        yield desc,a

def plan(s,binding):
    tasks=list(s.K)
    ops=[d for i in tasks for d,a in variants(s,i)]
    require(len(ops)==80 and len({q["tag"] for q in ops})==80)
    return dict(schema=1,**binding,producer_sha256=digest(Path(__file__).read_bytes()),entries=ops)

def eq_table(s,i,variant):
    """Sufficient certificate only. Compare every patched control wire on all unconstrained one-bit inputs."""
    k=s.K[i];order=s.FIELDS[k].split()
    def table(names):
        n=len(names);m=1<<n;ones=(1<<m)-1
        return {var:((1<<(1<<j))-1)*(ones//((1<<(2<<j))-1)) for j,var in enumerate(names)},ones
    def formula(expr,env,mask):
        def walk(n):
            if isinstance(n,ast.Name):return env[n.id]
            if isinstance(n,ast.UnaryOp) and isinstance(n.op,ast.Invert):return mask^walk(n.operand)
            if isinstance(n,ast.BinOp):
                a,b=walk(n.left),walk(n.right)
                if isinstance(n.op,ast.BitOr):return a|b
                if isinstance(n.op,ast.BitAnd):return a&b
                if isinstance(n.op,ast.BitXor):return a^b
            raise RuntimeError("unexpected syntax in fixed variants")
        return walk(ast.parse(expr.replace("!","~"),mode="eval").body)
    base=s.gold(i)
    env,mask=table(s.NAMES[k].split())
    for f in order:
        if k=="ecc" and f=="p1":env,mask=table(["d"+str(j) for j in range(8)])
        a=formula(base[f],env,mask);b=formula(variant[f],env,mask)
        if a!=b:return False
        env[f]=a
    return True

def compact_result(r):
    m=r["metrics"]
    require("wrong" in m and type(m["wrong"])==int and m["synthesis_run"]==(m["wrong"]==0))
    return dict(passed=r["passed"],score=r["score"],metrics=m)

def experiment(s,p):
    tool={}
    for n in ("iverilog","vvp","yosys"):
        f=Path(s.tool(n));q=f.parent.parent/"libexec"/n
        tool[n]=dict(version=s.call(s.ROOT,n,"-V").splitlines()[0],sha256=digest(f.read_bytes()))
        if q.is_file():tool[n]["binary_sha256"]=digest(q.read_bytes())
    data=[]
    for i in s.K:
        pub=s.vectors(s.K[i],False)[0];combined=s.vectors(s.K[i],True)[0]
        require(pub==combined[:len(pub)] and combined[len(pub)][0]==1)
        gold=[compact_result(s.evaluate(i,s.gold(i),hidden)) for hidden in (False,True)]
        require(all(q["passed"] for q in gold))
        values=[]
        for e,a in variants(s,i):
            require(e==p["entries"][len(data)*20+len(values)])
            public,final=[compact_result(s.evaluate(i,a,h)) for h in (False,True)]
            for result,reference in zip([public,final],gold):
                require(result["metrics"]["rtl_sha256"]==e["rtl_sha256"])
                for key in ("cycles","vector_sha256","public_cycles","episodes"):
                    require(result["metrics"][key]==reference["metrics"][key])
            pubwrong=public["metrics"]["wrong"];delta=final["metrics"]["wrong"]-pubwrong
            require(0<=delta<=len(combined)-len(pub))
            cert=eq_table(s,i,a)
            require(not cert or (pubwrong==delta==0),"certificate conflict")
            row=dict(tag=e["tag"],edit=e["edit"],public=public,final=final,hidden_wrong=delta,
                     equivalent_wires=cert,structural_only=not final["passed"] and final["metrics"]["wrong"]==0)
            values.append(row)
            print(e["tag"],pubwrong,delta,("equivalent" if cert else ""),flush=True)
        data.append(dict(id=i,gold_public=gold[0],gold_final=gold[1],variants=values))
    return dict(plan_sha256=digest(p),model_requests=0,tools=tool,tasks=data)
if __name__=="__main__":
    if sys.argv[1:] not in (["--plan"],["--record"],["--verify"]):raise SystemExit("--plan | --record | --verify")
    step=sys.argv[1]
    with fixed() as (s,b):
        p=plan(s,b)
        emit("plan.json",p,step=="--plan")
        print("plan",digest(p))
        if step!="--plan":
            d=experiment(s,p)
            emit("records.json",d,step=="--record")
            print("records",digest(d))

