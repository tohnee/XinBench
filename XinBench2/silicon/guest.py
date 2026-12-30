"""Relay only generated PnR inputs to an already-running offline Linux tool container."""
import io, re, time, tarfile, subprocess
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from bridge import source, sha
from external_run.engine import native
from external_run.compose import LIMA, lima_env
from external_run.physical import DRIVER, VERSION
need=source.need

def relay(folder):
    need(re.fullmatch(r"/Users/[a-zA-Z0-9_./-]+/XinBench2/silicon/\.work/case_(?:2001|9014)-[a-z0-9_]+/solution/case_(?:2001|9014)_[a-z0-9_]+",str(folder)),"unexpected staging path")
    need(folder==folder.resolve(),"symlinked stage")
    raw=io.BytesIO()
    info={}
    with tarfile.open(fileobj=raw,mode="w:gz",compresslevel=1) as archive:
        for f in [folder/"flow.tcl",folder/"mapped.v",*sorted((folder/"pdk").iterdir())]:
            need(f.is_file() and not f.is_symlink() and f.resolve().is_relative_to(folder))
            name=str(f.relative_to(folder))
            info[name]=sha(f.read_bytes())
            archive.add(f,arcname=name)
    command="""
set -eu
cd "$HOME/physical"
stage=$(mktemp -d "$PWD/xin2.XXXXXXXX")
trap 'rm -rf -- "$stage"' EXIT
tar -xzf - -C "$stage"
sg docker -c "docker run --rm --pull never --cpus=1 --memory=900m --network none --security-opt no-new-privileges --cap-drop ALL --user $(id -u):$(id -g) -v $PWD/root:/eda:ro -v $stage:__HERE__ -w __HERE__ -e HOME=__HERE__ -e OMP_NUM_THREADS=1 cvdp-oss:arm timeout 2200 bash /eda/invoke.sh -exit __HERE__/flow.tcl" >"$stage/.physical-out" 2>&1 && rc=0 || rc=$?
echo "$rc" >"$stage/.physical-exit"
cd "$stage"
set -- .physical-out .physical-exit
for a in placed.def route.guide; do if [ -f "$a" ]; then set -- "$@" "$a"; fi; done
tar -czf - "$@"
""".replace("__HERE__",str(folder))
    t=time.monotonic()
    result=subprocess.run([str(LIMA/"dist/bin/limactl"),"shell","--workdir=/tmp","cb","bash","-c",command],
                          input=raw.getvalue(),env=lima_env(),capture_output=True,timeout=2310)
    need(result.returncode==0,"guest bridge: "+result.stderr[-140:].decode(errors="replace"))
    blobs={}
    with tarfile.open(fileobj=io.BytesIO(result.stdout),mode="r:gz") as arc:
        for entry in arc:
            need(entry.isfile() and entry.name in {".physical-out",".physical-exit","placed.def","route.guide"}
                 and entry.name not in blobs and entry.size<64000000)
            blobs[entry.name]=arc.extractfile(entry).read()
    out=blobs[".physical-out"];rc=int(blobs[".physical-exit"])
    need(b"08f67ee5ec" in out,"unexpected guest executable: "+out[:170].decode(errors="replace"))
    need(rc not in (124,125,126,127,137),"guest failure: "+str(rc))
    codes=[x.decode() for x in re.findall(rb"\[ERROR ([A-Z]+-\d+)\]",out)]
    need(rc==0 or codes,"guest abnormal exit: "+str(rc))
    for name in ["placed.def","route.guide",".physical-out",".physical-exit"]:
        if name in blobs:
            target=folder/name
            need(not target.is_symlink() and target.resolve().parent==folder)
            target.write_bytes(blobs[name])
    return dict(seconds=round(time.monotonic()-t,3),input_sha256=info,returncode=rc,version=VERSION,
                output_sha256={k:sha(v) for k,v in blobs.items()},errors=codes)

def run(tools,dest,args,kwargs,proof):
    with ThreadPoolExecutor(1) as worker:
        job=worker.submit(native.runtime_check.with_tools,tools,native.run,*args,**kwargs)
        while not job.done():
            for mark in dest.glob("case_*/.start-physical"):
                folder=mark.parent
                need(not mark.is_symlink() and folder.resolve().parent==dest and not folder.is_symlink())
                if (folder/".physical-exit").exists():continue
                try:
                    detail=relay(folder)
                    proof.append(detail)
                    print("OpenROAD",folder.name,detail["version"],detail["returncode"],detail["seconds"],flush=True)
                except Exception:
                    (folder/".physical-out").write_text("infrastructure")
                    (folder/".physical-exit").write_text("71\n")
                    raise
            time.sleep(0.3)
        return job.result()
