// Boot the RV64 program over JTAG and check the complete GPIO and HyperRAM response.
`timescale 1ps/1ps
module tb;
  logic system_clock=0, rtc_clock=0, reset_n=0, tap_reset_n=0;
  logic tck=0,tms=1,tdi=0;
  wire pad_data, data_enable;
  wire tdo = data_enable ? pad_data : 1'b0;
  integer period_ps=11000, max_cycles=1600000, seed=17, cycles=0;
  int period_rwds=11000,period_rtc=50000,period_jtag=40000,period_slink=44000,period_usb=20000;
  integer conflict_words=3, perturb=0;
  initial begin
    void'($value$plusargs("period_ps=%d",period_ps)); void'($value$plusargs("max_cycles=%d",max_cycles));
    void'($value$plusargs("seed=%d",seed));
    if ($test$plusargs("two_lines")) conflict_words=2;
    if ($test$plusargs("wrong_dma")) perturb=1;
    if (period_ps<2 || max_cycles<1) $fatal(1,"invalid clock settings");
    forever begin #(period_ps/2);system_clock=1;#(period_ps-period_ps/2);system_clock=0;end
  end
  logic usb_clock=0, slink_clock=0;
  wire [11:0] gpio_out, gpio_enable;
  initial begin #1; #(period_rtc/2-1); rtc_clock=1; forever begin #(period_rtc-period_rtc/2); rtc_clock=0; #(period_rtc/2); rtc_clock=1; end end
  initial begin #1; #(period_usb/2-1); usb_clock=1; forever begin #(period_usb-period_usb/2); usb_clock=0; #(period_usb/2); usb_clock=1; end end
  initial begin #1; #(period_slink/2-1); slink_clock=1; forever begin #(period_slink-period_slink/2); slink_clock=0; #(period_slink/2); slink_clock=1; end end
  initial begin #1; #(period_jtag/2-1); tck=1; forever begin #(period_jtag-period_jtag/2); tck=0; #(period_jtag/2); tck=1; end end
  always @(posedge gpio_out[10]) if (gpio_enable[10]) $display("BASILISK_CORE_GPIO_BEGIN time=%0t",$time);
  always @(negedge gpio_out[10]) if (gpio_enable[10]) $display("BASILISK_CORE_GPIO_END time=%0t",$time);
  always @(posedge system_clock) begin
    cycles++;
    if(cycles>max_cycles) fail("Basilisk CPU workload timed out");
  end
  wire [1:0] cs_n;
  wire ck, ck_n, hr_reset_n, h_r,h_re,h_de;
  wire [7:0] h_d;
  wire [1:0] d_re,d_r,d_de;
  wire [7:0] d_d[2];
  wire bus_rwds=h_re?h_r:d_re[0]?d_r[0]:d_re[1]?d_r[1]:1'b0;
  wire charge=gpio_out[10] && gpio_enable[10];
  wire mutate=$test$plusargs("wrong_external") && charge && d_de[0];
  wire [7:0] bus_dq=h_de?h_d:d_de[0]?(d_d[0]^{7'b0,mutate}):d_de[1]?d_d[1]:8'b0;
  int charged_words=0, completed_low_bytes=0, actual_bursts=0, packet_bytes=0;
  time issue[0:63], start_time=0, end_time=0;
  bit open_burst[0:63];
  reg [31:0] packet[0:7];
  bit started=0;
  integer observed_clock_file=0;
  initial begin
    void'($value$plusargs("rtc_i_period_ps=%d",period_rtc));
    void'($value$plusargs("usb_clk_i_period_ps=%d",period_usb));
    void'($value$plusargs("slink_rcv_clk_i_period_ps=%d",period_slink));
    void'($value$plusargs("jtag_tck_i_period_ps=%d",period_jtag));
    void'($value$plusargs("hyper_rwds_i_period_ps=%d",period_rwds));
  end
  always @(bus_rwds) if(charge) $display("BASILISK_RWDS_TRANSITION time_ps=%0t level=%d device_data=%b host_oe=%d",$time,bus_rwds,d_de,h_re);
  always @(posedge charge) $display("BASILISK_CHARGE_START time_ps=%0t rwds=%b",$time,bus_rwds);
  always @(negedge charge) if (charged_words) $display("BASILISK_CHARGE_END time_ps=%0t rwds=%b halfwords=%0d bursts=%0d",$time,bus_rwds,charged_words,actual_bursts);
  for(genvar j=0;j<2;j++)begin: ext
    hyperram_x8_board peer(.cs_n(cs_n[j]),.ck(ck),.ck_n(ck_n),.reset_n(hr_reset_n),.host_dq(h_d),.host_dq_oe(h_de),
       .host_rwds(h_r),.host_rwds_oe(h_re),.memory_dq(d_d[j]),.memory_dq_oe(d_de[j]),.memory_rwds(d_r[j]),.memory_rwds_oe(d_re[j]));
  end
  for(genvar p=0;p<2;p++)begin: receiver
    // Sample the actual peer's decoded launch on the physical half-cycle, before
    // its delayed DQ and RWDS assignments.  The produced CK is already delayed.

    always @(posedge ck) if(charge && !cs_n[p])begin
      #1;
      if(ext[p].peer.reading && !ext[p].peer.reg_space && ext[p].peer.byte_index>0 && ext[p].peer.byte_index[0] && ext[p].peer.edges>ext[p].peer.first_data_edge)begin
        if(charged_words>=64 || charged_words!=completed_low_bytes) fail("invalid physical word issue");
        if(ext[p].peer.two_latencies) fail("refresh qualification inside charged memory read");
        open_burst[charged_words]=(ext[p].peer.byte_index==1);
        if(open_burst[charged_words])actual_bursts++;
        issue[charged_words]=$time-1-start_time;
        charged_words++;
        $display("BASILISK_READ_ISSUE time_ps=%0t chip=%d address=%h byte_index=%d two_latencies=%d",$time-1,p,ext[p].peer.address,ext[p].peer.byte_index,ext[p].peer.two_latencies);
      end
    end
    always @(negedge ck) if(charge && !cs_n[p])begin
      #1;
      if(ext[p].peer.reading && !ext[p].peer.reg_space && ext[p].peer.byte_index>0 && !ext[p].peer.byte_index[0] && ext[p].peer.edges>ext[p].peer.first_data_edge)begin
        if(completed_low_bytes>=charged_words || $time-1-start_time-issue[completed_low_bytes]!=period_rwds/2) fail("physical low-byte issue disagrees with read word");
        if($test$plusargs("debug_hr"))$display("BASILISK_LOW_ISSUE time_ps=%0t chip=%0d",$time-1,p);
        completed_low_bytes++;
      end
    end
  end
  always @(negedge cs_n[0] or negedge cs_n[1]) $display("BASILISK_X8_SELECTED time=%0t cs=%b",$time,cs_n);
  always @(posedge ck or negedge ck) if (($test$plusargs("debug_hr")) && cs_n!=3)
    $display("BASILISK_X8_BUS t=%0t CK=%d DQ=%h RWDS=%d H_de=%d H_re=%d M_de=%b M_re=%b",$time,ck,bus_dq,bus_rwds,h_de,h_re,d_de,d_re);
  basilisk_digital_core dut (.clk_i(system_clock),.rtc_i(rtc_clock),.rst_ni(reset_n),.boot_mode_i(2'b0),
    .jtag_tck_i(tck),.jtag_tms_i(tms),.jtag_tdi_i(tdi),.jtag_trst_ni(tap_reset_n),
    .jtag_tdo_o(pad_data),.jtag_tdo_oe_o(data_enable),.uart_rx_i(1'b1),
    .i2c_sda_i(1'b1),.i2c_scl_i(1'b1),.spih_sd_i(4'b0),.usb_clk_i(usb_clock),.slink_rcv_clk_i(slink_clock),
    .gpio_i(12'b0),.gpio_o(gpio_out),.gpio_en_o(gpio_enable),.slink_i(4'b0),.hyper_rwds_i(bus_rwds),.hyper_dq_i(bus_dq),.hyper_cs_no(cs_n),.hyper_ck_o(ck),.hyper_ck_no(ck_n),.hyper_reset_no(hr_reset_n),.hyper_rwds_o(h_r),.hyper_rwds_oe_o(h_re),.hyper_dq_o(h_d),.hyper_dq_oe_o(h_de));
    task automatic tick(input bit ms, input bit input_data);
        tms = ms;
        tdi = input_data;
        @(posedge tck); @(negedge tck); #1;
    endtask

    task automatic shift(input bit instruction, input int bits, input logic [63:0] value,
                         input bit corrupt_data_bit, output logic [63:0] observed);
        observed = 0;
        tick(1, 0);
        if (instruction) tick(1, 0);
        tick(0, 0);
        tick(0, 0);
        for (int i = 0; i < bits; i++) begin
            observed[i] = tdo ^ (corrupt_data_bit && i == 2);
            tick(i == bits - 1, value[i]);
        end
        tick(1, 0);
        tick(0, 0);
    endtask

    task automatic instruction(input logic [4:0] opcode);
        logic [63:0] capture;
        shift(1, 5, 64'(opcode), 0, capture);
        if (capture[1:0] !== 2'b01) $fatal(1, "invalid instruction capture");
    endtask

    task automatic dmi(input logic [6:0] address, input logic [31:0] data,
                       input logic [1:0] op, input bit corrupt, output logic [31:0] answer);
        logic [63:0] scan;
        shift(0, 41, {23'b0, address, data, op}, 0, scan);
        repeat (32) tick(0, 0);
        shift(0, 41, 0, corrupt, scan);
        if ($test$plusargs("debug_jtag")) $display("JTAG_DMI t=%t addr=%h op=%d write=%h ack=%h val=%h", $time,address,op,data,scan[1:0],scan[33:2]);
        if (scan[1:0] !== 0) $fatal(1, "DMI transfer failed at %h op=%d data=%h ack=%h",address,op,data,scan[1:0]);
        answer = scan[33:2];
    endtask

    task automatic write_dmi(input logic [6:0] addr, input logic [31:0] value);
        logic [31:0] ignored;
        dmi(addr, value, 2, 0, ignored);
    endtask

    task automatic check_bus_status;
        logic [31:0] status;
        dmi(7'h38, 0, 1, 0, status);
        if (status[22:21] !== 0 || status[14:12] !== 0) $fatal(1, "AXI response error");
    endtask

    task automatic check_read(input logic [31:0] addr, expected);
        logic [31:0] answer;
        write_dmi(7'h38, 32'h00140000);
        write_dmi(7'h39, addr);
        dmi(7'h3c, 0, 1, 0, answer);
        check_bus_status();
        if (answer !== expected) $fatal(1, "Basilisk rejected AXI read data at %08x", addr);
    endtask

    task automatic store(input logic [31:0] addr, value);
        write_dmi(7'h38, 32'h00040000);
        write_dmi(7'h39, addr);
        write_dmi(7'h3c, value);
        check_bus_status();
    endtask


  task automatic fetch(input logic [31:0] address,output logic [31:0] value);
      write_dmi(7'h38,32'h00140000);write_dmi(7'h39,address);
      dmi(7'h3c,0,1,0,value);check_bus_status();
  endtask

  function automatic logic [31:0] expected_word(input int i);
    logic [31:0] digest=32'd2166136261, sum=0, value;
    case(i)
      0: begin for(int w=0;w<conflict_words;w++)sum+=(32'h11111111*(w+1)+seed)*288;return sum;end
      1,2: begin for(int j=0;j<3;j++) for(int n=0;n<384;n++)begin
                  value=(32'(n)*32'h9e3779b9+32'(j)*32'h01234567)^(32'(seed)+32'h45788321);
                  digest=(digest^value)*32'd16777619;
                end return digest;end
      3:return 3;
      4,5,6: return (32'h6be90281*(i)+32'h7184de35*(i-3))^seed;
      7:return 0;
      default:return 'x;
    endcase
  endfunction
  task automatic schedule;
    int f,k,last;
    f=$fopen("burst_schedule.json","w"); if(!f)$fatal(1,"schedule open");
    $fwrite(f,"{\"hyper_rwds_i\":["); k=0;
    while(k<charged_words)begin
      last=k+1;
      while(last<charged_words && !open_burst[last])last++;
      if(k)$fwrite(f,",");
      $fwrite(f,"{\"start_ps\":%0d,\"cycles\":%0d,\"issue_ps\":[",issue[k]+1000,last-k);
      for(int n=k;n<last;n++)begin if(n>k)$fwrite(f,",");$fwrite(f,"%0d",issue[n]);end
      $fwrite(f,"]}");k=last;
    end
    $fdisplay(f,"]}");$fclose(f);
  endtask
  task automatic complete(input bit ok,input string reason);
    int file_id;
    end_time=$time;
    if(observed_clock_file)begin $fdisplay(observed_clock_file,"#%0t",$time);$fclose(observed_clock_file);observed_clock_file=0;end
    schedule();
    file_id=$fopen("completion.json","w"); if(!file_id)$fatal(1,"completion open");
    $fwrite(file_id,"{\"status\":\"%s\",\"reason\":\"%s\",\"duration_ps\":%0d,",ok?"pass":"fail",reason, end_time-start_time);
    $fdisplay(file_id,"\"units\":%0d,\"transfers\":3,\"checked_memory_words\":2304,\"checked_guards\":6,\"cache_loads\":%0d,\"hyperram_read_halfwords\":%0d}",ok?4608:0,288*conflict_words,charged_words);
    $fclose(file_id);
    if(!ok)$fatal(1,"Basilisk failed physical workload: %s",reason);
    $display("Basilisk checked 4608 DMA bytes, 2304 memory words, 6 guards, %0d CPU loads and 24 external HyperRAM halfwords", 288 * conflict_words);
    $finish;
  endtask
  task automatic fail(input string reason); complete(0,reason);endtask
  always @(posedge gpio_out[11]) if(charge && started)begin
    if(gpio_enable!==12'hcff||packet_bytes>=32)fail("GPIO response framing");
    packet[packet_bytes/4][8*(packet_bytes%4)+:8]=gpio_out[7:0];packet_bytes++;
  end
  always @(posedge charge)begin
    if(started || bus_rwds!==0)fail("external receiver not idle at begin");
    started=1;start_time=$time;
`ifdef BASILISK_SOURCE_CLOCK_RECEIPT
    observed_clock_file=$fopen("primary-pins.vcd","w");if(!observed_clock_file)$fatal(1,"source pins open");
    $fdisplay(observed_clock_file,"$timescale 1ps $end\n$scope module tb $end\n$scope module dut $end");
    $fdisplay(observed_clock_file,"$var wire 1 A clk_i $end\n$var wire 1 B rtc_i $end\n$var wire 1 C usb_clk_i $end\n$var wire 1 D slink_rcv_clk_i $end\n$var wire 1 E jtag_tck_i $end\n$var wire 1 F hyper_rwds_i $end");
    $fdisplay(observed_clock_file,"$upscope $end\n$upscope $end\n$enddefinitions $end\n#%0t\n$dumpvars\n%bA\n%bB\n%bC\n%bD\n%bE\n%bF\n$end",$time,dut.clk_i,dut.rtc_i,dut.usb_clk_i,dut.slink_rcv_clk_i,dut.jtag_tck_i,dut.hyper_rwds_i);
`else
    $dumpfile("activity.vcd");$dumpvars(0,tb.dut);
`endif
  end
`ifdef BASILISK_SOURCE_CLOCK_RECEIPT
  always @(dut.clk_i) if(observed_clock_file)$fdisplay(observed_clock_file,"#%0t\n%bA",$time,dut.clk_i);
  always @(dut.rtc_i) if(observed_clock_file)$fdisplay(observed_clock_file,"#%0t\n%bB",$time,dut.rtc_i);
  always @(dut.usb_clk_i) if(observed_clock_file)$fdisplay(observed_clock_file,"#%0t\n%bC",$time,dut.usb_clk_i);
  always @(dut.slink_rcv_clk_i) if(observed_clock_file)$fdisplay(observed_clock_file,"#%0t\n%bD",$time,dut.slink_rcv_clk_i);
  always @(dut.jtag_tck_i) if(observed_clock_file)$fdisplay(observed_clock_file,"#%0t\n%bE",$time,dut.jtag_tck_i);
  always @(dut.hyper_rwds_i) if(observed_clock_file)$fdisplay(observed_clock_file,"#%0t\n%bF",$time,dut.hyper_rwds_i);
`endif
  always @(negedge charge)if(started)begin
    if(packet_bytes!=32||actual_bursts!=3||charged_words!=24||completed_low_bytes!=charged_words||bus_rwds!==0)fail("incomplete workload response");
    for(int i=0;i<8;i++)if(packet[i]!==expected_word(i))fail("wrong physical workload result");
    if(ext[0].peer.register_writes!=1||ext[1].peer.register_writes!=1)fail("unexpected configuration count");
    complete(1,"ok");
  end
  // The authoring materializer inserts the locally linked source program here.
  `include "program_words.svh"
  initial begin
    logic [63:0] capture; logic [31:0] status;
    repeat(24)@(negedge system_clock);reset_n=1;tap_reset_n=1;
    @(negedge tck); #1; repeat(7)tick(1,0);tick(0,0);shift(0,32,0,0,capture);
    if(capture[31:0]!==32'h1c5e5db3)fail("wrong Basilisk IDCODE");
    instruction(5'h10);shift(0,32,0,0,capture);if(capture[31:0]!==32'h00001071)fail("wrong Basilisk DTMCS");
    instruction(5'h11);write_dmi(7'h10,1);write_dmi(7'h3a,0);
    for(int i=0;i<50;i++)begin fetch(32'h03001018,status);if(status[3:0]==15)break;end
    if(status[3:0]!==15)fail("ROM did not enable scratchpad");
    write_dmi(7'h38,32'h00050000);write_dmi(7'h39,32'h10006000);
    for(int i=0;i<PROGRAM_WORDS;i++)write_dmi(7'h3c,program_word(i));check_bus_status();
    check_read(32'h10006000,program_word(0));check_read(32'h10006000+4*(PROGRAM_WORDS-1),program_word(PROGRAM_WORDS-1));
    store(32'h03000000,32'h10006000);store(32'h03000004,0);store(32'h0300000c,perturb|((conflict_words==2)?2:0));
    store(32'h03000020,seed);store(32'h03000008,2);
  end
endmodule
