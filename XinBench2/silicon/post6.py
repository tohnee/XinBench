"""A pinned local-only probe using the macOS OpenROAD post6 binary, with network disabled in EDA."""
from replay import HERE, DB, WORK, TOOLS, setup, run, write, native, need, sha, tempfile
from pathlib import Path
import physical,subprocess,gzip,zipfile,hashlib,shlex,json
URL="https://files.pythonhosted.org/packages/2e/8f/d9f3674f2fca33c1e927c9767abcd56785fc612bc3e5bf66f90aff7b6980/lln_openroad-26.4.post6-cp310-abi3-macosx_15_0_arm64.whl"
WHEEL="de3831c30fb15ad2738cb2569adcd16888761a594c3377816f6cb987bcfd453e"

def install(td):
    path=td/"archive.whl"
    subprocess.run(["curl","--max-time","200","--retry","2","-fsSL","--proto","=https","--proto-redir","=https",URL,"-o",str(path)],check=True)
    with path.open("rb") as f:need(hashlib.file_digest(f,"sha256").hexdigest()==WHEEL,"wheel digest mismatch")
    with zipfile.ZipFile(path) as z:raw=gzip.decompress(z.read("openroad_bin/openroad.gz"))
    exe=td/"openroad"
    exe.write_bytes(raw);exe.chmod(0o500)
    inv={"url":URL,"wheel_sha256":WHEEL,"binary_sha256":sha(raw),"bytes":len(raw),
         "pypi":"https://pypi.org/pypi/lln-openroad/26.4.post6/json",
         "github":"https://github.com/librelane/openroad-wheels/releases/tag/vv26.4.post6"}
    write(HERE/"post6.json",inv)
    return exe,inv

def invoke(mode,w,root,args,kwargs,out):
    need(mode=="post6")
    tools=w/"tools";(tools/"bin").mkdir(parents=True)
    for folder in ["oss-cad-suite","iverilog-v13","verilator-v5.038"]:
        (tools/folder).symlink_to(TOOLS/folder)
    for p in (TOOLS/"bin").iterdir():
        if p.name!="openroad":(tools/"bin"/p.name).symlink_to(p)
    dest=w/"solution";logname=shlex.quote(str(dest/"openroad"))
    driver=tools/"bin/openroad"
    driver.write_text("#!/bin/bash\nset -o pipefail\n"+shlex.quote(str(EXE))+" \"$@\" 2>&1 | /usr/bin/tee "+logname+".$$.log\n")
    driver.chmod(0o700)
    out.update(driver_sha256=sha(driver.read_bytes()),backend_sha256=sha(Path(__file__).read_bytes()),
               openroad_sha256=INV["binary_sha256"],wheel_sha256=WHEEL)
    kwargs["ro"]=(*kwargs["ro"],EXE.parent)
    value=native.runtime_check.with_tools(tools,native.run,*args,**kwargs)
    proof=[]
    for f in sorted(dest.glob("openroad.*.log")):
        need(f.is_file() and not f.is_symlink())
        raw=f.read_bytes();lines=raw.decode(errors="replace").splitlines()
        proof.append(dict(sha256=sha(raw),version=(lines or [""])[0][:180],
                          errors=[s[-300:] for s in lines if "[ERROR" in s or s.startswith("Error:")][-6:],
                          tail="\n".join(lines[-5:])[-560:]))
    out["physical_calls"]=proof
    return value
if __name__=="__main__":
    setup()
    with tempfile.TemporaryDirectory(dir=WORK,prefix="tool-") as dir:
        EXE,INV=install(Path(dir))
        physical.invoke=invoke
        for k in ["case_2001","case_9014"]:
            run(k,"original","post6")
