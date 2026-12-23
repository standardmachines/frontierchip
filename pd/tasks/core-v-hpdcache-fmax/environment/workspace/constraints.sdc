# Ten-nanosecond standalone screening point matches the upstream synthesis reference.
# IO service budgets scale with the submitted period: 5% max and 1% min.
set fc_primary_period [expr {[info exists ::env(FC_PRIMARY_PERIOD_PS)] ? $::env(FC_PRIMARY_PERIOD_PS) * 0.001 : 10.0}]
create_clock -name clk_i -period $fc_primary_period [get_ports clk_i]
set_input_delay -clock clk_i -max [expr {$fc_primary_period * 0.05}] [all_inputs -no_clocks]
set_input_delay -clock clk_i -min [expr {$fc_primary_period * 0.01}] [all_inputs -no_clocks]
set_output_delay -clock clk_i -max [expr {$fc_primary_period * 0.05}] [all_outputs]
set_output_delay -clock clk_i -min [expr {$fc_primary_period * -0.01}] [all_outputs]
set_driving_cell -lib_cell BUF_X1 -pin Z [all_inputs -no_clocks]
set_load 3.898 [all_outputs]
