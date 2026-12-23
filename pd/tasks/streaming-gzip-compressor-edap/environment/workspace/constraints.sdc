# SDC units are ns and fF for the Nangate45 typical view. IO service
# budgets scale with the submitted period: 2.5% max and 0.5% min.
set fc_primary_period [expr {[info exists ::env(FC_PRIMARY_PERIOD_PS)] ? $::env(FC_PRIMARY_PERIOD_PS) * 0.001 : 20}]
create_clock -name clk -period $fc_primary_period [get_ports clk]
set_input_delay -clock clk -max [expr {$fc_primary_period * 0.025}] [all_inputs -no_clocks]
set_input_delay -clock clk -min [expr {$fc_primary_period * 0.005}] [all_inputs -no_clocks]
set_output_delay -clock clk -max [expr {$fc_primary_period * 0.025}] [all_outputs]
set_output_delay -clock clk -min [expr {$fc_primary_period * -0.005}] [all_outputs]
set_driving_cell -lib_cell BUF_X1 -pin Z [all_inputs -no_clocks]
set_load 3.898 [all_outputs]
