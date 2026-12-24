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
set supply_options [starter_supply_options [ord::get_db_block] 0]
if {$pdn ne {}} {
    cut_rows -halo_width_x 1.0 -halo_width_y 5.04 -row_min_width 5.0
    source $pdn
    pdngen
    if {[info procs remove_repeated_power_vias] ne {}} { remove_repeated_power_vias }
}
# Each chip terminal is its bond pad: the terminal shape lies inside the pad cell's own pin.
# Timing repair must not put a buffer between them, and the net needs no wire, so the router
# stops when it finds no access point. Protect these nets from edits, and hold them special
# while routing, as signoff does. Release both before the layout is written.
proc find_pad_nets {block} {
    set nets {}
    foreach inst [$block getInsts] {
        if {![[$inst getMaster] isPad]} { continue }
        foreach iterm [$inst getITerms] {
            set net [$iterm getNet]
            if {$net eq "NULL" || [$net getSigType] in {POWER GROUND} || ![$net getBTermCount]} { continue }
            if {[$net getBTermCount] != 1 || [$net getITermCount] != 1} {
                error "[$net getName] must join one terminal to one pad"
            }
            set pad [$iterm getBBox]
            foreach pin [[lindex [$net getBTerms] 0] getBPins] {
                foreach box [$pin getBoxes] {
                    if {[$box xMin] < [$pad xMin] || [$box yMin] < [$pad yMin]
                            || [$box xMax] > [$pad xMax] || [$box yMax] > [$pad yMax]} {
                        error "terminal [$net getName] extends beyond its pad"
                    }
                }
            }
            lappend nets $net
        }
    }
    return $nets
}
set pad_nets [find_pad_nets [ord::get_db_block]]
foreach net $pad_nets { $net setDoNotTouch 1 }

# The technology LEF gives plate capacitance alone. Signoff also extracts coupling: across 3,969
# routed nets over 300 um, the median wire had 2.1 times the capacitance estimated from the LEF
# and 95% had less than 2.5 times. Estimate with the coupling, or repair undersizes long wires.
proc estimate_with_coupling {} {
    foreach {layer resistance capacitance} {
        Metal2 0.321 1.93e-4
        Metal3 0.321 1.80e-4
        Metal4 0.321 1.78e-4
        Metal5 0.136 0.40e-4
    } { set_layer_rc -layer $layer -resistance $resistance -capacitance $capacitance }
    set_wire_rc -signal -layer Metal2
    set_wire_rc -clock -layer Metal3
}

# The issued constraints hold the pads' drive and slew controls constant. Repair skips a constant
# net, but signoff still checks its slew, and some of these cross the whole die. Release them
# while repair runs.
proc held_pins {} {
    set held {}
    foreach net [[ord::get_db_block] getNets] {
        if {[$net getSigType] in {POWER GROUND}} { continue }
        set iterm [$net getFirstOutput]
        if {$iterm eq "NULL"} { continue }
        set name [string map {"\\" ""} "[[$iterm getInst] getName]/[[$iterm getMTerm] getName]"]
        set value [sta::pin_case_logic_value [lindex [get_pins $name] 0]]
        if {$value in {0 1}} { lappend held $name $value }
    }
    return $held
}
proc repair_drive {} {
    set held [held_pins]
    foreach {name value} $held { unset_case_analysis [get_pins $name] }
    repair_design -slew_margin 20 -cap_margin 20
    foreach {name value} $held { set_case_analysis $value [get_pins $name] }
    if {[held_pins] ne $held} { error "repair changed the constant pad controls" }
}
# Repair also leaves clock nets alone. Long ones reach the RAM clock pins too slowly.
proc repair_clock_and_drive {} {
    repair_clock_nets -max_wire_length 1000
    repair_drive
    global_connect
    detailed_placement
    estimate_parasitics -placement
}
set antenna_cell gf180mcu_fd_sc_mcu9t5v0__antenna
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
estimate_with_coupling
global_placement -density $density -timing_driven -routability_driven
estimate_parasitics -placement
repair_drive
global_connect
detailed_placement
clock_tree_synthesis
global_connect
set_propagated_clock [all_clocks]
detailed_placement
estimate_parasitics -placement
repair_clock_and_drive
repair_timing -setup
repair_timing -hold -hold_margin 0.25
global_connect
detailed_placement
check_placement
foreach net $pad_nets { $net setSpecial }
pin_access
global_route
repair_antennas $antenna_cell -iterations 5
estimate_parasitics -global_routing
detailed_route -output_drc [file join $::env(COLLECTION_WORK) drc.rpt]
repair_routed_antennas
foreach net $pad_nets { $net clearSpecial; $net setDoNotTouch 0 }
filler_placement $fillers
connect_and_check_supply_terms [ord::get_db_block] $supply_options
write_db [file join $::env(COLLECTION_WORK) 6_final.odb]
