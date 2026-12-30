module tb;
 reg [23:0] x;
 wire [7:0] y;
 reg [7:0] answer;
 reg [31:0] vec [0:921];
 integer wrong,j,k,edges,first;
 reg [7:0] got;
 wire [31:0] taps; reg [31:0] prev;
 dut design_u(x,y,taps);
 initial begin
  $readmemh("stim.hex",vec);
  wrong=0;edges=0;first=-1;got=0;
  for(j=0;j<922;j=j+1)begin
    {x,answer}=vec[j];#1;
    if(y!==answer)begin
      wrong=wrong+1;
      if(first<0)begin first=j;got=y;end
    end
    if(j>0 && j<256) for(k=0;k<32;k=k+1) edges=edges+(prev[k]^taps[k]); prev=taps;
  end
  $display("GATE %d %d %d %h",wrong,edges,first,got);
  $finish;
 end
endmodule