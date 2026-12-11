create_clock -name clk -period 40 [get_ports clk]
set_input_delay -clock clk 1.0 [get_ports {srstn tpu_start}]
set_output_delay -clock clk 1.0 [get_ports tpu_done]
