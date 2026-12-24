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

# Run after pdngen. Where two straps overlap by less than one cut, such as at the end of a macro
# strap, pdngen places a via whose cut sticks out of its own metal, which signoff rejects. This
# removes those vias, and any strap piece too small to hold another. It stops if a longer strap has
# no via left, or if a supply net that was connected no longer is.
proc remove_uncovered_power_vias {} {
    set vias 0
    set pieces 0
    foreach net [[ord::get_db_block] getNets] {
        if {![$net isSpecial] || [$net getSigType] ni {POWER GROUND}} { continue }
        set name [$net getName]
        set straps [dict create]
        set covered {}
        set uncovered {}
        foreach wire [$net getSWires] {
            foreach shape [$wire getWires] {
                if {![$shape isVia]} {
                    dict lappend straps [[$shape getTechLayer] getName] \
                        [list $shape [$shape xMin] [$shape yMin] [$shape xMax] [$shape yMax]]
                    continue
                }
                set via [$shape getBlockVia]
                if {$via eq "NULL"} { set via [$shape getTechVia] }
                set key [$via getName]
                if {![info exists overhang($key)]} {
                    set cuts {}
                    set plates($key) [dict create]
                    foreach box [$via getBoxes] {
                        set corners [list [$box xMin] [$box yMin] [$box xMax] [$box yMax]]
                        set layer [$box getTechLayer]
                        if {[$layer getType] eq "CUT"} {
                            lappend cuts $corners
                        } else {
                            dict set plates($key) [$layer getName] $corners
                        }
                    }
                    set overhang($key) 0
                    foreach cut $cuts {
                        lassign $cut x0 y0 x1 y1
                        set cut_size($key) [expr {min($x1 - $x0, $y1 - $y0)}]
                        dict for {layer plate} $plates($key) {
                            lassign $plate px0 py0 px1 py1
                            if {$x0 < $px0 || $y0 < $py0 || $x1 > $px1 || $y1 > $py1} {
                                set overhang($key) 1
                            }
                        }
                    }
                }
                lappend [expr {$overhang($key) ? "uncovered" : "covered"}] \
                    [list $shape $key {*}[$shape getViaXY]]
            }
        }
        if {![llength $uncovered]} { continue }
        set was_connected [expr {![catch { check_power_grid -net $name -floorplanning }]}]

        # The straps that the vias to remove are on, with the size of the cut that did not fit.
        set affected [dict create]
        foreach placed $uncovered {
            lassign $placed shape key x y
            dict for {layer plate} $plates($key) {
                if {![dict exists $straps $layer]} { continue }
                lassign $plate px0 py0 px1 py1
                foreach strap [dict get $straps $layer] {
                    lassign $strap _ x0 y0 x1 y1
                    if {$x0 < $x + $px1 && $x + $px0 < $x1 && $y0 < $y + $py1 && $y + $py0 < $y1} {
                        dict set affected [list $layer {*}$strap] $cut_size($key)
                    }
                }
            }
            odb::dbSBox_destroy $shape
            incr vias
        }
        foreach placed $covered {
            lassign $placed _ key x y
            foreach strap [dict keys $affected] {
                lassign $strap layer _ x0 y0 x1 y1
                if {$x0 <= $x && $x <= $x1 && $y0 <= $y && $y <= $y1 && [dict exists $plates($key) $layer]} {
                    dict unset affected $strap
                }
            }
        }
        dict for {strap cut} $affected {
            lassign $strap layer shape x0 y0 x1 y1
            if {min($x1 - $x0, $y1 - $y0) >= $cut} {
                set units [expr {double([[ord::get_db_block] getDbUnitsPerMicron])}]
                set at [lmap value [list $x0 $y0 $x1 $y1] { expr {$value / $units} }]
                error "The $name strap on $layer at $at um has no via left, because each of its vias had\
                    a cut outside the metal. Move the macro next to it or change the straps."
            }
            odb::dbSBox_destroy $shape
            incr pieces
        }
        if {$was_connected && [catch { check_power_grid -net $name -floorplanning }]} {
            error "Supply net $name is no longer connected after removing vias with a cut outside their\
                metal. Move the macros at the places reported above or change the straps."
        }
    }
    puts "Removed $vias power vias with a cut outside their metal and $pieces strap pieces smaller than a cut."
}

# Stop unless the grid's metal connects all shapes and pins of both supplies. Signoff makes the
# same check, so any grid has to pass it, whichever layers it uses. "-floorplanning" leaves out
# instances that aren't fixed, such as the cells still to be placed.
proc require_connected_supplies {args} {
    foreach name {VDD VSS} {
        if {[catch { check_power_grid -net $name {*}$args } result] || $result ne "1"} {
            error "The supply grid is incomplete: it doesn't connect all shapes and supply pins of\
                $name ($result). Any it found are listed above. Check the grid's straps and\
                connections."
        }
    }
    puts "The supply grid connects all shapes and supply pins of VDD and VSS."
}

if {$pdn ne {}} {
    source $pdn
    pdngen
    remove_uncovered_power_vias
}
require_connected_supplies -floorplanning
set density [expr {max(0.40, [gpl::get_global_placement_uniform_density])}]
global_placement -density $density -timing_driven -routability_driven -max_phi_coef 1.02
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
require_connected_supplies
pin_access
# Hold back layer capacity for pin access and local wires.
set_global_routing_layer_adjustment metal2 0.5
set_global_routing_layer_adjustment metal3 0.4
set_global_routing_layer_adjustment metal5 0.3
set_macro_extension 2
global_route
estimate_parasitics -global_routing
# Stop after router pass 40 at the latest, so that the route always ends. Raise
# -droute_end_iter, up to 64, if violations are left.
detailed_route -droute_end_iter 40 -output_drc [file join $::env(COLLECTION_WORK) drc.rpt]
filler_placement $fillers
connect_and_check_supply_terms [ord::get_db_block] $supply_options
write_db [file join $::env(COLLECTION_WORK) 6_final.odb]
puts "The router left [detailed_route_num_drvs] routing violations in this layout."
