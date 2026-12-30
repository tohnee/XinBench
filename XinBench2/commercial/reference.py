"""Repeat only the reference control. Use independent open-source branch to isolate width errors."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from direct import direct
from lab import H, get, json, probe

SAMPLE = """import cocotb
from cocotb.triggers import Timer
@cocotb.test()
async def width_probe(dut):
    dut.addr_from_up.value=0xAAAAAA
    await Timer(1,unit="ns")
    assert int(dut.addr_from_up.value)==0xAAAAAA
    cocotb.log.info("Overall: [PASS] exact 0xAAAAAA accepted")
"""
if __name__ == "__main__":
    probe()
    k, r, h, f, v = get()["0001"]
    scal = dict(h)
    scal["src/test_dramcntrl.py"] = SAMPLE
    out = {}
    for q, source in [
        ("original", h["src/dramcntrl.sv"]),
        ("submission", f["dramcntrl.sv"]),
    ]:
        out[q] = direct(source, scal, t=60)
        print(q, out[q]["rc"], out[q]["lines"][:5], flush=True)
    (H / "width.json").write_text(json.dumps(out, indent=2) + "\n")
    result = direct(h["src/dramcntrl.sv"], h)
    print("full reference", result["rc"], result["summary"], flush=True)
    (H / "reference.json").write_text(json.dumps(result, indent=2) + "\n")
