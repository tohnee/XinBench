module tb;
reg clk=0;
reg rst;
reg [18:0] x;
reg [19:0] expect_y;
wire [19:0] y;
reg [39:0] tests[0:2707];
integer i,wrong,first;
reg [19:0] got;
dut target(clk,rst,x,y);
initial begin
  $readmemh("tests.hex",tests);
  first=-1;wrong=0;got=0;
  for(i=0;i<2708;i=i+1)begin
    {rst,x,expect_y}=tests[i];
    #1;
    if(!rst && (y !== expect_y))begin
      wrong=wrong+1;
      if(first<0) begin first=i;got=y;end
    end
    clk=1;#1;clk=0;#1;
  end
  $display("CHECK %0d %0d %0h",wrong,first,got);
  $finish;
end
endmodule
