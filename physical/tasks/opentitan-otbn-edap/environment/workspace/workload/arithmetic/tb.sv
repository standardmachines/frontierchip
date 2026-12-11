// SPDX-License-Identifier: Apache-2.0
// TileLink host and fixed-rate OTP/EDN service models for a complete OTBN arithmetic job.
// The parity matrices below are from lowRISC's Apache-2.0 prim_secded_inv_*_enc modules.
`timescale 1ps/1ps
module tb;
  reg clk_i=0, clk_edn_i=0, clk_otp_i=0, rst_ni=0;
  reg [108:0] tl_i=0;
  wire [65:0] tl_o;
  wire rnd_req, urnd_req, otp_req;
  reg [31:0] rnd=32'hd173621b, urnd=32'h6192f4ab;
  reg [3:0] rnd_count=0, urnd_count=0;
  reg rnd_active=0, urnd_active=0, otp_ack=0;
  wire rnd_ack=rnd_active && !rnd_count[0], urnd_ack=urnd_active && !urnd_count[0];
  integer period_ps, edn_period_ps, otp_period_ps, max_cycles;
  initial begin
    if (!$value$plusargs("period_ps=%d",period_ps) ||
        !$value$plusargs("clk_edn_i_period_ps=%d",edn_period_ps) ||
        !$value$plusargs("clk_otp_i_period_ps=%d",otp_period_ps) ||
        !$value$plusargs("max_cycles=%d",max_cycles)) $fatal(1,"missing sealed periods or cycle limit");
    if (period_ps<2 || edn_period_ps<2 || otp_period_ps<2 || max_cycles<1) $fatal(1,"invalid limits");
  end
  initial begin wait(period_ps>0); forever begin #(period_ps/2) clk_i=1; #(period_ps-period_ps/2) clk_i=0; end end
  initial begin wait(edn_period_ps>0); forever begin #(edn_period_ps/2) clk_edn_i=1; #(edn_period_ps-edn_period_ps/2) clk_edn_i=0; end end
  initial begin wait(otp_period_ps>0); forever begin #(otp_period_ps/2) clk_otp_i=1; #(otp_period_ps-otp_period_ps/2) clk_otp_i=0; end end

  // The endpoint grants eight 32-bit words on alternate endpoint clocks per request.
  always @(posedge clk_edn_i) if (rst_ni) begin
    if (!rnd_active) rnd_active<=rnd_req;
    else begin rnd_count<=rnd_count+1; if(rnd_count==15) rnd_active<=0; end
    if (!urnd_active) urnd_active<=urnd_req;
    else begin urnd_count<=urnd_count+1; if(urnd_count==15) urnd_active<=0; end
    if (rnd_ack) rnd<={rnd[30:0],rnd[31]^rnd[21]^rnd[1]^rnd[0]};
    if (urnd_ack) urnd<={urnd[30:0],urnd[31]^urnd[21]^urnd[1]^urnd[0]};
  end
  always @(posedge clk_otp_i) if (rst_ni) otp_ack <= otp_req && !otp_ack;

  otbn dut (.clk_i(clk_i), .rst_ni(rst_ni), .tl_i(tl_i), .tl_o(tl_o),
    .alert_rx_i(8'h55), .lc_escalate_en_i(4'ha), .lc_rma_req_i(4'ha),
    .ram_cfg_imem_i(12'h0), .ram_cfg_dmem_i(12'h0), .clk_edn_i(clk_edn_i),
    .rst_edn_ni(rst_ni), .edn_rnd_o(rnd_req), .edn_urnd_o(urnd_req),
    .edn_rnd_i({rnd_ack,1'b1,rnd}), .edn_urnd_i({urnd_ack,1'b1,urnd}),
    .clk_otp_i(clk_otp_i), .rst_otp_ni(rst_ni), .otbn_otp_key_o(otp_req),
    .otbn_otp_key_i({otp_ack,128'h8d31a9b657240fdce411c9c7daa93672,64'h647c1adbb2c64035,1'b1}),
    .keymgr_key_i(769'b0), .kmac_data_i(772'b0));

  function automatic [6:0] data_ecc(input [31:0] d);
    data_ecc={^(d&32'h98505586),^(d&32'h2dcc624c),^(d&32'hc2c1323b),
              ^(d&32'h31234ed1),^(d&32'h413d89aa),^(d&32'hdeba8050),^(d&32'h2606bd25)} ^ 7'h2a;
  endfunction
  function automatic [6:0] command_ecc(input [56:0] d);
    command_ecc={^(d&57'h1fbdda769a46910),^(d&57'h1f7bb56d5525488),^(d&57'h1ef76cdb2c93244),
                 ^(d&57'h1deee3b8e388e22),^(d&57'h1bde1f87e0781e1),^(d&57'h17c1ff801ff801f),
                 ^(d&57'h103fff800007fff)} ^ 7'h2a;
  endfunction
  integer fd;
  time started;
  task automatic fail(input string detail);
    begin
      fd=$fopen("completion.json","w"); if (!fd) $fatal(1,"cannot write completion");
      $fdisplay(fd,"{\"status\":\"fail\",\"reason\":\"%s\"}",detail); $fclose(fd);
      $fatal(1,"%s",detail);
    end
  endtask
  initial begin wait(max_cycles>0); repeat(max_cycles) @(posedge clk_i); fail("cycle limit"); end

  task automatic transaction(input bit write_req,input [31:0] addr,input [31:0] data,output [31:0] result);
    reg [2:0] op;
    begin
      op=write_req ? 3'd0 : 3'd4;
      @(negedge clk_i);
      tl_i={1'b1,op,3'd0,2'd2,8'd0,addr,4'hf,data,5'd0,4'h9,
            command_ecc({14'd0,4'h9,addr,op,4'hf}),data_ecc(data),1'b0};
      do @(posedge clk_i); while (tl_o[0] !== 1'b1);
      @(negedge clk_i); tl_i[108]=0; tl_i[0]=1;
      do @(posedge clk_i); while (tl_o[65] !== 1'b1);
      if (tl_o[1] !== 1'b0 || tl_o[64:62] !== (write_req ? 3'd0 : 3'd1) ||
          tl_o[58:57] !== 2'd2 || tl_o[56:49] !== 8'd0)
        fail("TileLink response");
      result=tl_o[47:16];
      if (!write_req && tl_o[8:2] !== data_ecc(result)) fail("TileLink data integrity");
      @(negedge clk_i); tl_i[0]=0;
    end
  endtask
  reg [31:0] imem[0:31-1], dmem[0:47], response;
  integer i;
  initial begin
    imem[0] = 32'h00200113;
    imem[1] = 32'h00300193;
    imem[2] = 32'h00400213;
    imem[3] = 32'h0020400b;
    imem[4] = 32'h0230400b;
    imem[5] = 32'h0440400b;
    imem[6] = 32'h0031103b;
    imem[7] = 32'h0231203b;
    imem[8] = 32'h483122bb;
    imem[9] = 32'h0431003b;
    imem[10] = 32'h0a31003b;
    imem[11] = 32'h1031003b;
    imem[12] = 32'h0631203b;
    imem[13] = 32'h0c31203b;
    imem[14] = 32'h1231203b;
    imem[15] = 32'h783122bb;
    imem[16] = 32'h0e31003b;
    imem[17] = 32'h1431003b;
    imem[18] = 32'h1a31003b;
    imem[19] = 32'h1631203b;
    imem[20] = 32'h5c31233b;
    imem[21] = 32'h7e31033b;
    imem[22] = 32'h8002700b;
    imem[23] = 32'h003153ab;
    imem[24] = 32'h00500293;
    imem[25] = 32'h00600313;
    imem[26] = 32'h00700393;
    imem[27] = 32'h0650500b;
    imem[28] = 32'h0860500b;
    imem[29] = 32'h0a70500b;
    imem[30] = 32'h00000073;
    dmem[0] = 32'hdebac053;
    dmem[1] = 32'hdebac053;
    dmem[2] = 32'hdebac053;
    dmem[3] = 32'hdebac053;
    dmem[4] = 32'hdebac053;
    dmem[5] = 32'hdebac053;
    dmem[6] = 32'hdebac053;
    dmem[7] = 32'hdebac053;
    dmem[8] = 32'hbeef4162;
    dmem[9] = 32'hbeef4162;
    dmem[10] = 32'hbeef4162;
    dmem[11] = 32'hbeef4162;
    dmem[12] = 32'hbeef4162;
    dmem[13] = 32'hbeef4162;
    dmem[14] = 32'hbeef4162;
    dmem[15] = 32'hbeef4162;
    dmem[16] = 32'hffffff43;
    dmem[17] = 32'hffffffff;
    dmem[18] = 32'hffffffff;
    dmem[19] = 32'hffffffff;
    dmem[20] = 32'hffffffff;
    dmem[21] = 32'hffffffff;
    dmem[22] = 32'hffffffff;
    dmem[23] = 32'hffffffff;
    dmem[24] = 32'hd5cfb2c6;
    dmem[25] = 32'h51be2985;
    dmem[26] = 32'hcdaca046;
    dmem[27] = 32'h499b1706;
    dmem[28] = 32'hc5898dc7;
    dmem[29] = 32'h41780487;
    dmem[30] = 32'hbd667b48;
    dmem[31] = 32'h3954f208;
    dmem[32] = 32'h09a4033d;
    dmem[33] = 32'h8db58c7e;
    dmem[34] = 32'h11c715bd;
    dmem[35] = 32'h95d89efd;
    dmem[36] = 32'h19ea283c;
    dmem[37] = 32'h9dfbb17c;
    dmem[38] = 32'h220d3abb;
    dmem[39] = 32'ha61ec3fb;
    dmem[40] = 32'h9daa0272;
    dmem[41] = 32'h9daa01b6;
    dmem[42] = 32'h9daa01b6;
    dmem[43] = 32'h9daa01b6;
    dmem[44] = 32'h9daa01b6;
    dmem[45] = 32'h9daa01b6;
    dmem[46] = 32'h9daa01b6;
    dmem[47] = 32'h9daa01b6;
    repeat(12) @(negedge clk_i); rst_ni=1;
    // Wait for mandatory startup secure wipe before touching either memory window.
    repeat(12) @(negedge clk_i);
    do begin
      transaction(0,32'h18,0,response);
      if (response===32'hff) fail("OTBN locked at startup");
    end while(response !== 32'd0);
    for (i=0; i<31; i=i+1) transaction(1,32'h4000+4*i,imem[i],response);
    for (i=0; i<24; i=i+1) transaction(1,32'h8000+4*i,dmem[i],response);
    // Charge from command through checked architectural completion. Initial software loading is setup.
    started=$time;
    if (!$test$plusargs("no_vcd")) begin $dumpfile("activity.vcd"); $dumpvars(0,tb.dut); end
    transaction(1,32'h10,32'hd8,response);
    transaction(0,32'h18,0,response);
    if (response !== 32'd1) fail("execute not busy");
    do begin
      transaction(0,32'h18,0,response);
      if (response===32'hff) fail("OTBN locked on execute");
    end while(response !== 32'd0);
    transaction(0,32'h1c,0,response); if (response !== 0) fail("OTBN ERR_BITS");
    transaction(0,32'h24,0,response); if (response !== 31) fail("OTBN instruction count");
    for (i=0; i<48; i=i+1) begin
      transaction(0,32'h8000+4*i,0,response);
      if (response !== dmem[i]) fail("OTBN DMEM mismatch");
    end
    fd=$fopen("completion.json","w"); if (!fd) $fatal(1,"cannot write completion");
    $fdisplay(fd,"{\"status\":\"pass\",\"unit\":\"arithmetic_job\",\"units\":1,\"duration_ps\":%0d,\"instructions\":31,\"checked_words\":48}",$time-started);
    $fclose(fd); $finish;
  end
endmodule
