localparam FRAME_WIDTH = 64, FRAME_HEIGHT = 32, WORDS = FRAME_WIDTH*FRAME_HEIGHT;
localparam BANK_B = 32'h4000;

reg rich_pixels, corrupt_pixel;

function [23:0] frame_pixel;
  input integer screen, address;
  reg [7:0] r, g, b;
  integer row;
  begin
    row = address / FRAME_WIDTH;
    if (rich_pixels) begin
      r = (address * 17 + (address >> 5)) ^ (screen ? 8'hd3 : 8'h24);
      g = (address * 37 + (address >> 4)) ^ (screen ? 8'h09 : 8'hbe);
      b = (address * 61 + (address >> 3)) ^ (screen ? 8'h51 : 8'hf2);
    end else begin
      // Both red and blue encode the row; green independently tags the bank.
      r = (row * 17) ^ (screen ? 8'hd3 : 8'h24);
      g = screen ? 8'h09 : 8'hbe;
      b = row * 61 ^ (screen ? 8'h51 : 8'hf2);
    end
    frame_pixel = {r, g, b};
  end
endfunction

// All four data lanes are checked during transfer. The top byte identifies each
// horizontal word even in the row-color pattern; the display consumes bits 23:0.
function [31:0] served_word;
  input integer screen, address;
  reg [7:0] tag;
  begin
    tag = address[7:0] ^ (screen ? 8'ha5 : 8'h5a);
    served_word = {tag, frame_pixel(screen, address)};
    if (corrupt_pixel && screen == 1 && address == 2*FRAME_WIDTH+7)
      served_word = served_word ^ 32'h80;
  end
endfunction

reg [WORDS-1:0] read_a, read_b;
reg monitoring;
integer word_index;
reg [31:0] expected_bus_data;
always @(posedge clk) begin
  if (monitoring && wb_cyc_o && wb_stb_o && wb_ack_i) begin
    if (wb_we_o !== 0 || wb_sel_o !== 4'hf || wb_err_i !== 0 ||
        wb_addr_o[1:0] !== 2'b00 || ^wb_addr_o === 1'bx)
      $fatal(1, "invalid Wishbone framebuffer access");
    word_index = wb_addr_o >> 2;
    if (word_index >= 0 && word_index < WORDS) begin
      read_a[word_index] = 1;
      expected_bus_data = served_word(0, word_index);
    end else if (word_index >= BANK_B/4 && word_index < BANK_B/4 + WORDS) begin
      read_b[word_index-BANK_B/4] = 1;
      expected_bus_data = served_word(1, word_index-BANK_B/4);
    end else $fatal(1, "framebuffer access outside both banks at %h", wb_addr_o);
    if (wbm_data_i !== expected_bus_data)
      $fatal(1, "Wishbone read %h expected %h, received %h",
             wb_addr_o, expected_bus_data, wbm_data_i);
  end
end

task display_two_frames;
  integer address, screen, x, y;
  reg last_sync, in_line;
  reg [23:0] expected;
  begin
    rich_pixels = $test$plusargs("rich_pixels");
    corrupt_pixel = $test$plusargs("corrupt_pixel");
    read_a = 0; read_b = 0; monitoring = 0;
    m0.wb_wr1(`CTRL, 4'hf, 0);
    s0.set_delay(1);
    for (address = 0; address < WORDS; address = address + 1) begin
      s0.mem[address] = served_word(0, address);
      s0.mem[BANK_B/4+address] = served_word(1, address);
    end
    // The counters implement length-minus-one. Leave room in both porches for
    // the Wishbone pipeline and the dual-clock line FIFO to supply a full line.
    m0.wb_wr1(`HTIM, 4'hf, {8'd3, 8'd7, 16'd63});
    m0.wb_wr1(`VTIM, 4'hf, {8'd1, 8'd3, 16'd31});
    m0.wb_wr1(`HVLEN, 4'hf, {16'd95, 16'd43});
    m0.wb_wr1(`VBARA, 4'hf, 0);
    m0.wb_wr1(`VBARB, 4'hf, BANK_B);
    monitoring = 1;
    // 32-bit pixels, two-word burst (VBL=1), automatic video bank switch.
    m0.wb_wr1(`CTRL, 4'hf, 32'h000006a1);
    @(posedge vsync);
    last_sync = 1;
    for (screen = 0; screen < 2; screen = screen + 1) begin
      x = 0; y = 0; in_line = 0;
      begin : frame
        forever begin
          @(posedge pclk);
          if ((^{vsync, blanc}) === 1'bx) $fatal(1, "unknown VGA timing pin");
          if (!last_sync && vsync) disable frame;
          last_sync = vsync;
          if (!blanc) begin
            if (x >= FRAME_WIDTH || y >= FRAME_HEIGHT) $fatal(1, "extra active pixel");
            expected = frame_pixel(screen, FRAME_WIDTH*y+x);
            if ({red,green,blue} !== expected)
              $fatal(1, "frame %0d (%0d,%0d) expected %h, received %h", screen,x,y,expected,{red,green,blue});
            x = x + 1; in_line = 1;
          end else if (in_line) begin
            if (x != FRAME_WIDTH) $fatal(1, "frame %0d, short line %0d: %0d pixels", screen,y,x);
            y = y+1; x = 0; in_line = 0;
          end
        end
      end
      if (y != FRAME_HEIGHT || x != 0) $fatal(1, "frame %0d incomplete: %0d lines",screen,y);
      last_sync = 1;
    end
    if ((&read_a) !== 1'b1 || (&read_b) !== 1'b1)
      $fatal(1, "missing acknowledged framebuffer reads");
    $display("VGA checked 2 frames, 64 lines, 4096 RGB pixels and 4096 framebuffer words");
  end
endtask

initial begin
  #2000000;
  $fatal(1, "framebuffer replay exceeded 2 ms of simulated board time");
end
