"""Run candidate SVA at dimensions selected by the upstream runner. No answers changed in baseline."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from lab import VL, H, get, json, need, probe, run, sha, tmp

TB = """`timescale 1ns/1ps
module test;
  bit clk,ce,a_we,a_oe,b_we,b_oe;
  bit [1:0] a_addr,b_addr;
  bit [3:0] a_wdata,b_wdata;
  wire[3:0] a_rdata,b_rdata;
  cvdp_sram_fd #(.ADDR_WIDTH(2), .DATA_WIDTH(4)) dut (.*);
  int cycles=0;
  task automatic tick(input bit [4:0] op,input int a,b,input int d,e);
    {ce,a_we,a_oe,b_we,b_oe}=op;
    a_addr=2'(a);b_addr=2'(b);a_wdata=4'(d);b_wdata=4'(e);
    #5;clk=1;#5;clk=0;
    cycles++;
  endtask
  initial begin
    tick(0,0,0,0,0);
    tick(5'b11010,0,1,3,5);
    tick(5'b11010,2,3,7,9);
    tick(5'b10101,0,1,0,0);
    tick(5'b10000,0,0,0,0);
    tick(5'b10101,0,0,0,0);
    tick(0,0,0,0,0);
    for(int op=0;op<32;op++)
      for(int a=0;a<4;a++) for(int b=0;b<4;b++) begin
        if(!(op[4]&&op[3]&&op[1]&&a==b)) tick(op[4:0],a,b,a+op+2,b+op+3);
      end
    tick(0,0,0,0,0);
    tick(0,0,0,0,0);
    $display("MON_RESULT cycles=%0d",cycles);
    $finish;
  end
endmodule
"""


def mutant(source):
    # Only the isolated fault controls have these localized data-path substitutions.
    new = source

    def change(old, repl):
        nonlocal new
        need(new.count(old) == 1, "mutant template " + old)
        new = new.replace(old, repl)

    change(
        "// Channel A operations",
        'integer fault=0; initial void\'($value$plusargs("FAULT=%d",fault));\n    // Channel A operations',
    )
    for idx, port in enumerate("ab"):
        change(
            f"{port}_rdata     <= mem[{port}_addr];",
            f"{port}_rdata <= mem[{port}_addr] ^ 4'(fault=={1 + idx});",
        )
        change(
            f"{port}_rdata         <= 'b0;", f"{port}_rdata <= 4'(fault=={3 + idx});"
        )
        change(
            f"if ({port}_we) begin",
            f"if (fault=={5 + idx} && !{port}_oe) {port}_rdata <= ~{port}_rdata;\n            if ({port}_we) begin",
        )
        change(
            f"mem[{port}_addr] <= {port}_wdata;",
            f"mem[{port}_addr] <= {port}_wdata ^ 4'(fault=={7 + idx});",
        )
    change(
        "if (a_oe) begin",
        "if (fault==9 && !a_we && !b_we) mem[a_addr] <= ~mem[a_addr]; if (a_oe) begin",
    )
    return new


def series(src, ids):
    with tmp() as x:
        w = Path(x)
        (w / "unit.sv").write_text(src)
        (w / "test.sv").write_text(TB)
        cmd = [
            VL / "bin/verilator",
            "--binary",
            "--timing",
            "--assert",
            "-Wno-fatal",
            "--top-module",
            "test",
            "-j",
            "2",
            "unit.sv",
            "test.sv",
        ]
        rc, text = run(w, cmd, t=160)
        if rc:
            print("build error", text[:400], text[-1100:], flush=True)
            return {"build": rc, "tail": text[-1100:]}
        out = []
        for i in ids:
            rc, txt = run(w, [w / "obj_dir/Vtest", "+FAULT=" + str(i)], t=22)
            out.append({"fault": i, "rc": rc, "log": txt[:350]})
            print(i, rc, txt[:140], flush=True)
        return {"build": 0, "source_sha256": sha(src.encode()), "cases": out}


def main():
    probe()
    k, _r, _h, f, _v = get()["0028"]
    src = next(iter(f.values()))
    out = {"id": k, "baseline": series(src, [0])}
    if out["baseline"]["build"] == 0:
        out["challenge"] = series(mutant(src), range(10))
    (H / "sva.json").write_text(json.dumps(out, indent=2) + "\n")


if __name__ == "__main__":
    main()
