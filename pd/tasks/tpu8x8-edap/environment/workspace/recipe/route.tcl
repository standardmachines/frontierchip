# Route one candidate from its bank placement using the common core integration.
read_db $::env(TPU_START_ODB)
read_liberty cells.lib
foreach lib [glob RM_IHP*.lib] {read_liberty $lib}
read_sdc constraints.sdc
set_thread_count $::env(TPU_CPUS)
source pdn.tcl
set_routing_layers -signal Metal2-Metal5 -clock Metal2-Metal5
set_wire_rc -signal -layer Metal3
set_wire_rc -clock -layer Metal4
global_placement -density 0.55
estimate_parasitics -placement
repair_design
detailed_placement
clock_tree_synthesis -buf_list {sg13g2_buf_4 sg13g2_buf_8 sg13g2_buf_16} -sink_clustering_enable -dont_use_dummy_load
set_propagated_clock [all_clocks]
detailed_placement
check_placement
global_connect
global_route
detailed_route -output_drc route.drc
if {![design_is_routed]} {error "candidate contains unrouted signal nets"}
# Stock ORFS fillcell and final_connect on the regular IHP platform (USE_FILL=0).
filler_placement {sg13g2_fill_1 sg13g2_fill_2 sg13g2_fill_4 sg13g2_fill_8}
check_placement
global_connect
set rails [dict create VDD VDD VDD! VDD VDDARRAY! VDD VSS VSS VSS! VSS]
set block [ord::get_db_block]
set supplies 0
foreach inst [$block getInsts] {
    foreach port [[$inst getMaster] getMTerms] {
        set type [$port getSigType]
        if {$type ni {POWER GROUND}} continue
        set pin [$port getName]
        if {![dict exists $rails $pin]} {error "unknown IHP supply $pin"}
        set term [$inst findITerm $pin]
        set expected [$block findNet [dict get $rails $pin]]
        if {$term eq "NULL" || $expected eq "NULL" || [$term getNet] ne $expected} {
            error "unconnected [$inst getName]/$pin"
        }
        incr supplies
    }
}
if {!$supplies || ![design_is_routed]} {error "incomplete final TPU routing"}
write_db routed.odb
