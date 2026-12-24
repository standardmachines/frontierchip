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
    source $pdn
    pdngen
    if {[info procs remove_uncovered_power_vias] ne {}} { remove_uncovered_power_vias }
}
set density [expr {max(0.40, [gpl::get_global_placement_uniform_density])}]
global_placement -density $density -timing_driven -routability_driven
estimate_parasitics -placement
repair_design
global_connect
detailed_placement
clock_tree_synthesis
global_connect
set_propagated_clock [all_clocks]
detailed_placement
estimate_parasitics -placement
repair_timing -setup
repair_timing -hold
global_connect
detailed_placement
check_placement
pin_access
# Hold back layer capacity for pin access and local wires.
set_global_routing_layer_adjustment metal2 0.4
set_global_routing_layer_adjustment metal3 0.3
set_global_routing_layer_adjustment metal5 0.5
set_global_routing_layer_adjustment metal6 0.5
set_macro_extension 2
global_route
estimate_parasitics -global_routing
# Stop after router pass 20 at the latest, so that the route always ends. Raise
# -droute_end_iter, up to 64, if violations are left.
detailed_route -droute_end_iter 20 -output_drc [file join $::env(COLLECTION_WORK) drc.rpt]
filler_placement $fillers
connect_and_check_supply_terms [ord::get_db_block] $supply_options
write_db [file join $::env(COLLECTION_WORK) 6_final.odb]
puts "The router left [detailed_route_num_drvs] routing violations in this layout."
