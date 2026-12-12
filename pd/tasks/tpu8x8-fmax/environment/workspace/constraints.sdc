create_clock -name clk -period [expr {[info exists ::env(FC_PRIMARY_PERIOD_PS)] ? $::env(FC_PRIMARY_PERIOD_PS) * 0.001 : 40}] [get_ports clk]
set_input_delay -clock clk 1.0 [get_ports {srstn tpu_start}]
set_output_delay -clock clk 1.0 [get_ports tpu_done]
