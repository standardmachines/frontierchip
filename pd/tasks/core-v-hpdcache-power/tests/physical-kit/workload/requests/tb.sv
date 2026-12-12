// Transaction-level checking of the flattened, two-requester HPDcache package ports.
`timescale 1ps/1ps
module tb;
    reg clk_i = 0, rst_ni = 0;
    integer period_ps = 10000, max_cycles = 4000;
    time started_ps;
    initial begin
        if ($value$plusargs("period_ps=%d", period_ps) && period_ps < 2) $fatal(1,"clock");
        if ($value$plusargs("max_cycles=%d", max_cycles) && max_cycles < 1) $fatal(1,"timeout");
        forever begin #(period_ps/2) clk_i=1; #(period_ps-period_ps/2) clk_i=0; end
    end
    reg [1:0] core_req_valid_i = 0;
    wire [1:0] core_req_ready_o, core_rsp_valid_o;
    reg [303:0] core_req_i = 0;
    wire [149:0] core_rsp_o;
    wire mem_req_read_valid_o, mem_resp_read_ready_o;
    wire mem_req_write_valid_o, mem_req_write_data_valid_o, mem_resp_write_ready_o;
    wire [80:0] mem_req_read_o, mem_req_write_o;
    wire [576:0] mem_req_write_data_o;
    reg mem_resp_read_valid_i = 0, mem_resp_write_valid_i = 0;
    reg [521:0] mem_resp_read_i = 0;
    reg [9:0] mem_resp_write_i = 0;

    integer seed = 1;
    reg [511:0] backing [0:31], expected_line [0:31];
    reg [63:0] expected [0:63];
    reg [1:0] owner [0:63];
    reg [63:0] seen = 0, active = 0, check_data = 0;
    integer accepted [0:1];
    integer reads = 0, writes = 0, atomics = 0, completions = 0, cycles = 0;
    reg reversed = 0;
    reg [1:0] read_pending = 0;
    reg [521:0] read_reply [0:1];
    reg wa_full = 0, wd_full = 0;
    reg [80:0] wa;
    reg [576:0] wd;
    integer slot, row, sid, lane, tid;
    reg [74:0] reply;
    reg [55:0] addr;
    reg [511:0] old_line;

    hpdcache_wrapper dut (
        .clk_i(clk_i), .rst_ni(rst_ni), .wbuf_flush_i(1'b0), .wbuf_empty_o(),
        .core_req_valid_i(core_req_valid_i), .core_req_ready_o(core_req_ready_o),
        .core_req_i(core_req_i), .core_req_abort_i(2'b0), .core_req_tag_i(88'b0),
        .core_req_pma_i(10'b0), .core_rsp_valid_o(core_rsp_valid_o), .core_rsp_o(core_rsp_o),
        .mem_req_read_ready_i(!read_pending[0] || !read_pending[1]), .mem_req_read_valid_o(mem_req_read_valid_o),
        .mem_req_read_o(mem_req_read_o), .mem_resp_read_ready_o(mem_resp_read_ready_o),
        .mem_resp_read_valid_i(mem_resp_read_valid_i), .mem_resp_read_i(mem_resp_read_i),
        .mem_resp_read_inval_i(1'b0), .mem_resp_read_inval_nline_i(50'b0),
        .mem_req_write_ready_i(!wa_full), .mem_req_write_valid_o(mem_req_write_valid_o),
        .mem_req_write_o(mem_req_write_o), .mem_req_write_data_ready_i(!wd_full),
        .mem_req_write_data_valid_o(mem_req_write_data_valid_o), .mem_req_write_data_o(mem_req_write_data_o),
        .mem_resp_write_ready_o(mem_resp_write_ready_o), .mem_resp_write_valid_i(mem_resp_write_valid_i),
        .mem_resp_write_i(mem_resp_write_i)
    );

    task automatic fail(input string reason);
        integer output_file;
        begin
            output_file=$fopen("completion.json","w");
            if (output_file) begin
                $fdisplay(output_file,"{\"status\":\"fail\",\"reason\":\"%0s\",\"units\":0}",reason);
                $fclose(output_file);
            end
            $fatal(1,"%s",reason);
        end
    endtask

    function automatic [55:0] address(input integer index);
        // Consecutive main-region lines alias one set. Line 31 uses a different set.
        address = (index << 12) | ((index == 31 ? 7 : 5) << 6);
    endfunction

    always @(posedge clk_i) if (rst_ni) begin
        cycles = cycles + 1;
        if (cycles > max_cycles) fail($sformatf("cache timeout reads=%d writes=%d replies=%d", reads, writes, completions));
        for (sid=0; sid<2; sid=sid+1) begin
            lane = 1-sid; // The original unpacked SVerilog port arrays are ascending.
            if (core_req_ready_o[lane] && core_req_valid_i[lane]) accepted[sid] = accepted[sid]+1;
            if (core_rsp_valid_o[lane]) begin
                reply = core_rsp_o[lane*75+:75];
                tid = reply[7:2];
                if ($isunknown(reply[10:0]) || reply[10:8] !== sid[2:0] || reply[1:0] !== 0 ||
                    !active[tid] || owner[tid] !== sid[1:0] || seen[tid])
                    fail($sformatf("unexpected reply sid=%0d reply=%h", sid, reply));
                if (check_data[tid] && reply[74:11] !== expected[tid])
                    fail($sformatf("wrong response sid=%0d tid=%0d actual=%h expected=%h",sid,tid,reply[74:11],expected[tid]));
                seen[tid] = 1; completions = completions+1;
            end
        end
        if (mem_resp_read_valid_i && mem_resp_read_ready_o) mem_resp_read_valid_i <= 0;
        if (mem_resp_write_valid_i && mem_resp_write_ready_o) mem_resp_write_valid_i <= 0;

        if (mem_req_read_valid_o && read_pending != 2'b11) begin
            addr = mem_req_read_o[80:25]; row = addr[16:12];
            if (addr !== address(row) || mem_req_read_o[6:5] !== 0 || mem_req_read_o[24:17] !== 0)
                fail($sformatf("unexpected read %h", mem_req_read_o));
            slot = read_pending[0] ? 1 : 0;
            read_reply[slot] <= {2'b00, mem_req_read_o[13:7], backing[row], 1'b1};
            read_pending[slot] <= 1;
            reads = reads+1;
        end
        // Hold the first independent misses until both are pending. Return the second one first.
        if (!mem_resp_read_valid_i && read_pending != 0 && (reversed || read_pending == 2'b11)) begin
            slot = read_pending[1] ? 1 : 0;
            if (!reversed) reversed <= 1;
            mem_resp_read_valid_i <= 1; mem_resp_read_i <= read_reply[slot]; read_pending[slot] <= 0;
        end
        if (!wa_full && mem_req_write_valid_o) begin wa_full <= 1; wa <= mem_req_write_o; end
        if (!wd_full && mem_req_write_data_valid_o) begin wd_full <= 1; wd <= mem_req_write_data_o; end
        if (wa_full && wd_full && !mem_resp_write_valid_i && !mem_resp_read_valid_i && read_pending==0) begin
            addr = wa[80:25]; row = addr[16:12];
            if (addr !== address(row) || wd[0] !== 1'b1) fail($sformatf("unexpected write address or burst"));
            old_line = backing[row];
            if (wa[6:5] == 2'b10) begin
                if (wa[4:1] !== 0 || wa[16:14] !== 3 || wd[64:1] !== 64'hff)
                    fail($sformatf("expected an aligned eight-byte AMO_ADD: %h %h",wa,wd[64:1]));
                backing[row][63:0] = old_line[63:0] + wd[128:65];
                mem_resp_read_i <= {2'b00,wa[13:7],old_line,1'b1}; mem_resp_read_valid_i <= 1;
                atomics = atomics+1;
            end else begin
                if (wa[6:5] !== 2'b01 || wd[64:1] !== {64{1'b1}} || wd[576:65] !== expected_line[row])
                    fail($sformatf("dirty line %0d differed from architectural bytes",row));
                backing[row] = wd[576:65]; writes = writes+1;
            end
            mem_resp_write_valid_i <= 1; mem_resp_write_i <= {1'b0,2'b00,wa[13:7]};
            wa_full <= 0; wd_full <= 0;
        end
    end

    task automatic prepare(input integer source, id, index, input [4:0] op, input [63:0] data);
        reg [55:0] target;
        integer l;
        begin
            target = address(index); l = 1-source;
            owner[id] = source; active[id] = 1;
            check_data[id] = (op==0 || op==7);
            expected[id] = expected_line[index][63:0];
            if (op==1) expected_line[index][63:0] = data;
            if (op==7) expected_line[index][63:0] = expected[id] + data;
            core_req_i[l*152+:152] = {target[11:0],data,op,8'hff,3'd3,source[2:0],id[5:0],
                                      1'b1,1'b1,target[55:12],5'b00010};
            core_req_valid_i[l] = 1;
        end
    endtask

    task automatic single(input integer source, id, index, input [4:0] op, input [63:0] data);
        integer before_count;
        begin
            @(negedge clk_i);
            before_count = accepted[source]; prepare(source,id,index,op,data);
            while (accepted[source] == before_count) @(negedge clk_i);
            core_req_valid_i[1-source] = 0;
            while (!seen[id]) @(negedge clk_i);
        end
    endtask

    integer i, j, next_id, fd;
    initial begin
        if (!$value$plusargs("seed=%d",seed)) seed=1;
        accepted[0]=0; accepted[1]=0;
        for (i=0;i<32;i=i+1) begin
            for (j=0;j<8;j=j+1) backing[i][j*64+:64] = 64'h13f45a119aac1237 * (1+i*8+j) ^ seed;
            expected_line[i]=backing[i];
        end
        repeat (4) @(negedge clk_i); rst_ni=1;
        repeat (80) @(negedge clk_i);
        started_ps=$time;
        if (!$test$plusargs("no_vcd")) begin $dumpfile("activity.vcd"); $dumpvars(0,dut); end
        prepare(0,0,0,0,0); prepare(1,1,31,0,0);
        while (accepted[0]==0 || accepted[1]==0) begin
            @(negedge clk_i);
            if (accepted[0]) core_req_valid_i[1] = 0;
            if (accepted[1]) core_req_valid_i[0] = 0;
        end
        while (seen[1:0]!==2'b11) @(negedge clk_i);
        if (!reversed) fail($sformatf("read responses did not reorder"));
        next_id=2;
        for (i=0;i<10;i=i+1) begin
            single(i%2,next_id,i,1,64'hd73a01b0519076cb ^ (i*17+seed)); next_id=next_id+1;
            single(1-i%2,next_id,i,0,0); next_id=next_id+1;
        end
        if (writes < 6) fail($sformatf("insufficient capacity evictions: %0d",writes));
        single(1,next_id,31,7,64'h134615); next_id=next_id+1;
        single(0,next_id,31,0,0); next_id=next_id+1;
        for (i=0;i<10;i=i+1) begin
            single((i+1)%2,next_id,i,0,0); next_id=next_id+1;
        end
        single(0,next_id,0,5'h17,0); next_id=next_id+1;
        repeat (20) @(negedge clk_i);
        for (i=0;i<32;i=i+1) if (backing[i]!==expected_line[i]) fail($sformatf("final memory mismatch line %0d",i));
        if (atomics != 1 || reads<12 || completions!=next_id) fail($sformatf("missing verified operations"));
        fd=$fopen("completion.json","w");
        if (!fd) $fatal(1,"cannot publish completion");
        $fdisplay(fd,"{\"status\":\"pass\",\"units\":%0d,\"unit\":\"tagged_cache_request\",\"duration_ps\":%0d,\"reads\":%0d,\"writebacks\":%0d,\"amo_add\":1}",
                  completions,$time-started_ps,reads,writes);
        $fclose(fd); $display("passed %0d tagged transactions",completions); $finish;
    end
endmodule
