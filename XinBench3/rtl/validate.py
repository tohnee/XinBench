"""Offline variant checks and controlled Icarus/Yosys replay. No model calls."""
import argparse, hashlib, json, time
from pathlib import Path
import suite

MASK={
    "dram":("safe0","u0&u1&hit0&hit1&w1"),
    "fifo":("room1","last&pop&v1&!v0&rr"),
    "ecc":("poison","protect&full&high&odd"),
    "nand":("retry","sf&limit&req&rb&sv")
}
def rare(i):
    a=suite.gold(i)
    f,g=MASK[suite.K[i]]
    a[f]="("+a[f]+")&!("+g+")"
    return a

def digest(b):
    return hashlib.sha256(b).hexdigest()

def check():
    out=dict(schema=1,model_requests=0,tasks={},source_sha256={},tools={})
    for f in ["suite.py","validate.py","dram.sv","fifo.sv","ecc.sv","nand.sv"]:
        out["source_sha256"][f]=digest((suite.ROOT/f).read_bytes())
    for n in ("iverilog","vvp","yosys"):
        p=Path(suite.tool(n))
        out["tools"][n]={"version":suite.call(suite.ROOT,n,"-V").splitlines()[0],"sha256":digest(p.read_bytes())}
        q=p.parent.parent/"libexec"/n
        if q.is_file():out["tools"][n]["binary_sha256"]=digest(q.read_bytes())
    for case in suite.cases():
        i=case["id"]
        k=suite.K[i]
        rows=out["tasks"][i]=dict(prompt_sha256=digest(case["prompt"].encode()),controls={})
        x,_,_=suite.vectors(k,False);y,_,_=suite.vectors(k,True)
        assert x==y[:len(x)] and len(y)>len(x) and y[len(x)][0]==1
        a=suite.gold(i);f=next(iter(a))
        for payload in [None, [],{},dict(a,extra="0"),*[{**a,f:s} for s in
                        [False,{},1,"", "1;end", "a", "$finish",f,"1'b1", "0 && 1","! " * 161 + "1", "!"*75 + "0","1\n","0 + 1","0 // test"]]]:
            r=suite.evaluate(i,payload,False)
            assert r["passed"] is False and r["score"]==0 and r["metrics"].get("invalid"),(i,payload,r)
        for name,make,accepted in (("gold",suite.gold,(True,True)),("bad",suite.bad,(False,False)),("rare",rare,(True,False))):
            record=rows["controls"][name]={}
            for split in (False,True):
                start=time.monotonic()
                r=suite.evaluate(i,make(i),split)
                record["final" if split else "public"]=r
                print(i,name,"final" if split else "public",r["passed"],r["metrics"].get("wrong"),round(time.monotonic()-start,3),flush=True)
                assert r["passed"] is accepted[int(split)] and "wrong" in r["metrics"],r
                assert (r["score"]==100)==r["passed"]
                if r["passed"]:assert r["metrics"]["synthesis_run"] and r["metrics"]["latches"]==0
                elif split:assert "x=0x" not in r["feedback"]
    return out

if __name__=="__main__":
    ap=argparse.ArgumentParser()
    ap.add_argument("--record",action="store_true")
    opt=ap.parse_args()
    target=suite.ROOT/"controls.json"
    obj=check()
    if opt.record:
        with target.open("x") as f:
            json.dump(obj,f,ensure_ascii=False,indent=2,sort_keys=True)
            f.write("\n")
    else:
        ref=json.loads(target.read_text())
        assert obj["tasks"]==ref["tasks"] and obj["source_sha256"]==ref["source_sha256"],"evidence drift"
        print("same tool executables",obj["tools"]==ref["tools"])
    print("24 control decisions verified")

