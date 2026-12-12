# Ten-nanosecond standalone screening point matches the upstream synthesis reference.
create_clock -name clk_i -period [expr {[info exists ::env(FC_PRIMARY_PERIOD_PS)] ? $::env(FC_PRIMARY_PERIOD_PS) * 0.001 : 10.0}] [get_ports clk_i]
set_input_delay -clock clk_i -max 0.50 [all_inputs -no_clocks]
set_input_delay -clock clk_i -min 0.10 [all_inputs -no_clocks]
set_output_delay -clock clk_i -max 0.50 [all_outputs]
set_output_delay -clock clk_i -min -0.10 [all_outputs]
set_driving_cell -lib_cell BUF_X1 -pin Z [all_inputs -no_clocks]
set_load 3.898 [all_outputs]
