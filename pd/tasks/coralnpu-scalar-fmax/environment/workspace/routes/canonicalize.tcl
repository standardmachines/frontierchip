# Link the original mapped circuit and evaluate the entire issued source SDC in OpenSTA.
proc check_source_timing {} {
    foreach lib [split $::env(FC_STA_LIBERTIES) "\n"] { read_liberty $lib }
    foreach netlist [split $::env(FC_STA_NETLISTS) "\n"] { read_verilog $netlist }
    link_design $::env(DESIGN_NAME)
    source routes/sta_export_units.tcl
    uplevel #0 [list source $::env(FC_STA_INPUT)]
    if {![llength [all_clocks]]} { error "issued SDC did not create any clocks" }
    fc_restore_liberty_units
    write_sdc -no_timestamp -digits 12 $::env(FC_STA_OUTPUT)
    report_clock_properties
    report_checks -path_delay min_max
    puts "FC_STA_SOURCE_TIMING_READ"
}
if {[catch {check_source_timing} message options]} {
    puts stderr [dict get $options -errorinfo]
    exit 1
}
exit 0
