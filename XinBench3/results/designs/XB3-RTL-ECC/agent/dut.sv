// Persistent faults, shortened extended Hamming code, independent syndrome network.
module dut(input clk,rst,input [26:0] x,output [25:0] y);
 wire [1:0] addr,wm;
 wire rd,protect;
 wire [7:0] din;
 wire [12:0] fault;
 assign {addr,rd,wm,protect,din,fault}=x;
 reg [12:0] mem[0:3];
 wire [12:0] raw=mem[addr]^fault;
 wire [3:0] syn;
 assign syn[0]=raw[0]^raw[2]^raw[4]^raw[6]^raw[8]^raw[10];
 assign syn[1]=raw[1]^raw[2]^raw[5]^raw[6]^raw[9]^raw[10];
 assign syn[2]=raw[3]^raw[4]^raw[5]^raw[6]^raw[11];
 assign syn[3]=raw[7]^raw[8]^raw[9]^raw[10]^raw[11];
 wire odd=^raw,nz=syn!=0,high=syn>12,full=wm==3,anyw=wm!=0;
 wire fix=(odd&(~high));
 wire badword=(high|(nz&(~odd)));
 wire commit=((~protect)&(full|(anyw&(~badword))));
 wire scrub=(((rd&(~commit))&(~protect))&fix);
 wire poison=((rd&(~commit))&badword);
 wire [12:0] corrected=raw^(fix?(13'b1 << ((nz?syn:4'd13)-1)):0);
 wire [7:0] clean={corrected[11:8],corrected[6:4],corrected[2]};
 wire [7:0] merged={wm[1]?din[7:4]:clean[7:4],wm[0]?din[3:0]:clean[3:0]};
 wire [7:0] d=commit?merged:clean;
 wire d0=d[0],d1=d[1],d2=d[2],d3=d[3],d4=d[4],d5=d[5],d6=d[6],d7=d[7];
 wire p1=((((d0^d3)^d6)^d1)^d4);
 wire p2=((((d0^d3)^d6)^d2)^d5);
 wire p4=(((d1^d2)^d3)^d7);
 wire p8=(((d4^d5)^d6)^d7);
 wire [11:0] cw={d[7:4],p8,d[3:1],p4,d[0],p2,p1};
 wire [12:0] stored=(commit|scrub)?{^cw,cw}:raw;
 assign y={fix,badword,commit,scrub,poison,(rd&&!poison)?d:8'b0,stored};
 integer j;
 always @(posedge clk) begin
  if(rst)for(j=0;j<4;j=j+1)mem[j]<=0;
  else mem[addr]<=stored;
 end
endmodule
