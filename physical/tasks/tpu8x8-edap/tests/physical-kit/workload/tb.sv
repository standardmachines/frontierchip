// Verify three tiled matrix products at the eight physical IHP SRAMs.
`timescale 1ps/1ps
module tb;
    reg clk = 0, srstn = 0, tpu_start = 0;
    wire tpu_done;
    tpu_top dut (.clk(clk), .srstn(srstn), .tpu_start(tpu_start), .tpu_done(tpu_done));

    integer period_ps, seed, max_cycles, cycle = 0;
    initial begin
        if (!$value$plusargs("period_ps=%d", period_ps)) period_ps = 40000;
        if (!$value$plusargs("seed=%d", seed)) seed = 1;
        if (!$value$plusargs("max_cycles=%d", max_cycles)) max_cycles = 1000;
        if (period_ps < 2 || max_cycles < 1) $fatal(1, "invalid simulation limits");
        forever begin
            #(period_ps/2) clk = 1;
            #(period_ps-period_ps/2) clk = 0;
        end
    end

    // Yosys flattens generate blocks into escaped instance names. These select
    // the same eight characterized SRAM instances in both simulation forms.
`ifdef MF11_RTL
    `define A0 dut.output_a_srams[0].u_sram_out_a
    `define A1 dut.output_a_srams[1].u_sram_out_a
    `define B0 dut.output_b_srams[0].u_sram_out_b
    `define B1 dut.output_b_srams[1].u_sram_out_b
    `define C0 dut.output_c_srams[0].u_sram_out_c
    `define C1 dut.output_c_srams[1].u_sram_out_c
`else
    `define A0 dut.\output_a_srams[0].u_sram_out_a
    `define A1 dut.\output_a_srams[1].u_sram_out_a
    `define B0 dut.\output_b_srams[0].u_sram_out_b
    `define B1 dut.\output_b_srams[1].u_sram_out_b
    `define C0 dut.\output_c_srams[0].u_sram_out_c
    `define C1 dut.\output_c_srams[1].u_sram_out_c
`endif
    `define MEM i_SRAM_1P_behavioral_bm_bist.memory

    integer completed = 0, tx, b, r, c, k, addr, lane, total, fd;
    reg [15:0] q;
    reg [127:0] expected [0:2][0:63];
    reg [15:0] writes [0:5];
    reg [63:0] weights, activations;
    reg measuring = 0, checking = 0;
    time started = 0;

    function automatic signed [7:0] operand(input bit weight, input integer batch, index, depth, pass);
        reg [31:0] x;
        begin
            x = seed ^ (pass*1664525) ^ ((1+batch)*32'h9e3779b9) ^ (weight*32'h85ebca6b);
            x = (x ^ (index*2654435761) ^ (depth*1597334677)) * 32'h7feb352d;
            if (index == 0) operand = weight ? 127 : (batch == 1 ? -128 : 127);
            else operand = (x ^ (x >> 13) ^ (x >> 21));
        end
    endfunction

    task automatic fail(input string why);
        begin
            fd = $fopen("completion.json","w");
            if (!fd) $fatal(1, "cannot write completion.json");
            $fdisplay(fd,"{\"status\":\"fail\",\"reason\":\"%s\",\"units\":%0d,\"duration_ps\":%0d}", why, completed, $time-started);
            $fclose(fd);
            $fatal(1, "MF11 cycle %0d: %s",cycle,why);
        end
    endtask

    task automatic check_write(input integer instance_index, input reg enable,
                               input reg [5:0] address, input reg [63:0] data);
        integer bank;
        begin
            bank = instance_index/2;
            if (enable !== 0 && enable !== 1) fail("unknown SRAM write enable");
            if (enable) begin
                if (^address === 1'bx || address > 15 || writes[instance_index][address] !== 0)
                    fail("unexpected or repeated SRAM write address");
                if (data !== expected[bank][address][(instance_index%2)*64 +: 64]) begin
                    $display("bank %0d half %0d address %0d expected %h got %h",bank,instance_index%2,address,
                             expected[bank][address][(instance_index%2)*64 +: 64],data);
                    fail("matrix result at SRAM write port");
                end
                writes[instance_index][address] = 1;
            end
        end
    endtask

    always @(posedge clk) begin
        cycle = cycle + 1;
        if (cycle >= max_cycles) fail("cycle limit");
        if (checking) begin
            check_write(0, `A0 .A_WEN, `A0 .A_ADDR, `A0 .A_DIN);
            check_write(1, `A1 .A_WEN, `A1 .A_ADDR, `A1 .A_DIN);
            check_write(2, `B0 .A_WEN, `B0 .A_ADDR, `B0 .A_DIN);
            check_write(3, `B1 .A_WEN, `B1 .A_ADDR, `B1 .A_DIN);
            check_write(4, `C0 .A_WEN, `C0 .A_ADDR, `C0 .A_DIN);
            check_write(5, `C1 .A_WEN, `C1 .A_ADDR, `C1 .A_DIN);
        end
    end

    initial begin
        repeat (4) @(negedge clk);
        for (tx=0; tx<2; tx=tx+1) begin
            srstn = 0;
            repeat (4) @(negedge clk);
            // Each lane carries one row of D or W, skewed by its row index.
            for (addr=0; addr<256; addr=addr+1) begin
                weights = 0;
                activations = 0;
                for (r=0; r<8; r=r+1) begin
                    k = addr-r;
                    if (k >= 0 && k < 24) begin
                        lane = (r/4)*4+3-(r%4);
                        weights[8*lane +: 8] = operand(1,k/8,r,k%8,tx);
                        activations[8*lane +: 8] = operand(0,k/8,r,k%8,tx);
                    end
                end
                dut.u_sram_weight.`MEM[addr] = weights;
                dut.u_sram_data.`MEM[addr] = activations;
            end
            for (addr=0; addr<64; addr=addr+1) begin
                for (b=0; b<3; b=b+1) expected[b][addr] = addr < 16 ? 0 : {4{32'h5ac31f80+addr+b}};
                {`A1 .`MEM[addr], `A0 .`MEM[addr]} = {4{32'h5ac31f80+addr}};
                {`B1 .`MEM[addr], `B0 .`MEM[addr]} = {4{32'h5ac31f81+addr}};
                {`C1 .`MEM[addr], `C0 .`MEM[addr]} = {4{32'h5ac31f82+addr}};
            end
            // Each bank stores one 8x8 D * transpose(W) product as 15
            // anti-diagonals, with ascending row indices packed from the MSB.
            for (b=0; b<3; b=b+1)
                for (r=0; r<8; r=r+1)
                    for (c=0; c<8; c=c+1) begin
                        total = 0;
                        for (k=0; k<8; k=k+1)
                            total = total + ($signed(operand(0,b,r,k,tx)) * $signed(operand(1,b,c,k,tx)));
                        if (total < -32768) q = 16'h8000;
                        else if (total > 32767) q = 16'h7fff;
                        else q = total[15:0];
                        addr = r+c;
                        lane = 7-r+(addr > 7 ? addr-7 : 0);
                        expected[b][addr][16*lane +: 16] = q;
                    end
            for (b=0; b<6; b=b+1) writes[b] = 0;
            if (!measuring) begin
                started = $time;
                $dumpfile("activity.vcd");
                $dumpvars(0,tb.dut);
                measuring = 1;
            end
            checking = 1;
            srstn = 1;
            tpu_start = 1;
            @(negedge clk);
            tpu_start = 0;
            while (tpu_done !== 1) @(negedge clk);
            repeat (3) @(negedge clk);
            for (b=0; b<6; b=b+1) if (writes[b] !== 16'hffff) fail("missing SRAM write");
            for (addr=0; addr<64; addr=addr+1) begin
                if ({`A1 .`MEM[addr], `A0 .`MEM[addr]} !== expected[0][addr] ||
                    {`B1 .`MEM[addr], `B0 .`MEM[addr]} !== expected[1][addr] ||
                    {`C1 .`MEM[addr], `C0 .`MEM[addr]} !== expected[2][addr])
                    fail("stored result or untouched SRAM guard");
            end
            completed = completed+192;
            checking = 0;
        end
        fd = $fopen("completion.json","w");
        if (!fd) $fatal(1,"cannot write completion.json");
        $fdisplay(fd,"{\"status\":\"pass\",\"unit\":\"matrix_element\",\"units\":%0d,\"duration_ps\":%0d,\"result_banks\":3}", completed, $time-started);
        $fclose(fd);
        $finish;
    end
endmodule
