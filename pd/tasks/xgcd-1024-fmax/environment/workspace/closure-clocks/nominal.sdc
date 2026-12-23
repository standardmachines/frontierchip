# The JTAG host drives TCK and the scan pins independently of the GCD core.
set_units -time ns
set core_period_ns [expr {[info exists ::env(FC_PRIMARY_PERIOD_PS)] ? $::env(FC_PRIMARY_PERIOD_PS) * 0.001 : 500}]
create_clock -name core -period $core_period_ns [get_ports clk]
create_clock -name jtag -period 5000 [get_ports {io_in[29]}]
# The 2-bit final_counter flop drives the 1,024-bit Bezout final-update ICGs at core/4.
proc xgcd_pin {escaped plain} {
  set pins [get_pins -quiet $escaped]
  if {[llength $pins] != 1} {set pins [get_pins -quiet $plain]}
  if {[llength $pins] != 1} {error "FC_ANCHOR_MISSING: missing required SDC anchor for XGCD divider pin $plain"}
  return $pins
}
set div4_clk [xgcd_pin {gcd\/final_counter_reg_1_/CLK} {gcd/final_counter_reg_1_/CLK}]
set div4_q [xgcd_pin {gcd\/final_counter_reg_1_/Q} {gcd/final_counter_reg_1_/Q}]
create_generated_clock -name core_div4 -source $div4_clk -master_clock core -divide_by 4 $div4_q
# The start counter clocks 6,152 gated register pins and one direct sink.
set div2_clk [xgcd_pin {gcd\/start_counter_reg/CLK} {gcd/start_counter_reg/CLK}]
set div2_q [xgcd_pin {gcd\/start_counter_reg/Q} {gcd/start_counter_reg/Q}]
create_generated_clock -name core_div2 -source $div2_clk -master_clock core -divide_by 2 $div2_q
set_clock_groups -asynchronous -group {core core_div4 core_div2} -group {jtag}
set_clock_uncertainty 0.100 [all_clocks]
set_max_fanout 16 [current_design]
set_input_delay -clock jtag -min 5 [get_ports {io_in[28] io_in[32]}]
set_input_delay -clock jtag -max 100 [get_ports {io_in[28] io_in[32]}]
set_output_delay -clock jtag -min -5 [get_ports {io_out[13]}]
set_output_delay -clock jtag -max 100 [get_ports {io_out[13]}]
set jtag_in_names {clk io_in[28] io_in[29] io_in[32]}
set core_inputs {}
foreach p [all_inputs] {
  if {[lsearch -exact $jtag_in_names [get_name $p]] < 0} { lappend core_inputs $p }
}
set core_outputs {}
foreach p [all_outputs] {
  if {[get_name $p] ne {io_out[13]}} { lappend core_outputs $p }
}
set_input_delay -clock core -min 0 $core_inputs
set_input_delay -clock core -max [expr {$core_period_ns * 0.2}] $core_inputs
set_output_delay -clock core -min 0 $core_outputs
set_output_delay -clock core -max [expr {$core_period_ns * 0.2}] $core_outputs
unset div4_clk div4_q div2_clk div2_q jtag_in_names core_inputs core_outputs
