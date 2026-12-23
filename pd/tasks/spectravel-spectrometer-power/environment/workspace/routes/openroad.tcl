# Continue from the issued linked database and preserve its pin and macro placement.
source routes/inputs.tcl
foreach lib $libs { read_liberty $lib }
read_db $seed
if {[[ord::get_db_block] getName] ne $expected_top} { error "wrong top in input ODB" }
read_sdc $::env(COLLECTION_SDC)
source $setrc
set_dont_use {
    sky130_fd_sc_hd__dlrtn_4
    sky130_fd_sc_hd__dlrtp_4
    sky130_fd_sc_hd__lpflow_clkbufkapwr_1
    sky130_fd_sc_hd__lpflow_clkbufkapwr_16
    sky130_fd_sc_hd__lpflow_clkbufkapwr_2
    sky130_fd_sc_hd__lpflow_clkbufkapwr_4
    sky130_fd_sc_hd__lpflow_clkbufkapwr_8
    sky130_fd_sc_hd__lpflow_clkinvkapwr_1
    sky130_fd_sc_hd__lpflow_clkinvkapwr_16
    sky130_fd_sc_hd__lpflow_clkinvkapwr_2
    sky130_fd_sc_hd__lpflow_clkinvkapwr_4
    sky130_fd_sc_hd__lpflow_clkinvkapwr_8
    sky130_fd_sc_hd__lpflow_decapkapwr_12
    sky130_fd_sc_hd__lpflow_decapkapwr_3
    sky130_fd_sc_hd__lpflow_decapkapwr_4
    sky130_fd_sc_hd__lpflow_decapkapwr_6
    sky130_fd_sc_hd__lpflow_decapkapwr_8
    sky130_fd_sc_hd__lpflow_isobufsrckapwr_16
    sky130_fd_sc_hd__lpflow_lsbuf_lh_hl_isowell_tap_1
    sky130_fd_sc_hd__lpflow_lsbuf_lh_hl_isowell_tap_2
    sky130_fd_sc_hd__lpflow_lsbuf_lh_hl_isowell_tap_4
    sky130_fd_sc_hd__lpflow_lsbuf_lh_isowell_4
    sky130_fd_sc_hd__lpflow_lsbuf_lh_isowell_tap_1
    sky130_fd_sc_hd__lpflow_lsbuf_lh_isowell_tap_2
    sky130_fd_sc_hd__lpflow_lsbuf_lh_isowell_tap_4
    sky130_fd_sc_hd__macro_sparecell
    sky130_fd_sc_hd__xor3_4
}
set_routing_layers -signal $signal_layers -clock $clock_layers
if {![llength [all_clocks]]} { error "issued SDC declares no clocks" }
if {$::env(COLLECTION_CHECK)} { exit }

# Snapshot the issued seed before the route builds a grid. The judge resolves
# its own rail names independently from the sealed template.
proc starter_supply_options {block sky130hd} {
    set ordinary [dict create VDD POWER VSS GROUND]
    if {!$sky130hd} { return [list $ordinary] }

    set defaults [dict create VPWR POWER VGND GROUND]
    set seed [dict create]
    foreach net [$block getNets] {
        set kind [$net getSigType]
        if {$kind in {POWER GROUND} && [$net isSpecial]} {
            dict set seed [$net getName] $kind
        }
    }
    set pins {}
    foreach pin [$block getBTerms] {
        if {[$pin getSigType] in {POWER GROUND}} {
            lappend pins [[$pin getNet] getName]
        }
    }
    # Only a blank Sky130 template admits either complete pair.
    if {![dict size $seed] && ![llength $pins]} { return [list $defaults $ordinary] }
    set expected $defaults
    if {[dict size [dict remove $seed VPWR VGND]]} {
        # A wrapper can declare a disjoint set of named supply domains.
        if {[dict exists $seed VPWR] || [dict exists $seed VGND]
                || "POWER" ni [dict values $seed] || "GROUND" ni [dict values $seed]} {
            error "inconsistent Sky130 seed supplies"
        }
        set expected $seed
    }
    dict for {name kind} $seed {
        if {[dict get $expected $name] ne $kind} { error "wrong supply type for $name" }
    }
    foreach name $pins {
        if {![dict exists $expected $name]} { error "unlisted supply pin on $name" }
    }
    return [list $expected]
}

# Newly inserted cells do not inherit database global-connection rules.
proc connect_and_check_supply_terms {block options} {
    global_connect
    set routed [dict create]
    foreach net [$block getNets] {
        set kind [$net getSigType]
        if {$kind ni {POWER GROUND}} { continue }
        if {![llength [$net getSWires]]} {
            if {[$net getWire] eq "NULL" && ![$net getBTermCount] && ![$net getITermCount]} {
                continue
            }
            error "missing supply grid on [$net getName]"
        }
        dict set routed [$net getName] $kind
    }
    set matched 0
    foreach expected $options {
        if {[dict size $expected] != [dict size $routed]} { continue }
        if {[dict merge $expected $routed] eq $expected} {
            set matched 1
            break
        }
    }
    if {!$matched} { error "unexpected routed supplies: $routed, expected one of $options" }
    foreach inst [$block getInsts] {
        set master [$inst getMaster]
        set type [$master getType]
        if {$type in {CORE_SPACER FILLER DECAP CORE_ANTENNACELL PAD_SPACER}
                || [string match ENDCAP* $type]} { continue }
        foreach term [$inst getITerms] {
            set pin [$term getMTerm]
            set kind [$pin getSigType]
            if {$kind ni {POWER GROUND}} { continue }
            set net [$term getNet]
            # Some DEF seeds have no stored rules. Fill only an unbound core
            # pin matching an admitted rail name, or a standard well-bias pin
            # (VNW/VPB -> unique POWER rail, VPW/VNB -> unique GROUND rail).
            if {$net eq "NULL" && [$master isCore]} {
                set name [$pin getName]
                set target ""
                if {[dict exists $routed $name] && [dict get $routed $name] eq $kind} {
                    set target $name
                } elseif {($name in {VNW VPB} && $kind eq "POWER")
                        || ($name in {VPW VNB} && $kind eq "GROUND")} {
                    set matching {}
                    dict for {rname rkind} $routed {
                        if {$rkind eq $kind} { lappend matching $rname }
                    }
                    if {[llength $matching] == 1} {
                        set target [lindex $matching 0]
                    }
                }
                if {$target ne ""} {
                    set named [$block findNet $target]
                    if {$named ne "NULL" && [$named isSpecial]} {
                        $term connect $named
                        set net [$term getNet]
                    }
                }
            }
            if {$net eq "NULL" || ![dict exists $routed [$net getName]]
                    || [dict get $routed [$net getName]] ne $kind} {
                error "check the $kind connection of [$inst getName]/[$pin getName]"
            }
        }
    }
}
set supply_options [starter_supply_options [ord::get_db_block] 1]
if {$pdn ne {}} {
    source $pdn
    pdngen
    finish_supply_grid
}
set_dont_use {sky130_fd_sc_hd__probe* sky130_fd_sc_hd__lpflow_*}
set antenna_cell sky130_fd_sc_hd__diode_2
proc repair_routed_antennas {} {
    global antenna_cell
    for {set pass 0} {[check_antennas]} {incr pass} {
        if {$pass == 8} { error "antenna violations remain after $pass repairs" }
        repair_antennas $antenna_cell
        global_connect
        detailed_route -output_drc [file join $::env(COLLECTION_WORK) drc.rpt]
    }
}
set density [expr {max(0.60, [gpl::get_global_placement_uniform_density])}]
global_placement -density $density -timing_driven -routability_driven
estimate_parasitics -placement
repair_design -slew_margin 30 -cap_margin 30
global_connect
detailed_placement
clock_tree_synthesis -sink_clustering_enable -dont_use_dummy_load -clustering_unbalance_ratio 0.5
global_connect
set_propagated_clock [all_clocks]
detailed_placement
estimate_parasitics -placement
repair_timing -setup
repair_timing -hold -hold_margin 0.1
global_connect
detailed_placement
check_placement
pin_access
global_route
repair_antennas $antenna_cell -iterations 5
estimate_parasitics -global_routing
detailed_route -output_drc [file join $::env(COLLECTION_WORK) drc.rpt]
repair_routed_antennas
filler_placement $fillers
connect_and_check_supply_terms [ord::get_db_block] $supply_options
write_db [file join $::env(COLLECTION_WORK) 6_final.odb]
