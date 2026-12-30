// R/B is an externally synchronized input.
module dut(input clk,rst,input [5:0] x,output [14:0] y);
 wire req,wp,rb,sv,sf,cancel;
 assign {req,wp,rb,sv,sf,cancel}=x;
 reg [1:0] st,attempt;
 reg [3:0] age;
 reg hi1;
 wire idle=st==0,lowwait=st==1,highwait=st==2,statuswait=st==3;
 wire lasttry=attempt==2,limit=age==7;
 wire launch=(((idle&req)&(~cancel))&(~wp));
 wire denied=(((idle&req)&(~cancel))&wp);
 wire qualified=(rb&(statuswait|(highwait&hi1)));
 wire ack=(((qualified&sv)&(~cancel))&(~sf));
 wire expire=((((~idle)&(~cancel))&limit)&(~(qualified&sv)));
 wire retry=((expire|(((qualified&sv)&(~cancel))&sf))&(~(wp|lasttry)));
 wire fail=(((~idle)&cancel)|((expire|(((qualified&sv)&(~cancel))&sf))&(wp|lasttry)));
 assign y={launch,denied,qualified,ack,fail,retry,expire,st,attempt,age};
 always @(posedge clk) begin
  if(rst)begin st<=0;attempt<=0;age<=0;hi1<=0;end
  else if(launch||retry)begin st<=1;age<=0;hi1<=0;attempt<=retry?attempt+1:0;end
  else if(ack||fail||idle)begin st<=0;age<=0;attempt<=0;hi1<=0;end
  else begin
   age<=age+1;
   hi1<=highwait&&rb;
   if(lowwait&&!rb)st<=2;
   else if(highwait&&qualified)st<=3;
   else if(statuswait&&!rb)st<=2;
  end
 end
endmodule
