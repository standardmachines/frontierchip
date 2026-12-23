set_units -time ns
set clk_period [expr {[info exists ::env(FC_PRIMARY_PERIOD_PS)] ? $::env(FC_PRIMARY_PERIOD_PS) * 0.001 : 50}]
create_clock -name wb_clk_i -period $clk_period [get_ports wb_clk_i]
set_clock_uncertainty 0.100 [get_clocks wb_clk_i]
set_max_fanout 16 [current_design]
set pg_names {vccd1 vccd2 vdda1 vdda2 vssd1 vssd2 vssa1 vssa2}
set sig_inputs {}
foreach p [all_inputs -no_clocks] {
  if {[lsearch -exact $pg_names [get_full_name $p]] < 0} {
    lappend sig_inputs $p
  }
}
set sig_outputs {}
foreach p [all_outputs] {
  if {[lsearch -exact $pg_names [get_full_name $p]] < 0} {
    lappend sig_outputs $p
  }
}
set_input_delay -clock wb_clk_i -min 0 $sig_inputs
set_input_delay -clock wb_clk_i -max [expr {$clk_period * 0.2}] $sig_inputs
set_output_delay -clock wb_clk_i -min 0 $sig_outputs
set_output_delay -clock wb_clk_i -max [expr {$clk_period * 0.2}] $sig_outputs
# Undriven top-level analog_io inouts need an explicit max-delay departure bound for check_setup.
set analog_ports [get_ports -quiet {analog_io[*]}]
if {[llength $analog_ports] > 0} {
  set_max_delay [expr {$clk_period * 0.2}] -to $analog_ports
}
unset pg_names sig_inputs sig_outputs analog_ports
