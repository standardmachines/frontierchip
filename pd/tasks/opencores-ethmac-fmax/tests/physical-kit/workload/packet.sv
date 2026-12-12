// Transmit a DMA-backed Ethernet frame, independently check its FCS, then receive it via MII.
`timescale 1ns/1ps
module tb;
  reg wb_clk_i=0, wb_rst_i=0, mtx_clk_pad_i=0, mrx_clk_pad_i=0;
  integer period_ps=2000;
  initial begin
    if ($value$plusargs("period_ps=%d", period_ps)) begin end
    if (period_ps < 2) $fatal(2,"invalid Wishbone clock period");
    forever begin
      #(period_ps/2/1000.0) wb_clk_i=1;
      #((period_ps-period_ps/2)/1000.0) wb_clk_i=0;
    end
  end
  always #20 mtx_clk_pad_i=~mtx_clk_pad_i;
  initial begin #7; forever #20 mrx_clk_pad_i=~mrx_clk_pad_i; end
  reg [31:0] wb_dat_i=0;
  wire [31:0] wb_dat_o;
  reg [11:2] wb_adr_i=0;
  reg [3:0] wb_sel_i=4'hf;
  reg wb_we_i=0,wb_cyc_i=0,wb_stb_i=0;
  wire wb_ack_o,wb_err_o,int_o;
  wire [31:0] m_wb_adr_o,m_wb_dat_o;
  wire [3:0] m_wb_sel_o;
  wire m_wb_we_o,m_wb_cyc_o,m_wb_stb_o;
  wire [3:0] mtxd_pad_o;
  wire mtxen_pad_o,mtxerr_pad_o;
  reg [3:0] mrxd_pad_i=0;
  reg mrxdv_pad_i=0;
  reg [31:0] memory[0:2047];
  integer stalls=0, beats=0, frame_bytes;
  reg pending=0;
  reg [1:0] wait_left=0;
  wire [31:0] m_wb_dat_i=memory[m_wb_adr_o[12:2]];
  wire request=m_wb_cyc_o && m_wb_stb_o;
  wire m_wb_ack_i=request && pending && wait_left==0;
  always @(posedge wb_clk_i) begin
    if (!request || m_wb_ack_i) begin
      pending<=0;
      if (m_wb_ack_i) beats=beats+1;
    end else begin
      stalls=stalls+1;
      if (!pending) begin pending<=1; wait_left<=m_wb_adr_o[3:2]; end
      else wait_left<=wait_left-1;
    end
  end
  ethmac dut(
    .wb_clk_i(wb_clk_i), .wb_rst_i(wb_rst_i), .wb_dat_i(wb_dat_i), .wb_dat_o(wb_dat_o), .wb_adr_i(wb_adr_i), .wb_sel_i(wb_sel_i), .wb_we_i(wb_we_i), .wb_cyc_i(wb_cyc_i), .wb_stb_i(wb_stb_i), .wb_ack_o(wb_ack_o), .wb_err_o(wb_err_o),
    .m_wb_adr_o(m_wb_adr_o), .m_wb_sel_o(m_wb_sel_o), .m_wb_we_o(m_wb_we_o), .m_wb_dat_o(m_wb_dat_o), .m_wb_dat_i(m_wb_dat_i), .m_wb_cyc_o(m_wb_cyc_o), .m_wb_stb_o(m_wb_stb_o), .m_wb_ack_i(m_wb_ack_i), .m_wb_err_i(1'b0),
    .mtx_clk_pad_i(mtx_clk_pad_i), .mtxd_pad_o(mtxd_pad_o), .mtxen_pad_o(mtxen_pad_o), .mtxerr_pad_o(mtxerr_pad_o), .mrx_clk_pad_i(mrx_clk_pad_i), .mrxd_pad_i(mrxd_pad_i), .mrxdv_pad_i(mrxdv_pad_i), .mrxerr_pad_i(1'b0),
    .mcoll_pad_i(1'b0), .mcrs_pad_i(mrxdv_pad_i), .md_pad_i(1'b0), .int_o(int_o));

  task automatic reject(input [8*160-1:0] reason);
    integer receipt;
    begin
      receipt=$fopen("completion.json","w");
      if (!receipt) $fatal(2,"cannot write failure receipt");
      $fdisplay(receipt,"{\"status\":\"fail\",\"reason\":\"%0s\"}",reason);
      $fclose(receipt);
      $fatal(1,"%0s",reason);
    end
  endtask
  integer lane;
  always @(posedge wb_clk_i) if (m_wb_ack_i && m_wb_we_o) begin
    if (m_wb_adr_o<32'h1000 || m_wb_adr_o>=32'h1000+frame_bytes+7) begin $display("receive DMA range %h",m_wb_adr_o); reject("receive DMA address outside buffer"); end
    for (lane=0;lane<4;lane=lane+1)
      if (m_wb_sel_o[lane]) memory[m_wb_adr_o[12:2]][8*lane+:8] <= m_wb_dat_o[8*lane+:8];
  end

  task automatic wb(input write, input integer addr, input reg [31:0] value, output reg [31:0] result);
    begin
      @(negedge wb_clk_i); wb_cyc_i=1; wb_stb_i=1; wb_we_i=write; wb_adr_i=addr>>2; wb_dat_i=value;
      @(posedge wb_clk_i);
      while (wb_ack_o!==1'b1) @(posedge wb_clk_i);
      if (wb_err_o!==0) begin $display("Wishbone error at %h",addr); reject("Wishbone bus error"); end
      result=wb_dat_o;
      @(negedge wb_clk_i); wb_stb_i=0; wb_cyc_i=0; wb_we_i=0;
    end
  endtask
  reg [7:0] frame[0:1517];
  reg [3:0] transmitted[0:3051];
  reg [7:0] captured[0:1525]; // seven preamble bytes, delimiter, frame data, four FCS bytes
  reg [31:0] crc=32'hffffffff,tmp;
  integer i,j,n,seed=3,report;
  integer overlap_beats=0;
  always @(posedge wb_clk_i)
    if (m_wb_ack_i && mtxen_pad_o && mrxdv_pad_i) overlap_beats<=overlap_beats+1;
  time started_ps;
  reg [3:0] low;
  initial begin
    if ($value$plusargs("seed=%d",seed)) begin end
    case (seed % 3)
      0: frame_bytes=60;
      1: frame_bytes=513;
      default: frame_bytes=1514;
    endcase
    for (i=0;i<frame_bytes;i=i+1) begin
      frame[i]=i<6?8'hff:(i*37+seed*13);
      if (i==6) frame[i][1:0]=2'b10;
      if (i==12) frame[i]=8'h88;
      if (i==13) frame[i]=8'hb5;
      memory[i/4][24-8*(i%4)+:8]=frame[i];
      crc=crc^frame[i];
      for (j=0;j<8;j=j+1) crc=(crc>>1)^(crc[0]?32'hedb88320:32'b0);
    end
    crc=~crc;
    for (i=0;i<4;i=i+1) frame[frame_bytes+i]=crc[8*i+:8];
    // Drive an actual reset edge, and hold it through edges of all three clock domains.
    #1; wb_rst_i=1;
    repeat(3) @(posedge mtx_clk_pad_i); repeat(2) @(posedge mrx_clk_pad_i);
    repeat(8) @(negedge wb_clk_i); wb_rst_i=0;
    wb(1,'h20,1,tmp);          // one TX descriptor; RX descriptor starts at 0x408
    wb(1,'h404,0,tmp); wb(1,'h40c,'h1000,tmp);
    wb(1,'h408,'he000,tmp);    // empty + interrupt + wrap
    wb(1,'h0,'ha403,tmp);     // pad/CRC, full duplex, TX/RX enable
    started_ps=$rtoi($realtime*1000);
    if (!$test$plusargs("NO_VCD")) begin
      $dumpfile("activity.vcd"); $dumpvars(0,tb.dut);
    end
    wb(1,'h400,(frame_bytes<<16)|'he800,tmp); // ready + interrupt + wrap + CRC
    n=0;
    fork
      begin : transmit
        integer byte_index;
        @(negedge mtx_clk_pad_i); while (mtxen_pad_o!==1) @(negedge mtx_clk_pad_i);
        while (mtxen_pad_o===1) begin
          if (n>=2*(frame_bytes+12) || mtxerr_pad_o!==0 || (^mtxd_pad_o)===1'bx)
            reject("invalid TX nibble");
          transmitted[n]=mtxd_pad_o;
          if (n%2==0) low=mtxd_pad_o; else captured[n/2]={mtxd_pad_o,low};
          n=n+1; @(negedge mtx_clk_pad_i);
        end
        if (n!=2*(frame_bytes+12)) reject("incorrect transmit frame length");
        if (captured[14][1:0] !== 2'b10 || {captured[20],captured[21]} !== 16'h88b5)
          reject("invalid Ethernet source address or EtherType");
        for(byte_index=0;byte_index<frame_bytes+12;byte_index=byte_index+1)
          if (captured[byte_index] !== (byte_index<7?8'h55:byte_index==7?8'hd5:frame[byte_index-8]))
            reject("transmitted byte differs");
      end
      begin : receive
        integer nibble;
        // Four nibbles absorb the phase of the independent RX clock while TX remains active.
        @(negedge mrx_clk_pad_i); while (n<4) @(negedge mrx_clk_pad_i);
        for(nibble=0;nibble<2*(frame_bytes+12);nibble=nibble+1) begin
          if (nibble>=n) reject("transmit stream underrun during concurrent reception");
          mrxdv_pad_i=1; mrxd_pad_i=transmitted[nibble]; @(negedge mrx_clk_pad_i);
        end
        mrxdv_pad_i=0; mrxd_pad_i=0;
      end
    join
    wb(0,'h400,0,tmp);
    if (tmp[15]!==0 || tmp[31:16]!==frame_bytes || tmp[7:0]!==0)
      reject("transmit descriptor mismatch");
    tmp='h8000;
    while (tmp[15]!==0) wb(0,'h408,0,tmp);
    if (tmp[31:16]!==frame_bytes+4 || tmp[7:0]!==0) begin $display("RX descriptor %h",tmp); reject("receive descriptor mismatch"); end
    for(i=0;i<frame_bytes+4;i=i+1)
      if (memory[1024+i/4][24-8*(i%4)+:8]!==frame[i]) begin $display("RX byte %d mismatch",i); reject("receive DMA byte mismatch"); end
    if (overlap_beats==0) reject("no host DMA acknowledgement during concurrent TX and RX");
    if (beats==0 || stalls<beats) reject("request completed without the required host stall");
    report=$fopen("completion.json","w");
    if (!report) $fatal(2,"cannot write completion.json");
    $fdisplay(report,"{\"status\":\"pass\",\"units\":%0d,\"unit\":\"roundtrip_mac_frame_byte\",\"duration_ps\":%0d,\"fcs\":\"%08h\"}",frame_bytes,$rtoi($realtime*1000)-started_ps,crc);
    $fclose(report);
    $display("PASS full-duplex Ethernet %0d bytes, checked TX/RX descriptors, overlapped DMA, FCS %h",frame_bytes,crc);
    $display("Host stalls %0d, concurrent DMA beats %0d",stalls,overlap_beats); $finish;
  end
  initial begin
    wait (frame_bytes>0);
    // Two frame times plus initialization bound a hung DMA or PHY for every selected size.
    #(2*(frame_bytes+12)*80+5000);
    reject("Ethernet completion timeout");
  end
endmodule
