// Wire-format scoreboard for the 64-bit Ethernet, IPv4 and UDP endpoints.
`timescale 1ps/1ps

module tb;
    localparam [47:0] LOCAL_MAC = 48'h0210_aabb_2233, PEER_MAC = 48'h0251_7698_badc;
    localparam [31:0] LOCAL_IP = 32'hc000_0264, PEER_IP = 32'hc000_022a;
    localparam integer CASES = 12, CAPACITY = 512;
    integer period_ps, seed, max_cycles;
    reg clk = 0, rst = 0;
    initial begin
        if (!$value$plusargs("period_ps=%d", period_ps)) period_ps = 10000;
        if (!$value$plusargs("seed=%d", seed)) seed = 1;
        if (!$value$plusargs("max_cycles=%d", max_cycles)) max_cycles = 10000;
        if (period_ps < 2 || max_cycles < 1) $fatal(1, "invalid simulation limits");
        forever begin
            #(period_ps / 2) clk = 1;
            #(period_ps - period_ps / 2) clk = 0;
        end
    end

    reg eth_in_valid = 0, eth_in_last = 0, eth_in_data_valid = 0;
    reg [15:0] eth_in_type = 0;
    reg [63:0] eth_in_data = 0;
    reg [7:0] eth_in_keep = 0;
    wire eth_in_ready, eth_in_data_ready;
    reg udp_in_valid = 0, udp_in_data_valid = 0, udp_in_last = 0;
    reg [5:0] tx_dscp = 0;
    reg [1:0] tx_ecn = 0;
    reg [7:0] tx_ttl = 0;
    reg [15:0] tx_src_port = 0, tx_dst_port = 0, tx_length = 0;
    reg [63:0] udp_in_data = 0;
    reg [7:0] udp_in_keep = 0;
    wire udp_in_ready, udp_in_data_ready;

    reg eth_ready = 0, eth_data_ready = 0, udp_ready = 0, udp_data_ready = 0;
    wire eth_valid, eth_data_valid, eth_last, eth_user;
    wire [47:0] eth_dst, eth_src;
    wire [15:0] eth_type;
    wire [63:0] eth_data;
    wire [7:0] eth_keep;
    wire udp_valid, udp_data_valid, udp_last, udp_user;
    wire [47:0] rx_eth_dst, rx_eth_src;
    wire [15:0] rx_eth_type;
    wire [3:0] rx_version, rx_ihl;
    wire [5:0] rx_dscp;
    wire [1:0] rx_ecn;
    wire [15:0] rx_ip_length, rx_id, rx_ip_checksum;
    wire [2:0] rx_flags;
    wire [12:0] rx_fragment;
    wire [7:0] rx_ttl, rx_protocol;
    wire [31:0] rx_ip_src, rx_ip_dst;
    wire [15:0] rx_src_port, rx_dst_port, rx_length, rx_checksum;
    wire [63:0] udp_data;
    wire [7:0] udp_keep;
    wire bypass_hdr, bypass_data;
    wire [8:0] errors;

    udp_complete_64 dut (
        .clk(clk), .rst(rst), .local_mac(LOCAL_MAC), .local_ip(LOCAL_IP),
        .subnet_mask(32'hffff_ff00), .gateway_ip(32'hc000_0201), .clear_arp_cache(1'b0),
        .s_eth_hdr_valid(eth_in_valid), .s_eth_hdr_ready(eth_in_ready),
        .s_eth_dest_mac(LOCAL_MAC), .s_eth_src_mac(PEER_MAC), .s_eth_type(eth_in_type),
        .s_eth_payload_axis_tdata(eth_in_data), .s_eth_payload_axis_tkeep(eth_in_keep),
        .s_eth_payload_axis_tvalid(eth_in_data_valid), .s_eth_payload_axis_tready(eth_in_data_ready),
        .s_eth_payload_axis_tlast(eth_in_last), .s_eth_payload_axis_tuser(1'b0),
        .m_eth_hdr_valid(eth_valid), .m_eth_hdr_ready(eth_ready),
        .m_eth_dest_mac(eth_dst), .m_eth_src_mac(eth_src), .m_eth_type(eth_type),
        .m_eth_payload_axis_tdata(eth_data), .m_eth_payload_axis_tkeep(eth_keep),
        .m_eth_payload_axis_tvalid(eth_data_valid), .m_eth_payload_axis_tready(eth_data_ready),
        .m_eth_payload_axis_tlast(eth_last), .m_eth_payload_axis_tuser(eth_user),
        .s_ip_hdr_valid(1'b0), .s_ip_dscp(6'd0), .s_ip_ecn(2'd0), .s_ip_length(16'd0),
        .s_ip_ttl(8'd0), .s_ip_protocol(8'd0), .s_ip_source_ip(32'd0), .s_ip_dest_ip(32'd0),
        .s_ip_payload_axis_tdata(64'd0), .s_ip_payload_axis_tkeep(8'd0),
        .s_ip_payload_axis_tvalid(1'b0), .s_ip_payload_axis_tlast(1'b0), .s_ip_payload_axis_tuser(1'b0),
        .m_ip_hdr_valid(bypass_hdr), .m_ip_hdr_ready(1'b1),
        .m_ip_payload_axis_tvalid(bypass_data), .m_ip_payload_axis_tready(1'b1),
        .s_udp_hdr_valid(udp_in_valid), .s_udp_hdr_ready(udp_in_ready),
        .s_udp_ip_dscp(tx_dscp), .s_udp_ip_ecn(tx_ecn), .s_udp_ip_ttl(tx_ttl),
        .s_udp_ip_source_ip(LOCAL_IP), .s_udp_ip_dest_ip(PEER_IP),
        .s_udp_source_port(tx_src_port), .s_udp_dest_port(tx_dst_port),
        .s_udp_length(tx_length), .s_udp_checksum(16'd0),
        .s_udp_payload_axis_tdata(udp_in_data), .s_udp_payload_axis_tkeep(udp_in_keep),
        .s_udp_payload_axis_tvalid(udp_in_data_valid), .s_udp_payload_axis_tready(udp_in_data_ready),
        .s_udp_payload_axis_tlast(udp_in_last), .s_udp_payload_axis_tuser(1'b0),
        .m_udp_hdr_valid(udp_valid), .m_udp_hdr_ready(udp_ready),
        .m_udp_eth_dest_mac(rx_eth_dst), .m_udp_eth_src_mac(rx_eth_src), .m_udp_eth_type(rx_eth_type),
        .m_udp_ip_version(rx_version), .m_udp_ip_ihl(rx_ihl),
        .m_udp_ip_dscp(rx_dscp), .m_udp_ip_ecn(rx_ecn), .m_udp_ip_length(rx_ip_length),
        .m_udp_ip_identification(rx_id), .m_udp_ip_flags(rx_flags), .m_udp_ip_fragment_offset(rx_fragment),
        .m_udp_ip_ttl(rx_ttl), .m_udp_ip_protocol(rx_protocol), .m_udp_ip_header_checksum(rx_ip_checksum),
        .m_udp_ip_source_ip(rx_ip_src), .m_udp_ip_dest_ip(rx_ip_dst),
        .m_udp_source_port(rx_src_port), .m_udp_dest_port(rx_dst_port),
        .m_udp_length(rx_length), .m_udp_checksum(rx_checksum),
        .m_udp_payload_axis_tdata(udp_data), .m_udp_payload_axis_tkeep(udp_keep),
        .m_udp_payload_axis_tvalid(udp_data_valid), .m_udp_payload_axis_tready(udp_data_ready),
        .m_udp_payload_axis_tlast(udp_last), .m_udp_payload_axis_tuser(udp_user),
        .ip_rx_error_header_early_termination(errors[0]), .ip_rx_error_payload_early_termination(errors[1]),
        .ip_rx_error_invalid_header(errors[2]), .ip_rx_error_invalid_checksum(errors[3]),
        .ip_tx_error_payload_early_termination(errors[4]), .ip_tx_error_arp_failed(errors[5]),
        .udp_rx_error_header_early_termination(errors[6]), .udp_rx_error_payload_early_termination(errors[7]),
        .udp_tx_error_payload_early_termination(errors[8])
    );

    reg [7:0] packet [0:CAPACITY-1];
    reg [223:0] arp_request, arp_reply;
    integer cycle = 0, units = 0, tx_count = 0, rx_count = 0, arp_count = 0;
    integer eth_stalls = 0, udp_stalls = 0, fd;
    time started_ps = 0;
    reg active = 0;

    task automatic fail(input string why);
        begin
            fd = $fopen("completion.json", "w");
            if (!fd) $fatal(1, "cannot write completion.json");
            $fdisplay(fd, "{\"status\":\"fail\",\"units\":%0d,\"duration_ps\":%0d,\"reason\":\"%s\"}",
                      units, $time - started_ps, why);
            $fclose(fd);
            $fatal(1, "BC17 cycle %0d: %s", cycle, why);
        end
    endtask

    // AXI lane zero carries the first octet. The IP/UDP reference uses network byte order.
    function automatic [7:0] payload_byte(input integer tag, input integer index);
        reg [31:0] x;
        begin
            x = seed ^ ((tag + 11) * 32'h9e3779b9) ^ ((index + 1) * 32'h85ebca6b);
            x = x ^ (x >> 16);
            x = x * 32'h7feb352d;
            payload_byte = x ^ (x >> 15);
        end
    endfunction

    function automatic [15:0] word_at(input integer at);
        word_at = {packet[at], packet[at+1]};
    endfunction

    task automatic put_word(input integer at, input reg [15:0] val);
        {packet[at], packet[at+1]} = val;
    endtask

    function automatic [15:0] checksum(input integer first, input integer count, input integer pseudo);
        integer k, total;
        begin
            total = pseudo;
            for (k = 0; k < count; k = k + 2) begin
                total = total + (packet[first+k] * 256);
                if (k + 1 < count) total = total + packet[first+k+1];
            end
            while (total > 65535) total = (total & 65535) + (total >> 16);
            checksum = ~total;
        end
    endfunction

    task automatic make_packet(input integer tag, input integer n, input bit inbound);
        reg [31:0] src, dst;
        reg [15:0] udp_sum;
        integer k, pseudo;
        begin
            src = inbound ? PEER_IP : LOCAL_IP;
            dst = inbound ? LOCAL_IP : PEER_IP;
            packet[0] = 8'h45;
            packet[1] = tag * 13;
            put_word(2, 28+n);
            put_word(4, inbound ? (16'h7200 + tag) : 0);
            put_word(6, 16'h4000);
            packet[8] = 41 + tag;
            packet[9] = 17;
            put_word(10, 0);
            {packet[12], packet[13], packet[14], packet[15]} = src;
            {packet[16], packet[17], packet[18], packet[19]} = dst;
            put_word(10, checksum(0, 20, 0));
            put_word(20, 1200 + tag * 7);
            put_word(22, 9900 - tag * 11);
            put_word(24, 8+n);
            put_word(26, 0);
            for (k = 0; k < n; k = k + 1) packet[28+k] = payload_byte(tag, k);
            pseudo = word_at(12) + word_at(14) + word_at(16) + word_at(18) + 17 + 8 + n;
            udp_sum = checksum(20, 8+n, pseudo);
            put_word(26, udp_sum ? udp_sum : 16'hffff);
        end
    endtask

    localparam IDLE = 0, ARP = 1, TX = 2, RX = 3;
    integer expected = IDLE, expected_size = 0, offset = 0;
    reg header_done = 0, frame_done = 0;

    task automatic expect_frame(input integer kind, input integer size);
        begin
            expected = kind;
            expected_size = size;
            offset = 0;
            header_done = 0;
            frame_done = 0;
        end
    endtask

    task automatic check_beat(input [63:0] data, input [7:0] keep, input last, input user_flag);
        reg [7:0] wanted, mask;
        integer lane, n;
        begin
            n = expected_size - offset;
            if (n > 8) n = 8;
            mask = (1 << n) - 1;
            if (frame_done || keep !== mask || last !== (offset+n == expected_size) || user_flag !== 0)
                fail("unexpected AXI byte mask, last or user");
            for (lane = 0; lane < n; lane = lane+1) begin
                case (expected)
                    ARP: wanted = arp_request[223-(offset+lane)*8 -: 8];
                    TX: wanted = packet[offset+lane];
                    RX: wanted = packet[28+offset+lane];
                    default: wanted = 8'bx;
                endcase
                if (data[lane*8 +: 8] !== wanted) begin
                    $display("kind %0d offset %0d expected %h got %h", expected, offset+lane, wanted, data[lane*8 +: 8]);
                    fail("wire byte mismatch");
                end
            end
            offset = offset+n;
            frame_done = last;
        end
    endtask

    always @(posedge clk) begin
        cycle = cycle + 1;
        if (cycle >= max_cycles) fail("cycle limit");
        if (active) begin
            if (errors !== 0 || bypass_hdr !== 0 || bypass_data !== 0) fail("unexpected error or IP bypass traffic");
            if (eth_valid && eth_ready) begin
                if (header_done || (expected != ARP && expected != TX) || eth_src !== LOCAL_MAC ||
                    eth_dst !== (expected == ARP ? 48'hffff_ffff_ffff : PEER_MAC) ||
                    eth_type !== (expected == ARP ? 16'h0806 : 16'h0800))
                    fail("Ethernet header");
                header_done = 1;
            end
            if (udp_valid && udp_ready) begin
                if (expected != RX || header_done || {rx_eth_dst, rx_eth_src, rx_eth_type} !== {LOCAL_MAC, PEER_MAC, 16'h0800} ||
                    {rx_version, rx_ihl, rx_dscp, rx_ecn} !== word_at(0) ||
                    {rx_ip_length, rx_id, rx_flags, rx_fragment} !== {word_at(2), word_at(4), word_at(6)} ||
                    {rx_ttl, rx_protocol, rx_ip_checksum} !== {word_at(8), word_at(10)} ||
                    {rx_ip_src, rx_ip_dst} !== {PEER_IP, LOCAL_IP} ||
                    {rx_src_port, rx_dst_port, rx_length, rx_checksum} !== {word_at(20), word_at(22), word_at(24), word_at(26)})
                    fail("decoded UDP header");
                header_done = 1;
            end
            if (eth_data_valid && eth_data_ready) begin
                if (expected != ARP && expected != TX) fail("unexpected Ethernet payload");
                check_beat(eth_data, eth_keep, eth_last, eth_user);
            end
            if (udp_data_valid && udp_data_ready) begin
                if (expected != RX) fail("unexpected UDP payload");
                check_beat(udp_data, udp_keep, udp_last, udp_user);
            end
            if (eth_data_valid && !eth_data_ready) eth_stalls = eth_stalls + 1;
            if (udp_data_valid && !udp_data_ready) udp_stalls = udp_stalls + 1;
        end
    end

    always @(negedge clk) begin
        eth_ready = cycle % 5 != 2;
        udp_ready = cycle % 7 != 1;
        eth_data_ready = cycle % 7 < 4;
        udp_data_ready = cycle % 9 < 5;
    end

    // Call at a falling edge; sources hold each beat until a rising-edge handshake.
    task automatic send_frame(input bit ethernet, input bit reply, input integer n);
        integer k, lane;
        reg [63:0] data;
        reg [7:0] keep;
        begin
            if (ethernet) begin
                eth_in_type = reply ? 16'h0806 : 16'h0800;
                eth_in_valid = 1;
                do @(posedge clk); while (eth_in_ready !== 1'b1);
            end else begin
                {tx_dscp, tx_ecn} = packet[1];
                tx_ttl = packet[8];
                tx_src_port = word_at(20);
                tx_dst_port = word_at(22);
                tx_length = word_at(24);
                udp_in_valid = 1;
                do @(posedge clk); while (udp_in_ready !== 1'b1);
            end
            @(negedge clk);
            eth_in_valid = 0;
            udp_in_valid = 0;
            for (k = 0; k < n; k = k+8) begin
                if ((k/8 + seed[3:0]) % 5 == 1) @(negedge clk);
                data = 0;
                keep = 0;
                for (lane = 0; lane < 8 && k+lane < n; lane = lane+1) begin
                    keep[lane] = 1;
                    if (reply) data[8*lane +: 8] = arp_reply[223-(k+lane)*8 -: 8];
                    else data[8*lane +: 8] = packet[(ethernet ? 0 : 28)+k+lane];
                end
                if (ethernet) begin
                    eth_in_data = data;
                    eth_in_keep = keep;
                    eth_in_last = k+8 >= n;
                    eth_in_data_valid = 1;
                    do @(posedge clk); while (eth_in_data_ready !== 1'b1);
                end else begin
                    udp_in_data = data;
                    udp_in_keep = keep;
                    udp_in_last = k+8 >= n;
                    udp_in_data_valid = 1;
                    do @(posedge clk); while (udp_in_data_ready !== 1'b1);
                end
                @(negedge clk);
                eth_in_data_valid = 0;
                udp_in_data_valid = 0;
            end
        end
    endtask

    function automatic integer length_for(input integer index);
        case (index)
            8: length_for = 31;
            9: length_for = 64;
            10: length_for = 127;
            11: length_for = 257;
            default: length_for = index+1;
        endcase
    endfunction

    integer i, n;
    initial begin
        arp_request = {16'h0001, 16'h0800, 8'd6, 8'd4, 16'd1, LOCAL_MAC, LOCAL_IP, 48'd0, PEER_IP};
        arp_reply = {16'h0001, 16'h0800, 8'd6, 8'd4, 16'd2, PEER_MAC, PEER_IP, LOCAL_MAC, LOCAL_IP};
        repeat (3) @(negedge clk);
        rst = 1;
        repeat (6) @(negedge clk);
        rst = 0;
        repeat (514) @(negedge clk); // Default ARP cache clears one of 512 entries per cycle.
        active = 1;
        started_ps = $time;
        $dumpfile("activity.vcd");
        $dumpvars(0, tb.dut);
        for (i = 0; i < CASES; i = i+1) begin
            n = length_for(i);
            make_packet(2*i+1, n, 0);
            if (i == 0) expect_frame(ARP, 28);
            else expect_frame(TX, n+28);
            send_frame(0, 0, n);
            if (i == 0) begin
                while (!header_done || !frame_done) @(negedge clk);
                arp_count = arp_count + 1;
                expect_frame(TX, n+28);
                send_frame(1, 1, 28);
            end
            while (!header_done || !frame_done) @(negedge clk);
            units = units + n;
            tx_count = tx_count+1;

            n = length_for(CASES-1-i);
            make_packet(2*i+2, n, 1);
            expect_frame(RX, n);
            send_frame(1, 0, n+28);
            while (!header_done || !frame_done) @(negedge clk);
            units = units + n;
            rx_count = rx_count+1;
            expect_frame(IDLE, 0);
        end
        repeat (16) @(negedge clk); // Catch additional packets after the last expected transfer.
        if (eth_stalls == 0 || udp_stalls == 0 || arp_count != 1 || tx_count != CASES || rx_count != CASES)
            fail("incomplete workload");
        fd = $fopen("completion.json", "w");
        if (!fd) $fatal(1, "cannot write completion.json");
        $fdisplay(fd, "{\"status\":\"pass\",\"unit\":\"udp_payload_byte\",\"units\":%0d,\"duration_ps\":%0d,\"tx_datagrams\":%0d,\"rx_datagrams\":%0d,\"arp_requests\":%0d,\"eth_stall_cycles\":%0d,\"udp_stall_cycles\":%0d}", units, $time-started_ps, tx_count, rx_count, arp_count, eth_stalls, udp_stalls);
        $fclose(fd);
        $finish;
    end
endmodule
