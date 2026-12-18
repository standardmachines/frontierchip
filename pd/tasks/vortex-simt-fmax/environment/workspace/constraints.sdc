set target_period [expr {[info exists ::env(FC_PRIMARY_PERIOD_PS)] ? $::env(FC_PRIMARY_PERIOD_PS) * 0.001 : 3.0}]
set target_uncertainty 0.025
set target_io_delay 0.0625

create_clock -name clk -period $target_period [get_ports clk]
set_clock_uncertainty $target_uncertainty [get_clocks clk]

# Virtual Clock (for I/O)
create_clock -name ext_clk -period $target_period

# I/O Delays — apply to non-clock inputs only.
set_input_delay  $target_io_delay -clock ext_clk [all_inputs -no_clocks]
set_output_delay $target_io_delay -clock ext_clk [all_outputs]
