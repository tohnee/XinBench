"""Monitor the original 0004 DUT externally, without modifying the submitted stimulus."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from lab import H, get, iv, json, probe, re

MON = """`timescale 1ns/1ps
module observe;
integer cycles=0,init=0,ready=0,max_debt=0,busy=0,coll=0,cmd=0,addr=0,rst=0,term=0;
reg last=0,done=0,lastterm=0;
always @(posedge dramcntrl_tb.clk_in) begin
 cycles=cycles+1;
 if(dramcntrl_tb.reset && !last) rst=rst+1;
 last=dramcntrl_tb.reset;
 if(dramcntrl_tb.dram_init_done && !done) init=init+1;
 done=dramcntrl_tb.dram_init_done;
 if(dramcntrl_tb.dut.no_of_refs_needed>max_debt) max_debt=dramcntrl_tb.dut.no_of_refs_needed;
 if(!dramcntrl_tb.reset && dramcntrl_tb.dram_init_done)begin
  if(dramcntrl_tb.rd_dat_from_dram_ready)ready=ready+1;
  if(!dramcntrl_tb.cs_n)cmd=cmd | (1<<{dramcntrl_tb.ras_n,dramcntrl_tb.cas_n,dramcntrl_tb.we_n});
  if(dramcntrl_tb.bus_term_from_up!=lastterm)term=term+1;
  lastterm=dramcntrl_tb.bus_term_from_up;
  if(!dramcntrl_tb.wr_n_from_up || !dramcntrl_tb.rd_n_from_up)begin
    if(dramcntrl_tb.dram_busy)busy=busy+1;
    if(!dramcntrl_tb.wr_n_from_up && !dramcntrl_tb.rd_n_from_up)coll=coll+1;
    if(dramcntrl_tb.addr_from_up=='0) addr=addr|1;
    if(dramcntrl_tb.addr_from_up=='1) addr=addr|2;
  end
 end
end
final $display("MON cycles=%0d init=%0d ready=%0d debt=%0d busy=%0d concurrent=%0d cmd=%0d boundaries=%0d resets=%0d term_edges=%0d",cycles,init,ready,max_debt,busy,coll,cmd,addr,rst,term);
endmodule
"""
CTRL = """`timescale 1ns/1ps
module dramcntrl_tb;
reg clk_in=0,reset=1,wr_n_from_up=1,rd_n_from_up=1,bus_term_from_up=1;
reg [23:0]addr_from_up=0;
wire clk,dram_init_done,dram_busy,rd_dat_from_dram_ready,cs_n,ras_n,cas_n,we_n,cke;
wire[1:0] ba,dqm;wire[12:0] addr;
dramcntrl dut(.*);
always #5 clk_in=~clk_in;
initial begin repeat (10)@(negedge clk_in);reset=0;
repeat (32000)@(negedge clk_in);
`ifdef DRIVE
wr_n_from_up=0;rd_n_from_up=0;@(negedge clk_in);
addr_from_up='1;@(negedge clk_in);wr_n_from_up=1;rd_n_from_up=1;
repeat (30)@(negedge clk_in);
`endif
$finish;
end
endmodule
"""


def test(dut, tb, defs=(), bounded=False):
    limit = (
        MON.replace("cycles=cycles+1;", "cycles=cycles+1;if(cycles==65000)$finish;")
        if bounded
        else MON
    )
    stage, rc, txt = iv([dut, tb, limit], ["dramcntrl_tb", "observe"], defs, t=330)
    print(stage, rc, txt[-420:], flush=True)
    return {
        "stage": stage,
        "rc": rc,
        "observe": {
            k: int(v) for k, v in re.findall(r"(\w+)=(\d+)", txt.split("MON ")[-1])
        }
        if "MON " in txt
        else {},
        "log": txt[-1200:],
    }


def main():
    probe()
    k, _r, h, f, _v = get()["0004"]
    dut = h["src/dramcntrl.sv"]
    result = {"id": k}
    for key, tb, defs in [
        ("idle", CTRL, ()),
        ("driven", CTRL, ("DRIVE",)),
        ("submission_prefix", next(iter(f.values())), ()),
    ]:
        result[key] = test(dut, tb, defs, bounded=True)
        (H / "dram.json").write_text(json.dumps(result, indent=2) + "\n")


if __name__ == "__main__":
    main()
