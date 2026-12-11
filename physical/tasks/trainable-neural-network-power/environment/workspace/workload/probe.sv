// Run from the kit root. Every write and read uses only the block's Wishbone pins.
`timescale 1ns/1ps
module probe;
    reg clk = 0, rst = 1, req = 0, we = 0;
    reg [31:0] addr = 32'h800000, din = 0;
    wire ack;
    wire [31:0] dout;
    trainable_nn dut (
        .wb_clk_i(clk), .wb_rst_i(rst), .wbs_cyc_i(req), .wbs_stb_i(req),
        .wbs_we_i(we), .wbs_sel_i(4'hf), .wbs_adr_i(addr), .wbs_dat_i(din),
        .wbs_dat_o(dout), .wbs_ack_o(ack), .la_data_in(128'b0),
        .la_oenb({128{1'b1}}), .io_in(38'b0)
    );
    always #100 clk = ~clk;

    integer fd, count = 0, checks = 0, status;
    reg [7:0] op;
    reg [23:0] a;
    reg [31:0] value;
    task tick;
        begin @(posedge clk); #1; end
    endtask
    initial begin
        repeat (12) tick();
        if (ack !== 1'b0) $fatal(1, "reset acknowledgement");
        rst = 0;
        fd = $fopen("workload/wishbone.txt", "r");
        if (!fd) $fatal(1, "missing Wishbone vectors");
        while (!$feof(fd)) begin
            status = $fscanf(fd, "%c %h %h\n", op, a, value);
            if (status == 3) begin
                count = count + 1;
                if (op == "C") begin
                    repeat (value) tick();
                end else begin
                    // Weight reads are registered twice: prime the address on an idle
                    // cycle, then sample the response on the acknowledged bus cycle.
                    addr = {8'b0, a};
                    tick();
                    req = 1; we = (op == "W"); din = value;
                    tick();
                    if (ack !== 1'b1) $fatal(1, "missing ack at %h", a);
                    if (op == "R") begin
                        checks = checks + 1;
                        if (dout !== value) $fatal(1, "address %h: expected %h, got %h", a, value, dout);
                    end else if (op != "W") $fatal(1, "unknown operation");
                    req = 0; we = 0; addr = 32'h800000;
                    tick();
                    if (ack !== 1'b0) $fatal(1, "ack held after cycle at %h", a);
                end
            end else if (!$feof(fd) || status != -1) $fatal(1, "malformed transaction");
        end
        if (count == 74 && checks == 44) $display("PASS trainable_nn %0d checks", checks);
        else $fatal(1, "wrong check count: %0d", checks);
        $finish;
    end
endmodule
