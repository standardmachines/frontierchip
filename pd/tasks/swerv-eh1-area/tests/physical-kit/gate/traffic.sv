// Count distinct active hard-memory instances at their actual clock boundaries.
package bank_traffic;
  int reads[int];
  int writes[int];
  bit enabled;
endpackage

module traffic_count #(parameter int WIDTH = 0)(input clk, ce_in, we_in);
  bit seen_read, seen_write;
  always @(posedge clk) begin
    if (bank_traffic::enabled && ce_in) begin
      if (we_in && !seen_write) begin
        seen_write = 1;
        bank_traffic::writes[WIDTH]++;
      end
      if (!we_in && !seen_read) begin
        seen_read = 1;
        bank_traffic::reads[WIDTH]++;
      end
    end
  end
endmodule

bind fakeram45_2048x39 traffic_count #(39) usage (.clk, .ce_in, .we_in);
bind fakeram45_256x34  traffic_count #(34) usage (.clk, .ce_in, .we_in);
bind fakeram45_64x21   traffic_count #(21) usage (.clk, .ce_in, .we_in);
