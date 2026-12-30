// Two bank transaction front end. Each service atom models one bank operation.
module dut(input clk, rst, input [9:0] x, output [7:0] y);
 wire v0,w0,u0,v1,w1,u1;
 wire [1:0] r0,r1;
 assign {v0,w0,r0,u0,v1,w1,r1,u1}=x;
 reg [2:0] b0,b1;
 reg [1:0] open0,open1;
 reg valid0,valid1,lastw,turn,rr;
 reg [3:0] due;
 wire free0=b0==0,free1=b1==0;
 wire hit0=valid0&&(open0==r0),hit1=valid1&&(open1==r1);
 wire same0=lastw==w0,same1=lastw==w1;
 wire ge2=due>=2,ge3=due>=3,ge4=due>=4,ge5=due>=5;
 wire safe0=(((v0&free0)&((~turn)|same0))&((ge5|(ge4&(~w0)))|(hit0&(ge3|(ge2&(~w0))))));
 wire safe1=(((v1&free1)&((~turn)|same1))&((ge5|(ge4&(~w1)))|(hit1&(ge3|(ge2&(~w1))))));
 wire pick1=((u1&(~u0))|((u1|(~u0))&((hit1&(~hit0))|((hit1|(~hit0))&((same1&(~same0))|((same1|(~same0))&rr))))));
 wire service=((((~ge5)&free0)&free1)&(~(safe0|safe1)));
 wire g0=!service & safe0 & (!safe1 | !pick1);
 wire g1=!service & safe1 & (!safe0 |  pick1);
 assign y={service,g0,g1,(g0&hit0)|(g1&hit1),due};
 always @(posedge clk) begin
  if (rst) begin
   b0<=0;b1<=0;valid0<=0;valid1<=0;open0<=0;open1<=0;lastw<=0;turn<=0;rr<=0;due<=12;
  end else if (service) begin
   due<=12;b0<=2;b1<=2;valid0<=0;valid1<=0;turn<=0;
  end else begin
   due<=due==0?0:due-1;
   turn<=g0|g1;
   if (b0!=0) b0<=b0-1;
   if (b1!=0) b1<=b1-1;
   if(g0) begin
    b0<=hit0?(w0?2:1):(w0?4:3);
    valid0<=1;open0<=r0;rr<=1;lastw<=w0;
   end
   if(g1) begin
    b1<=hit1?(w1?2:1):(w1?4:3);
    valid1<=1;open1<=r1;rr<=0;lastw<=w1;
   end
  end
 end
endmodule
