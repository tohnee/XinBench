"""Read-only local binary inventory. Distinguish wrappers and their executables."""
import argparse,hashlib,platform,sys
from replay import HERE,DB,TOOLS,LOCK,source,write,need,sha

def capture():
    files={}
    for rel in ("bin/openroad","iverilog-v13/bin/iverilog","iverilog-v13/bin/vvp",
                "verilator-v5.038/bin/verilator","verilator-v5.038/bin/verilator_bin",
                "oss-cad-suite/bin/iverilog","oss-cad-suite/bin/vvp",
                "oss-cad-suite/bin/yosys","oss-cad-suite/bin/yosys-abc",
                "oss-cad-suite/libexec/yosys","oss-cad-suite/libexec/yosys-abc"):
        p=(TOOLS/rel).resolve(strict=True)
        with p.open("rb") as fp:
            files[rel]=dict(path=str(p.relative_to(DB.parent)),sha256=hashlib.file_digest(fp,"sha256").hexdigest(),bytes=p.stat().st_size)
    paths={k:v for k,v in LOCK.items() if k.startswith("tools/")}
    need(all(sha((DB/k).read_bytes())==d for k,d in paths.items()),"runtime drift")
    return dict(platform=platform.system(),machine=platform.machine(),python=platform.python_version(),macos=platform.mac_ver()[0],
                cpu_env={"OMP_NUM_THREADS":1,"OPENBLAS_NUM_THREADS":1,"MKL_NUM_THREADS":1,"MAKEFLAGS":"-j1"},
                binaries=files,upstream_runtime=paths,guest=dict(version="26Q2-1164-g08f67ee5ec",
                scope="OpenROAD only, QEMU x86_64 on arm64, no simultaneous connection to model endpoints"))
if __name__=="__main__":
    path=HERE/"toolchain.json"
    env=capture()
    if path.is_file():need(env==source.load(path),"toolchain mismatch")
    else:write(path,env)
    print("inventoried",len(env["binaries"]),env["platform"],env["machine"])
