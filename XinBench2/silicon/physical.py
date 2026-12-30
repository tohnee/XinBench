"""Stage-only OpenROAD tool selection and exact output capture, no changes to tests."""
import shlex, re, os, time, concurrent.futures
from pathlib import Path
from bridge import V, DB, sha, source
from external_run.engine import native

TOOLS=V/"v20/isolated-tools/external-abc"
def invoke(mode,w,root,args,kwargs,out):
    dest=w/"solution"
    tools=w/"tools"
    (tools/"bin").mkdir(parents=True)
    for folder in ["oss-cad-suite","iverilog-v13","verilator-v5.038"]:
        (tools/folder).symlink_to(TOOLS/folder)
    for p in (TOOLS/"bin").iterdir():
        if p.name!="openroad":
            (tools/"bin"/p.name).symlink_to(p)
    remote=mode=="linux"
    driver=tools/"bin/openroad"
    proof=[]
    if remote:
        from guest import DRIVER
        source.need(out["profile"]=="extended")
        driver.write_text(DRIVER)
    else:
        exe=TOOLS/"bin/openroad" if mode=="telemetry" else V/"v20/or4/openroad_bin/openroad"
        exe=exe.resolve()
        out.update(openroad_sha256=sha(exe.read_bytes()),tool_path=str(exe.relative_to(DB)))
        logname=shlex.quote(str(dest/"openroad"))
        driver.write_text("#!/bin/bash\nset -o pipefail\n"+shlex.quote(str(exe))+" \"$@\" 2>&1 | /usr/bin/tee "+logname+".$$.log\n")
        kwargs["ro"]=(*kwargs["ro"],exe.parent)
    out.update(driver_sha256=sha(driver.read_bytes()),backend_sha256=sha(Path(__file__).read_bytes()))
    driver.chmod(0o700)
    if remote:
        from guest import run
        value=run(tools,dest,args,kwargs,proof)
    else:
        value=native.runtime_check.with_tools(tools,native.run,*args,**kwargs)
        for file in sorted(dest.glob("openroad.*.log")):
            source.need(file.is_file() and not file.is_symlink())
            raw=file.read_bytes()
            lines=raw.decode(errors="replace").splitlines()
            proof.append(dict(sha256=sha(raw),version=(lines or [""])[0][:180],
                              errors=[s[-300:] for s in lines if "[ERROR" in s or s.startswith("Error:")][-6:],
                              tail="\n".join(lines[-5:])[-560:]))
    out["physical_calls"]=proof
    return value
