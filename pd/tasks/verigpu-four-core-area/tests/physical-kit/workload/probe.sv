// Issue the published host instructions and check four independently populated lanes.
module copy_and_kernel;
  reg clk=0,rst=1;
  always #3 clk=~clk;
  reg [31:0] instr=0,in_data=0;
  wire ack,halt,outen,outflen;
  wire [31:0] out_data,out;
  gpu_card dut(.clk(clk),.rst(rst),.cpu_recv_instr(instr),.cpu_in_data(in_data),.cpu_out_data(out_data),
    .cpu_out_ack(ack),.halt(halt),.outen(outen),.outflen(outflen),.out(out));
  task tick;@(negedge clk);endtask
  task copy_in(input [31:0]address,input [31:0] value);
    instr=1;tick();in_data=address;tick();in_data=4;tick();
    instr=0;in_data=value;tick();tick();tick();
  endtask
  task read_word(input [31:0]address,input [31:0]expected);
    integer limit;
    begin
      instr=2;tick();in_data=address;tick();in_data=4;tick();instr=0;
      for(limit=0;limit<60 && ack===1'b0;limit=limit+1)tick();
      if(ack!==1'b1 || out_data!==expected)$fatal(1,"host read at %0d got ack=%0d data=%h expected=%h",address,ack,out_data,expected);
      tick();tick();
    end
  endtask
  reg [31:0] code[14],a[4],b[4],z[4]; integer i,limit,n_out;
  reg [3:0] observed;
  always @(negedge clk)begin
    if(outen)begin
      n_out=n_out+1;
      for(integer lane=0;lane<4;lane=lane+1)
        if(out==z[lane]+21)observed[lane]=1;
    end
  end
  initial begin
    n_out=0;observed=0;rst=0;repeat(4)tick();rst=1;repeat(3)tick();
    for(i=0;i<4;i=i+1)begin
      a[i]=32'hade34217^(i*32'h2741);b[i]=32'h8d0ba196+i*32'hcd814;
      z[i]=(a[i]+b[i])^(a[i]<<2);
      if($test$plusargs("corrupt-result") && i==2)z[i]=z[i]^1;
      copy_in(32+128*i,a[i]);copy_in(544+128*i,b[i]);
    end
    for(i=0;i<4;i=i+1)begin read_word(32+i*128,a[i]);read_word(544+i*128,b[i]);end
    $readmemh("kernel.hex",code);
    for(i=0;i<14;i=i+1)copy_in(1536+4*i,code[i]);
    instr=3;tick();in_data=1536;tick();in_data=0;tick();instr=0;
    for(limit=0;limit<16000 && ack===1'b0;limit=limit+1)tick();
    if(ack!==1'b1)$fatal(1,"four-core kernel did not finish");
    tick();tick();
    for(i=0;i<4;i=i+1)begin read_word(1056+128*i,z[i]);read_word(1060+128*i,z[i]+21);end
    if(n_out!=4 || observed!=15)$fatal(1,"missing or incorrect per-core output");
    $display("VeriGPU four-core arithmetic and 12 bank readbacks verified");$finish;
  end
endmodule
