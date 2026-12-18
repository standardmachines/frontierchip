# ASAP7 Liberty declares ps and fF natively.
create_clock -name io_aclk -period 6000 [get_ports io_aclk]
set_clock_uncertainty 40 [get_clocks io_aclk]
set_input_delay -clock io_aclk -max 100 [all_inputs -no_clocks]
set_input_delay -clock io_aclk -min 20 [all_inputs -no_clocks]
set_output_delay -clock io_aclk -max 100 [all_outputs]
set_output_delay -clock io_aclk -min -20 [all_outputs]
set_input_transition 40 [all_inputs]
set_load 4 [all_outputs]
