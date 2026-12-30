"""Read only tool presence and names of relevant environment variables. No key or license values."""

import os
import platform
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from lab import IV, SLANG, VL, H, V, json, sha


def scan():
    commands = [
        "xrun",
        "imc",
        "xcelium",
        "ncsim",
        "irun",
        "podman",
        "docker",
        "nerdctl",
        "colima",
        "limactl",
    ]
    roots = ["/opt", "/Applications", "/usr/local", str(V.parent)]
    flags = [
        "CDS_LIC_FILE",
        "LM_LICENSE_FILE",
        "VERIF_EDA_IMAGE",
        "XLMHOME",
        "LICENSE_NETWORK",
        "XCELIUM_HOME",
        "CDS_ROOT",
    ]
    files = []
    templates = []
    for root in roots:
        for base, dirs, names in os.walk(root, followlinks=False):
            if "xcelium" in dirs and Path(base).name == "sims":
                templates.append(str((Path(base) / "xcelium").relative_to(root)))
            for name in names:
                if name in commands[:5] and os.access(Path(base) / name, os.X_OK):
                    files.append(name)
    return {
        "platform": platform.platform(),
        "on_path": {x: bool(shutil.which(x)) for x in commands},
        "variables_present": {x: x in os.environ for x in flags},
        "docker_socket_exists": Path("/var/run/docker.sock").exists(),
        "executable_names_in_search": sorted(set(files)),
        "searched": ["/opt", "/Applications", "/usr/local", "dram-bench/vault"],
        "xcelium_project_templates_only": sorted(templates),
        "open_tool_binaries": {
            p.name: sha(p.read_bytes())
            for p in [
                IV / "bin/iverilog",
                IV / "bin/vvp",
                SLANG,
                VL / "bin/verilator_bin",
            ]
        },
        "license_checkout_attempted": False,
        "network_used": False,
    }


if __name__ == "__main__":
    result = scan()
    print(json.dumps(result, indent=2))
    (H / "inventory.json").write_text(json.dumps(result, indent=2) + "\n")
