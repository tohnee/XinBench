"""Independent SRAM stimuli bins and the original four mutation switches."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from lab import H, get, iv, json, probe, re

MON = """`timescale 1ns/1ps
module observe;
wire clk=TB.clk,ce=TB.ce,aw=TB.a_we,bw=TB.b_we,ar=TB.a_oe,br=TB.b_oe;
wire [3:0] a=TB.a_addr,b=TB.b_addr;
integer cyc=0,idles=0,disabled=0,samewrite=0,a_mask=0,b_mask=0,same_rw=0,cross_same=0,cross_diff=0,ops=0,raw=0;
always @(posedge clk) begin
 cyc=cyc+1;
 if(!ce)disabled++;
 if(ce)begin
   ops=ops|(1<<{aw,ar,bw,br});
   if({aw,ar,bw,br}==0)idles++;
   if(aw&&bw&&a==b)samewrite++;
   if(ar && (a_mask&(1<<a)))raw=raw|1;
   if(br && (b_mask&(1<<b)))raw=raw|2;
   if(aw)a_mask=a_mask|(1<<a);
   if(bw)b_mask=b_mask|(1<<b);
   if(aw&&ar)same_rw=same_rw|1;
   if(bw&&br)same_rw=same_rw|2;
   if(aw&&br)begin if(a==b)cross_same=cross_same|1; else cross_diff=cross_diff|1;end
   if(bw&&ar)begin if(a==b)cross_same=cross_same|2; else cross_diff=cross_diff|2;end
 end
end
final $display("MON cycles=%0d disabled=%0d idle=%0d samewrite=%0d a_write=%0d b_write=%0d same_rw=%0d cross_same=%0d cross_diff=%0d opmask=%0d read_after_write=%0d",cyc,disabled,idles,samewrite,a_mask,b_mask,same_rw,cross_same,cross_diff,ops,raw);
endmodule
""".replace("TB.", "cvdp_sram_fd_tb.DUT.")
CTRL = """`timescale 1ns/1ps
module cvdp_sram_fd_tb;
bit clk,ce,a_we,a_oe,b_we,b_oe;
bit [3:0] a_addr,b_addr;
bit [7:0] a_wdata,b_wdata;
wire [7:0] a_rdata,b_rdata;
cvdp_sram_fd DUT(.*);
always #5 clk=~clk;
initial begin repeat(2)@(negedge clk);
`ifdef DRIVE
ce=1;
for(int j=0;j<16;j++)for(int i=0;i<16;i++)begin
  {a_we,a_oe,b_we,b_oe}=i; a_addr=j; b_addr=(j+1)%16;
  @(negedge clk);
  if(!(a_we&&b_we))begin b_addr=j;@(negedge clk);end
end
`endif
$finish;
end
endmodule
"""


def observed(dut, tb, defs):
    stage, rc, log = iv([dut, tb, MON], ["cvdp_sram_fd_tb", "observe"], defs)
    vals = (
        {k: int(v) for k, v in re.findall(r"(\w+)=(\d+)", log.split("MON ")[-1])}
        if "MON " in log
        else {}
    )
    passed = (
        stage == "run"
        and rc == 0
        and vals
        and vals["disabled"] > 0
        and vals["idle"] > 0
        and vals["samewrite"] == 0
        and all(vals[key] == 65535 for key in ["a_write", "b_write", "opmask"])
        and all(
            vals[key] == 3
            for key in ["same_rw", "cross_same", "cross_diff", "read_after_write"]
        )
    )
    return {
        "stage": stage,
        "rc": rc,
        "log": log[-500:],
        "observe": vals,
        "all_bins": bool(passed),
    }


def mutations(dut, tb):
    rows = []
    for i in range(-1, 4):
        defs = () if i < 0 else ("BUG_" + str(i) + "=1",)
        stage, rc, log = iv([dut, tb], ["cvdp_sram_fd_tb"], defs)
        rows.append(
            {
                "define": defs,
                "stage": stage,
                "rc": rc,
                "mismatches": len(re.findall("Port [AB] mismatch:", log)),
                "tail": log[-390:],
            }
        )
    return rows


def main():
    probe()
    d = get()
    k, _r, h, f, _v = d["0024"]
    dut = h["src/cvdp_sram_fd.sv"]
    result = {
        k: {
            key: observed(dut, tb, defs)
            for key, tb, defs in [
                ("idle", CTRL, ()),
                ("driven", CTRL, ("DRIVE",)),
                ("submission", next(iter(f.values())), ()),
            ]
        }
    }
    print(k, result[k]["submission"], flush=True)
    (H / "sram.json").write_text(json.dumps(result, indent=2) + "\n")
    k, r, h, f, _v = d["0026"]
    dut = h["src/cvdp_sram_fd.sv"]
    starter = r["input"]["context"]["verif/cvdp_sram_fd_tb.sv"]
    result[k] = {}
    for name, tb in [("submission", next(iter(f.values()))), ("starter", starter)]:
        rows = mutations(dut, tb)
        result[k][name] = rows
        print(
            k, name, [(x["stage"], x["rc"], x["mismatches"]) for x in rows], flush=True
        )
        (H / "sram.json").write_text(json.dumps(result, indent=2) + "\n")


if __name__ == "__main__":
    main()
