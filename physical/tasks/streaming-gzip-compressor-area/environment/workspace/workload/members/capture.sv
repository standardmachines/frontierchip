`timescale 1ps/1ps
// Source valid/last hold through backpressure; every accepted Gzip byte has an independent oracle.
module tb;
    reg clk = 0, rstn = 1, i_tvalid = 0, i_tlast = 0, o_tready = 0;
    reg [7:0] i_tdata = 0;
    wire i_tready, o_tvalid, o_tlast;
    wire [31:0] o_tdata;
    wire [3:0] o_tkeep;
    gzip_compressor_top dut (.*);
    integer period_ps = 5000, tick = 0, packet = 0, total = 0, count = 0, fd;
    integer source_stalls = 0, sink_stalls = 0;
    time start_time;
    reg active = 0, stalled = 0;
    reg [36:0] held;
    integer capture; initial begin capture=$fopen("members.hex","w"); if (!capture) $fatal(1,"cannot open capture"); end

    initial begin
        if (!$value$plusargs("period_ps=%d",period_ps)) period_ps=5000;
        if (period_ps<2) $fatal(1,"bad clock period");
        forever begin #(period_ps/2) clk=1; #(period_ps-period_ps/2) clk=0; end
    end

    task automatic finish_run(input string state, input string reason);
        begin
            fd=$fopen("completion.json","w");
            if (!fd) $fatal(1,"cannot write completion record");
            $fdisplay(fd,"{\"status\":\"%s\",\"reason\":\"%s\",\"units\":%0d,\"members\":%0d,\"encoded_bytes\":%0d,\"duration_ps\":%0d}",state,reason,total,packet,count,$time-start_time);
            $fclose(fd); $finish;
        end
    endtask

    function automatic integer packet_size(input integer p);
        case (p)
            0: packet_size=512;
            1: packet_size=257;
            2: packet_size=4608;
            default: packet_size=0;
        endcase
    endfunction

    // The seed and packet byte formulas are also implemented in the software checker.
    function automatic [31:0] advance(input [31:0] x);
        reg [31:0] y;
        begin y=x^(x<<13); y=y^(y>>17); advance=y^(y<<5); end
    endfunction

    always @(negedge clk) begin
        if (active) begin
            tick=tick+1;
            o_tready=((tick%11)!=3) && ((tick%11)!=4) && ((tick%17)!=5);
        end
    end

    // On an accepted final beat the low valid lanes finish exactly one independent member.
    always @(posedge clk) if (active) begin : receive
        integer lane, amount;
        if (tick>30000) finish_run("fail","compression timeout");
        if (stalled && (o_tvalid !== 1 || {o_tlast,o_tkeep,o_tdata} !== held))
            finish_run("fail","output changed under backpressure");
        stalled=(o_tvalid===1 && o_tready===0);
        if (stalled) begin held={o_tlast,o_tkeep,o_tdata}; sink_stalls=sink_stalls+1; end
        if (o_tvalid===1 && o_tready===1) begin
            case (o_tkeep)
                4'b0001: amount=1; 4'b0011: amount=2; 4'b0111: amount=3; 4'b1111: amount=4;
                default: begin amount=0; finish_run("fail","illegal lane mask"); end
            endcase
            if (o_tlast!==1 && (o_tlast!==0 || amount!=4)) finish_run("fail","partial nonfinal beat");
            for(lane=0;lane<amount;lane=lane+1) begin
                if ((^o_tdata[lane*8+:8]) === 1'bx) finish_run("fail","unknown encoded byte");
                $fdisplay(capture,"%02x",o_tdata[lane*8+:8]);
                count=count+1;
            end
            if (o_tlast) begin
                $fdisplay(capture,"-"); $fflush(capture);
                total=total+packet_size(packet); packet=packet+1;
                if(packet==3) begin
                    if(sink_stalls==0) finish_run("fail","missing sink backpressure");
                    finish_run("pass","");
                end
            end
        end
    end

    initial begin : send
        integer p,n;
        reg [31:0] random_state;
        repeat(2) @(negedge clk); rstn=0;
        repeat(8) @(negedge clk); rstn=1;
        repeat(2) @(negedge clk); start_time=$time; active=1;
        $dumpfile("activity.vcd"); $dumpvars(1,tb.dut);
        for(p=0;p<3;p=p+1) begin
            random_state=32'hc94d2a17;
            for(n=0;n<packet_size(p);n=n+1) begin
                if(n%37==11) begin i_tvalid=0; @(negedge clk); end
                random_state=advance(random_state);
                case(p)
                    0: i_tdata=8'h20+(n%96);
                    1: i_tdata=(n%19==0)?random_state[7:0]:8'h00;
                    2: i_tdata=random_state[7:0];
                endcase
                i_tvalid=1; i_tlast=(n==packet_size(p)-1);
                @(posedge clk);
                while(i_tready!==1) begin source_stalls=source_stalls+1; @(posedge clk); end
                @(negedge clk);
            end
        end
        i_tvalid=0; i_tlast=0;
    end
endmodule
