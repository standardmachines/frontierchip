# The RVT cell library declares ps. The parent interface budgets below use ns and fF.
set_cmd_units -time ns -capacitance fF
set fc_primary_period_ns [expr {[info exists ::env(FC_PRIMARY_PERIOD_PS)] ? $::env(FC_PRIMARY_PERIOD_PS) * 0.001 : 2}]
create_clock -name io_aclk -period $fc_primary_period_ns [get_ports io_aclk]
set_clock_uncertainty 0.04 [get_clocks io_aclk]
set_input_delay -clock io_aclk -max 0.10 [all_inputs -no_clocks]
set_input_delay -clock io_aclk -min 0.02 [all_inputs -no_clocks]
set_output_delay -clock io_aclk -max 0.10 [all_outputs]
set_output_delay -clock io_aclk -min -0.02 [all_outputs]
set_input_transition 0.04 [all_inputs]
set_load 4 [all_outputs]
