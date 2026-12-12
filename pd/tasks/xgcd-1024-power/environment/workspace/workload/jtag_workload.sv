// Pin-level JTAG workload for the 2,049-bit scan register in the GcdWrapper tapeout.
`timescale 1ns/1ps
module xgcd_workload;
  reg clk = 0, rst_n = 0;
  reg [37:0] io_in = 0;
  wire [37:0] io_out, io_oeb;
  GcdWrapper dut(.clk(clk), .rst_n(rst_n), .io_in(io_in), .io_oeb(io_oeb), .io_out(io_out));
  parameter integer CORE_HALF_NS = 50;
  always #(CORE_HALF_NS) clk = ~clk;
  integer fd, output_fd, index, n, poll;
  reg [1023:0] a, b;
  reg [2048:0] result, unused;
  string vector_file, output_file;

  // Set TMS/TDI in TCK low phase; capture TDO before the rising shift edge.
  task tick(input logic tms, input logic tdi, output logic tdo);
    io_in[32] = tms; io_in[28] = tdi;
    #250; tdo = io_out[13]; io_in[29] = 1;
    #500; io_in[29] = 0; #250;
  endtask
  task step(input logic tms);
    logic ignored;
    tick(tms,0,ignored);
  endtask
  task scan(input logic instruction, input integer count, input logic [2048:0] data,
            output logic [2048:0] observed);
    integer i;
    logic bit_out;
    observed = 0;
    step(1); if (instruction) step(1);
    step(0); step(0);
    for (i=0; i<count; i=i+1) begin
      tick(i==count-1,data[i],bit_out); observed[i]=bit_out;
    end
    step(1); step(0); step(0);
  endtask
  task ir(input logic [4:0] command);
    scan(1,5,command,unused);
  endtask
  task op(input logic [2:0] opcode);
    ir(5'h09); scan(0,3,opcode,unused);
  endtask
  initial begin
    if (!$value$plusargs("inputs=%s",vector_file) || !$value$plusargs("trace=%s",output_file))
      $fatal(1,"supply +inputs=... and +trace=...");
    fd=$fopen(vector_file,"r"); output_fd=$fopen(output_file,"w");
    if (!fd || !output_fd) $fatal(1,"cannot open workload");
    for (index=0; index<6; index=index+1) begin
      n=$fscanf(fd,"%h %h",a,b); if(n!=2) $fatal(1,"missing operands");
      rst_n=0; io_in=0; repeat(8) step(1);
      rst_n=1; io_in[27]=1; repeat(6) step(1); step(0);
      ir(5'h0a); scan(0,2,0,unused);
      ir(5'h08); scan(0,2049,{1'b0,b,a},unused); op(3'h1);
      result='0;
      for (poll=0; poll<4 && result[2048] !== 1'b1; poll=poll+1) begin
        repeat(4096) @(posedge clk);
        op(3'h2); ir(5'h08); scan(0,2049,0,result);
      end
      if(result[2048]!==1'b1 || $isunknown(result)) $fatal(1,"invalid completion");
      $fdisplay(output_fd,"%0d %h",index,result);
    end
    $fclose(output_fd); $fclose(fd); $finish;
  end
endmodule
