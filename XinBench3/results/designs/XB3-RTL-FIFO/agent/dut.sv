// Interleaved single-port SRAMs. Read is sampled before the active edge.
module dut(input clk,rst,input [18:0] x,output [19:0] y);
 wire pop,v0,v1;
 wire [7:0] d0,d1;
 assign {v0,d0,v1,d1,pop}=x;
 reg [7:0] even_mem[0:3],odd_mem[0:3];
 reg [3:0] count;
 reg [2:0] head,tail;
 reg rr;
 wire empty=count==0,full=count==8,last=count==7,oddcount=count[0];
 wire room1=((~full)&(((~pop)|empty)|oddcount));
 wire room2=((room1&(~last))&((~pop)|empty));
 wire lead1=(v1&((~v0)|rr));
 wire a0=(v0&(room2|(room1&(~lead1))));
 wire a1=(v1&(room2|(room1&lead1)));
 wire take=(pop&(((~empty)|v0)|v1));
 wire bypass=(empty&take);
 wire [7:0] first=lead1?d1:d0,second=lead1?d0:d1;
 wire [7:0] front=head[0]?odd_mem[head[2:1]]:even_mem[head[2:1]];
 wire [7:0] dout=take?(bypass?first:front):0;
 wire dual=a0&a1;
 wire wa=(a0|a1)&(!bypass|dual),wb=dual&!bypass;
 wire [7:0] data_a=bypass?second:first;
 wire [2:0] tail_b=tail+1;
 wire [1:0] we=wb?2'b11:(wa?(tail[0]?2'b10:2'b01):0);
 wire [1:0] re=(take&!bypass)?(head[0]?2'b10:2'b01):0;
 assign y={a0,a1,take,dout,count,we,re,(a0|a1)&lead1};
 integer k;
 always @(posedge clk) begin
  if(rst)begin
   rr<=0;count<=0;head<=0;tail<=0;
   for(k=0;k<4;k=k+1) begin even_mem[k]<=0;odd_mem[k]<=0;end
  end else begin
   if(v0&&v1&&(a0^a1)) rr<=a0;
   if(take&&!bypass)head<=head+1;
   count<=count+a0+a1-take;
   tail<=tail+wa+wb;
   if(we[0])even_mem[tail[0]?tail_b[2:1]:tail[2:1]]<=tail[0]?second:data_a;
   if(we[1])odd_mem[tail[0]?tail[2:1]:tail_b[2:1]]<=tail[0]?data_a:second;
  end
 end
endmodule
