// SPDX-License-Identifier: Apache-2.0
// Original simulation peer for the S27KS0641-020 linear memory and configuration register zero protocols.
// The onboard host uses one DQ byte per CK edge and one RWDS pin per chip select.
`timescale 1ps/1ps
module hyperram_x8_board #(
  parameter integer OUTPUT_DELAY_PS = 1000,
  // A deterministic 85 C refresh phase: 8,192 rows in 64 ms, 36 ns row service.
  parameter time REFRESH_INTERVAL_PS = 7812500,
  parameter time REFRESH_BUSY_PS = 36000
) (
  input wire cs_n, ck, ck_n, reset_n,
  input wire [7:0] host_dq,
  input wire host_dq_oe, host_rwds, host_rwds_oe,
  output wire [7:0] memory_dq,
  output wire memory_dq_oe, memory_rwds, memory_rwds_oe
);
  // Figures 9 and 10 count the 2 x 6 clock latency from capture of CA[23:16].
  // The following rising clock launches/samples byte A, 14 full clocks after the first CA edge.
  localparam [15:0] RESET_CR0 = 16'h8f1f;
  reg [15:0] cr0 = RESET_CR0;
  integer unsigned first_data_edge = 28;
  reg reg_space = 0, two_latencies = 1;
  reg [7:0] cr_high;
  time origin = 0, selected_at = 0, deferred_until = 0;
  integer unsigned register_writes = 0, register_reads = 0;
  integer unsigned refresh_collisions = 0, single_latency_commands = 0;
  function automatic time last_deadline(input time now_at);
    return origin + ((now_at-origin)/REFRESH_INTERVAL_PS)*REFRESH_INTERVAL_PS;
  endfunction
  always @(posedge reset_n) begin
    origin = $time;
    deferred_until = 0;
  end
  always @(negedge cs_n) if (reset_n) begin : select_latency
    time due;
    reg collision;
    selected_at = $time;
    due = last_deadline($time);
    collision = ($time < deferred_until || (due > origin && $time < due + REFRESH_BUSY_PS));
    two_latencies = cr0[3] || collision;
    if (collision) refresh_collisions = refresh_collisions + 1;
    if (!two_latencies) single_latency_commands = single_latency_commands + 1;
  end
  always @(posedge cs_n) if (reset_n && selected_at > 0) begin : end_access
    if ($time-selected_at > 4000000)
      $fatal(1,"HyperRAM transaction exceeded the 85 C four-microsecond limit");
    if (last_deadline($time) > selected_at) deferred_until = $time + REFRESH_BUSY_PS;
  end
  reg [15:0] words [0:(1<<22)-1];
  reg [47:0] ca = 0;
  integer unsigned edges = 0;
  integer unsigned byte_index = 0;
  integer unsigned address = 0;
  reg reading = 0;
  reg [7:0] out_data = 0;
  reg out_strobe = 0, data_active = 0;
  wire selected = !cs_n && reset_n;
  assign memory_dq_oe = selected && data_active && reading;
  assign memory_dq = out_data;
  assign memory_rwds_oe = selected && (edges < 6 || reading);
  assign memory_rwds = edges < 6 ? two_latencies : out_strobe;

  integer unsigned command_count = 0, read_bursts = 0, write_bursts = 0;
  integer unsigned read_words = 0, written_bytes = 0, masked_bytes = 0;
  reg [21:0] last_read_base, last_write_base;
  initial begin
    if (OUTPUT_DELAY_PS < 1000 || OUTPUT_DELAY_PS > 5500)
      $fatal(1, "HyperRAM output delay outside published 1.8V -020 read range");
    if (REFRESH_INTERVAL_PS == 0 || REFRESH_BUSY_PS == 0 || REFRESH_BUSY_PS >= REFRESH_INTERVAL_PS)
      $fatal(1,"Bad distributed-refresh schedule");
  end

  always @(posedge ck or negedge ck or posedge cs_n or negedge reset_n) begin
    if (!selected) begin
      edges = 0;
      if (!reset_n) cr0 = RESET_CR0;
      reading = 0;
      data_active <= 0;
      out_strobe <= 0;
    end else begin
      // The differential clock is sampled in the monitor at stable phases. All
      // command bytes must be host driven, including on the final falling edge.
      if (edges < 6) begin
        if (host_dq_oe !== 1'b1 || $isunknown(host_dq))
          $fatal(1, "HyperRAM command byte missing at edge %0d", edges);
        ca = {ca[39:0],host_dq};
        if (edges == 5) begin
          reading = ca[47];
          reg_space = ca[46];
          if (reg_space) begin
            if (ca[44:0] != 45'h1000000 || (!reading && !ca[45]))
              $fatal(1, "Unsupported HyperRAM register command %h",ca);
          end else if (!ca[45] || ca[15:3] != 0 || ca[44:35] != 0)
            $fatal(1, "Unsupported HyperRAM command %h (linear in-range RAM accesses only)", ca);
          first_data_edge = reg_space && !reading ? 6 : 4 + 12*(two_latencies ? 2 : 1);
          address = {ca[34:16],ca[2:0]};
          byte_index = 0;
          command_count = command_count + 1;
        end
      end else if (reg_space && !reading && edges >= 6) begin
        if (host_dq_oe !== 1'b1 || host_rwds_oe !== 1'b0 || $isunknown(host_dq))
          $fatal(1, "CR0 requires unmasked immediate write bytes");
        if (edges == 6) cr_high = host_dq;
        else if (edges == 7) begin
          if (({cr_high,host_dq} & 16'hfff7) != 16'h8f17)
            $fatal(1, "Peer supports the standard six-clock fixed or variable CR0 configuration");
          cr0 = {cr_high,host_dq};
          register_writes = register_writes + 1;
        end else $fatal(1,"CR0 write must contain exactly one word");
      end else if (edges >= first_data_edge) begin
        if (address >= (1<<22)) $fatal(1, "HyperRAM burst crossed 8 MiB device end");
        if (reading) begin
          if (host_dq_oe !== 1'b0 || host_rwds_oe !== 1'b0)
            $fatal(1, "Host drives HyperRAM during read");
          if (!byte_index[0]) begin
            out_data <= #(OUTPUT_DELAY_PS) (reg_space ? cr0[15:8] : words[address][15:8]);
            if (byte_index == 0) begin
              if (reg_space) register_reads = register_reads + 1;
              else begin
                last_read_base = address[21:0];
                read_bursts = read_bursts + 1;
              end
            end
          end else begin
            out_data <= #(OUTPUT_DELAY_PS) (reg_space ? cr0[7:0] : words[address][7:0]);
            if (!reg_space) read_words = read_words + 1;
          end
          out_strobe <= #(OUTPUT_DELAY_PS) !byte_index[0];
          data_active <= #(OUTPUT_DELAY_PS) 1;
        end else begin
          if (host_dq_oe !== 1'b1 || host_rwds_oe !== 1'b1 || $isunknown(host_rwds))
            $fatal(1, "Host write data or mask driver missing");
          if (byte_index == 0) begin
            last_write_base = address[21:0];
            write_bursts = write_bursts + 1;
          end
          if (host_rwds) masked_bytes = masked_bytes + 1;
          else begin
            if ($isunknown(host_dq)) $fatal(1, "Active write byte unknown");
            if (byte_index[0]) words[address][7:0] = host_dq;
            else words[address][15:8] = host_dq;
            written_bytes = written_bytes + 1;
          end
        end
        if (byte_index[0] && !reg_space) address = address + 1;
        byte_index = byte_index + 1;
      end
      edges = edges + 1;
    end
  end

  // Allow differential-pad and continuous-assignment deltas to settle.
  always @(ck or ck_n) begin
    #1;
    if (selected && (ck_n !== !ck)) $fatal(1, "HyperRAM CK/CK# disagree");
  end
endmodule
