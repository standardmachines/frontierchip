// Drive the original configuration controller and peripheral bus in the public FABulous testbench.
logic [31:0] words [0:3745];
integer wr, addr, data, n;
logic observed_busy;
initial begin
    $readmemh("words.hex", words);
    clk_i=0; rst_ni=0; bitstream_data_i=0; bitstream_valid_i=0; observed_busy=0;
    fabric_io_north_in_i=0; fabric_io_west_in_i=0;
    fabric_rs1_i=0; fabric_rs2_i=0; fabric_xif_or_periph_i=1;
    fabric_req_i=0; fabric_we_i=0; fabric_be_i=0; fabric_addr_i=0; fabric_wdata_i=0;
    repeat (4) begin #10 clk_i=1; #10 clk_i=0; end
    rst_ni=1;
    for (integer i=0; i<3746; i++) begin
        bitstream_data_i=words[i]; bitstream_valid_i=1;
        #10 clk_i=1; #10 clk_i=0;
        if (busy_o===1) observed_busy=1;
    end
    bitstream_valid_i=0;
    repeat (10) begin #10 clk_i=1; #10 clk_i=0; end
    if (!(observed_busy && configured_o===1 && busy_o===0)) $fatal(1,"configuration failed");
    forever begin
        n=$fscanf(32'h80000000,"%h %h %h",wr,addr,data);
        if ($feof(32'h80000000)) $finish;
        if (n!=3) $fatal(1,"bad firmware bus request");
        fabric_req_i=1; fabric_we_i=wr; fabric_be_i=4'hf; fabric_addr_i=addr; fabric_wdata_i=data;
        #40; if (fabric_gnt_o!==1) $fatal(1,"request not granted");
        #10 clk_i=1; #40;
        if (fabric_rvalid_o!==1) $fatal(1,"response missing");
        if (wr) $display("W"); else $display("R %08h",fabric_rdata_o);
        $fflush(); #10 clk_i=0; fabric_req_i=0; #5;
    end
end
