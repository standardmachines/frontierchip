# Three independent board drivers begin low. Their active edges share the measured board time origin.
set_cmd_units -time ns -capacitance fF
set fc_primary_period [expr {[info exists ::env(FC_PRIMARY_PERIOD_PS)] ? $::env(FC_PRIMARY_PERIOD_PS) * 0.001 : 2.0000}]
create_clock -name clock_uncore -period $fc_primary_period \
  -waveform [list [expr {$fc_primary_period / 2.0}] $fc_primary_period] [get_ports clock_uncore]
unset fc_primary_period
create_clock -name serial_tl_0_clock_in -period 10 -waveform {5 10} [get_ports serial_tl_0_clock_in]
create_clock -name jtag_TCK -period 80 -waveform {40 80} [get_ports jtag_TCK]
# Chipyard's original vlsi/example-design.yml specifies 100ps uncertainty on the 500MHz uncore.
set_clock_uncertainty 0.100 [get_clocks clock_uncore]
create_generated_clock -name axi4_mem_0_clock -source [get_ports clock_uncore] -divide_by 1 [get_ports axi4_mem_0_clock]
create_generated_clock -name clock_tap -source [get_ports clock_uncore] -divide_by 1 [get_ports clock_tap]
set_clock_uncertainty 0.100 [get_clocks axi4_mem_0_clock]
set_clock_uncertainty 0.100 [get_clocks clock_tap]
set_clock_groups -asynchronous -group {clock_uncore axi4_mem_0_clock clock_tap} -group {serial_tl_0_clock_in} -group {jtag_TCK}
set_clock_uncertainty 0.100 [get_clocks serial_tl_0_clock_in]
set_clock_uncertainty 0.100 [get_clocks jtag_TCK]
set_max_fanout 20 [current_design]

set io_groups [dict create];set total_ports 0;set physical_outputs {}
foreach port [get_ports *] {
  set name [get_full_name $port]
  set direction [get_property $port direction]
  # OpenDB exposes the floorplan's supply terminals alongside the 363 mapped signal pins.
  if {($name eq "VDD" && $direction eq "power") || ($name eq "VSS" && $direction eq "ground")} {
    continue
  }
  incr total_ports
  if {$direction eq "output"} {lappend physical_outputs $port}
  if {$name in {clock_uncore serial_tl_0_clock_in jtag_TCK}} {set domain primary} elseif {$name in {axi4_mem_0_clock clock_tap}} {set domain forward} elseif {[string match axi4_mem_0_bits_* $name]} {set domain axi} elseif {[string match serial_tl_0_* $name]} {set domain serial} elseif {$name in {uart_0_rxd uart_0_txd}} {set domain uart} elseif {$name in {jtag_TDI jtag_TMS jtag_TDO}} {set domain jtag} elseif {$name in {reset_io jtag_reset custom_boot}} {set domain board_control} else {error "unclassified ChipTop port $name"}
  dict lappend io_groups $domain,$direction $port
}
if {$total_ports!=363 || [dict size $io_groups]!=11} {error "changed ChipTop physical interface"}
foreach {key expected} {primary,input 3 forward,output 2 axi,input 82 axi,output 200 serial,input 34 serial,output 34 uart,input 1 uart,output 1 jtag,input 2 jtag,output 1 board_control,input 3} {
  if {[llength [dict get $io_groups $key]]!=$expected} {error "changed source boundary $key"}
}
# Model the external digital interface with actual Nangate45 BUF_X1. 40.9838ps is the middle
# input-slew entry of its published Liberty table. The load is one BUF_X1/A pin (0.974659fF).
# Both are explicit benchmark electrical assumptions, independent of the on-chip clock tree.
set_driving_cell -lib_cell BUF_X1 -from_pin A -pin Z -input_transition_rise 0.0409838 -input_transition_fall 0.0409838 [all_inputs]
set_load -pin_load 0.974659 $physical_outputs

# The registered AXI memory consumes and launches on the physical forwarded clock. TSI and
# upstream UARTAdapter share the 100MHz simulation board oscillator. The zero-delay external
# registers use the clock pins directly; no package or external pad timing is assumed here.
foreach {domain clock} {axi axi4_mem_0_clock serial serial_tl_0_clock_in uart serial_tl_0_clock_in} {
  foreach limit {-min -max} {
    set_input_delay $limit -clock $clock 0 [dict get $io_groups $domain,input]
    set_output_delay $limit -clock $clock 0 [dict get $io_groups $domain,output]
  }
}
# The four-wire reader sets TMS/TDI on falling edges, then observes TDO at the next rise.
# The board changes custom boot and releases the two external resets on a falling uncore edge.
foreach limit {-min -max} {
  set_input_delay $limit -clock jtag_TCK -clock_fall 0 [dict get $io_groups jtag,input]
  set_output_delay $limit -clock jtag_TCK 0 [dict get $io_groups jtag,output]
  set_input_delay $limit -clock clock_uncore -clock_fall 0 [dict get $io_groups board_control,input]
  set_output_delay $limit -clock clock_uncore 0 [dict get $io_groups forward,output]
}
unset io_groups total_ports physical_outputs
