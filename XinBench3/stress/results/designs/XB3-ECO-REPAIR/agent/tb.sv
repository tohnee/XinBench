module tb;
 reg [22:0] x;
 wire [31:0] y;
 reg [31:0] answer;
 reg [54:0] vec [0:3044];
 integer wrong,j,k,edges,first;
 reg [31:0] got;
 
 dut design_u(x,y);
 initial begin
  $readmemh("stim.hex",vec);
  wrong=0;edges=0;first=-1;got=0;
  for(j=0;j<3045;j=j+1)begin
    {x,answer}=vec[j];#1;
    if(y!==answer)begin
      wrong=wrong+1;
      if(first<0)begin first=j;got=y;end
    end
    
  end
  $display("GATE %d %d %d %h",wrong,edges,first,got);
  $finish;
 end
endmodule