# Continue from the issued linked database and preserve its pin and macro placement.
source routes/inputs.tcl
foreach lib $libs { read_liberty $lib }
read_db $seed
if {[[ord::get_db_block] getName] ne $expected_top} { error "wrong top in input ODB" }
read_sdc $::env(COLLECTION_SDC)
source $setrc
set_routing_layers -signal $signal_layers -clock $clock_layers
if {![llength [all_clocks]]} { error "issued SDC declares no clocks" }
if {$::env(COLLECTION_CHECK)} { exit }

if {$pdn ne {}} {
    source $pdn
    pdngen
}
set density [expr {max(0.60, [gpl::get_global_placement_uniform_density])}]
global_placement -density $density -timing_driven -routability_driven
estimate_parasitics -placement
repair_design
detailed_placement
clock_tree_synthesis
set_propagated_clock [all_clocks]
detailed_placement
estimate_parasitics -placement
repair_timing -setup
repair_timing -hold
detailed_placement
check_placement
pin_access
global_route
estimate_parasitics -global_routing
detailed_route -output_drc [file join $::env(COLLECTION_WORK) drc.rpt]
filler_placement $fillers
write_db [file join $::env(COLLECTION_WORK) 6_final.odb]
