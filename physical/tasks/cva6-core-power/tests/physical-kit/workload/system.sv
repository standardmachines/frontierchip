// The CV32A65X boot environment accepts one read burst and one write burst at a time.
module bc05_system;
  timeunit 1ps; timeprecision 1ps;
  logic clk = 0, rst_n = 0;
  always #462 clk = ~clk;

  typedef struct packed {
    logic [3:0] id; logic [63:0] addr; logic [7:0] len; logic [2:0] size;
    logic [1:0] burst; logic [47:0] attributes;
  } ar_t;
  typedef struct packed {
    logic [3:0] id; logic [63:0] addr; logic [7:0] len; logic [2:0] size;
    logic [1:0] burst; logic [53:0] attributes;
  } aw_t;
  typedef struct packed { logic [63:0] data; logic [7:0] strb; logic last; logic [31:0] user_bits; } w_t;
  typedef struct packed {
    aw_t aw; logic aw_valid; w_t w; logic w_valid, b_ready; ar_t ar; logic ar_valid, r_ready;
  } req_t;
  typedef struct packed {
    logic aw_ready, ar_ready, w_ready, b_valid;
    logic [3:0] b_id; logic [1:0] b_resp; logic [31:0] b_user;
    logic r_valid; logic [3:0] r_id; logic [63:0] r_data; logic [1:0] r_resp;
    logic r_last; logic [31:0] r_user;
  } resp_t;
  req_t req;
  resp_t resp;
  logic [113:0] cvx;
  assign cvx = (114'b1 << 113) | (114'b1 << 79);
  cva6 dut(.clk_i(clk), .rst_ni(rst_n), .boot_addr_i(32'h80000000), .hart_id_i('0),
           .irq_i('0), .ipi_i(1'b0), .time_irq_i(1'b0), .debug_req_i(1'b0),
           .cvxif_req_o(), .cvxif_resp_i(cvx), .noc_req_o(req), .noc_resp_i(resp));

  byte unsigned rom[65536], ram[65536];
  string image, console;
  integer fd, image_bytes, cycles, reads, beats;
  logic rd_active, wr_active, b_active;
  logic [3:0] rd_id, wr_id;
  logic [63:0] rd_addr, wr_addr, rd_first, wr_first;
  logic [7:0] rd_len, wr_len, rd_beat, wr_beat;
  logic [2:0] rd_size, wr_size;
  logic [1:0] rd_burst, wr_burst;

  function automatic logic [63:0] next_addr(input logic [63:0] addr, first,
      input logic [2:0] size, input logic [7:0] len, input logic [1:0] burst);
    logic [63:0] step, span;
    step = 64'd1 << size;
    span = step * (int'(len) + 1);
    case (burst)
      0: return addr;
      1: return addr + step;
      2: return (first & ~(span - 1)) | ((addr + step) & (span - 1));
      default: $fatal(1, "unsupported AXI burst");
    endcase
  endfunction

  function automatic byte unsigned load_byte(input logic [63:0] addr);
    case (addr[63:16])
      'h8000: return rom[addr[15:0]];
      'h4000: return ram[addr[15:0]];
      default: return 0;
    endcase
  endfunction

  always_comb begin
    resp = '0;
    resp.ar_ready = rst_n && !rd_active;
    resp.aw_ready = rst_n && !wr_active && !b_active;
    resp.w_ready = rst_n && wr_active;
    resp.b_valid = b_active;
    resp.b_id = wr_id;
    resp.r_valid = rd_active;
    resp.r_id = rd_id;
    resp.r_last = rd_beat == rd_len;
    for (int i = 0; i < 8; i++) resp.r_data[i*8+:8] = load_byte((rd_addr & ~64'd7) + i);
  end

  initial begin
    if ($bits(req)!=374 || $bits(resp)!=146) $fatal(1, "incorrect AXI packing");
    if (!$value$plusargs("image=%s",image)) $fatal(1, "missing boot image");
    fd = $fopen(image,"rb");
    if (!fd) $fatal(1, "missing boot image");
    image_bytes = $fread(rom,fd);
    $fclose(fd);
    if (image_bytes == 0 || image_bytes == $size(rom)) $fatal(1,"bad boot image size");
    repeat (8) @(negedge clk);
    rst_n = 1;
  end

  always @(posedge clk) if (rst_n) begin
    cycles <= cycles + 1;
    if (cycles > 30000) $fatal(1, "CVA6 did not exit");
    if (req.ar_valid && resp.ar_ready) begin
      if (req.ar.addr[63:16] != 'h8000 && req.ar.addr[63:16] != 'h4000)
        $fatal(1,"unexpected load %h", req.ar.addr);
      reads <= reads + 1;
      rd_active <= 1; rd_addr <= req.ar.addr; rd_first <= req.ar.addr; rd_len <= req.ar.len;
      rd_beat <= 0; rd_size <= req.ar.size; rd_burst <= req.ar.burst; rd_id <= req.ar.id;
    end
    if (resp.r_valid && req.r_ready) begin
      beats <= beats + 1;
      rd_active <= !resp.r_last;
      rd_beat <= rd_beat + 1;
      rd_addr <= next_addr(rd_addr, rd_first, rd_size, rd_len, rd_burst);
    end
    if (req.aw_valid && resp.aw_ready) begin
      wr_active <= 1; wr_addr <= req.aw.addr; wr_first <= req.aw.addr; wr_len <= req.aw.len;
      wr_beat <= 0; wr_size <= req.aw.size; wr_burst <= req.aw.burst; wr_id <= req.aw.id;
    end
    if (req.w_valid && resp.w_ready) begin
      if (req.w.last != (wr_beat == wr_len)) $fatal(1,"unexpected AXI WLAST");
      for (int i=0; i<8; i++) if (req.w.strb[i]) begin
        logic [63:0] addr;
        addr = (wr_addr & ~64'd7) + i;
        case (addr[63:16])
          'h4000: ram[addr[15:0]] <= req.w.data[i*8+:8];
          'h1000: begin
            if (addr == 'h10000000) console = {console, req.w.data[i*8+:8]};
            if (addr == 'h10000008) begin
              if (req.w.data[31:0] != 0 || console != "ok\n" || reads == 0 || beats == 0)
                $fatal(1,"CVA6 exit=%h output=%s",req.w.data[31:0],console);
              $display("CVA6_BOOT_PASS cycles=%0d reads=%0d beats=%0d",cycles,reads,beats);
              $finish;
            end
          end
          default: $fatal(1,"unsupported store %h",addr);
        endcase
      end
      wr_active <= !req.w.last; b_active <= req.w.last;
      wr_beat <= wr_beat + 1;
      wr_addr <= next_addr(wr_addr,wr_first,wr_size,wr_len,wr_burst);
    end
    if (b_active && req.b_ready) b_active <= 0;
  end
endmodule
