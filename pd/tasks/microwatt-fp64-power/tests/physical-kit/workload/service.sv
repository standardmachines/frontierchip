`timescale 1ns/1ps
module public_microwatt_service;
    reg clk = 0, reset_n = 0;
    wire flash_select, flash_clk;
    wire [3:0] flash_out, flash_oe;
    reg flash_in = 0;
    wire [31:0] gpio, direction;
    reg [15:0] operand;
    reg [15:0] expected;
    reg [7:0] image [0:4095];
    reg [31:0] header;
    integer bits = 0, address = 0, transactions = 0, returned_bits = 0;
    integer clocks = 0, image_bytes, i;

    initial begin
        if (!$value$plusargs("operand=%d", operand) ||
            !$value$plusargs("bytes=%d", image_bytes) ||
            image_bytes < 4 || image_bytes > 4096)
            $fatal(1, "Expected a 16-bit GPIO operand and an instruction image size");
        for (i = 0; i < 4096; i = i + 1) image[i] = 8'h00;
        $readmemh("program.hex", image, 0, image_bytes - 1);
        expected = 16'h4000 | ((operand * 29 + 16) & 16'h3fff);
        repeat (50) @(negedge clk);
        reset_n = 1;
    end
    always #5 clk = !clk;
    microwatt dut(
        .ext_clk(clk), .ext_rst(reset_n), .alt_reset(1'b1),
        .uart0_rxd(1'b1), .jtag_tck(1'b0), .jtag_tdi(1'b0),
        .jtag_tms(1'b0), .jtag_trst(!reset_n),
        .gpio_in({operand, 16'b0}), .simplebus_bus_in(8'b0),
        .simplebus_parity_in(1'b0), .simplebus_irq(1'b0),
        .spi_flash_cs_n(flash_select), .spi_flash_clk(flash_clk),
        .spi_flash_sdat_o(flash_out), .spi_flash_sdat_oe(flash_oe),
        .spi_flash_sdat_i({2'b0, flash_in, 1'b0}),
        .gpio_out(gpio), .gpio_dir(direction)
    );

    always @(negedge flash_select) if (reset_n) begin
        header = 0;
        bits = 0;
        transactions = transactions + 1;
    end
    always @(posedge flash_clk) if (reset_n && !flash_select) begin
        if (bits < 32) begin
            if (flash_oe[0] !== 1'b1 || $isunknown(flash_out[0]))
                $fatal(1, "Microwatt did not drive the SPI command/address");
            header = {header[30:0], flash_out[0]};
        end
        bits = bits + 1;
        if (bits == 32) begin
            if (header[31:24] !== 8'h03 || header[23:0] >= 4096)
                $fatal(1, "Unexpected SPI instruction read %h", header);
            address = header[23:0];
        end else if (bits > 32) begin
            if (flash_oe[1] !== 1'b0) $fatal(1, "Microwatt drove the flash return lane");
            returned_bits = returned_bits + 1;
        end
    end
    always @(negedge flash_clk) if (reset_n && !flash_select && bits >= 32) begin
        if (address + ((bits - 32) / 8) >= 4096) $fatal(1, "SPI read exceeds the image");
        flash_in = image[address + ((bits - 32) / 8)][7 - (bits - 32) % 8];
    end
    always @(negedge clk) if (reset_n) begin
        clocks = clocks + 1;
        if (direction === 32'h00007fff && gpio[14:0] !== 15'b0) begin
            if (gpio !== {16'b0, expected})
                $fatal(1, "Microwatt returned %h instead of %h", gpio, expected);
            if (transactions == 0 || returned_bits < 256)
                $fatal(1, "Insufficient SPI instruction fetch");
            $display("PASS Microwatt booted, multiplied the GPIO operand, and verified SRAM readback");
            $finish;
        end
        if (clocks > 150000) $fatal(1, "Microwatt firmware timed out");
    end
endmodule
