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
set density [expr {max(0.60, [gpl::get_global_placement_uniform_density])}]
# Split data nets with thousands of loads into nearby groups before timing-driven placement.
# Its buffering re-estimates the whole net after every buffer, which takes hours on a wide
# reset. Later repair steps still size and buffer each group.
proc group_buffer {} {
    set cells {}
    foreach cell [get_lib_cells */*] {
        if {![get_property $cell is_buffer] || [get_property $cell dont_use]} { continue }
        set master [[ord::get_db] findMaster [get_property $cell base_name]]
        if {$master eq "NULL"} { continue }
        foreach pin [$master getMTerms] {
            if {[$pin getSigType] eq "SIGNAL" && [$pin getIoType] eq "OUTPUT"} {
                set port [get_lib_pins [get_property $cell full_name]/[$pin getName]]
                lappend cells [list [get_property $port drive_resistance] [get_property $cell area] $master]
            }
        }
    }
    if {![llength $cells]} { error "no usable buffer for wide nets" }
    # The smallest buffer within four times the strongest drive.
    set strongest [lindex [lsort -real -index 0 $cells] 0 0]
    foreach entry [lsort -real -index 1 $cells] {
        if {[lindex $entry 0] <= 4 * $strongest} { return [lindex $entry 2] }
    }
}
proc split_wide_nets {{widest 2000} {group 200}} {
    set block [ord::get_db_block]
    set clocks [dict create]
    foreach net [sta::find_all_clk_nets] { dict set clocks [$net getName] 1 }
    set wide {}
    foreach net [$block getNets] {
        if {[$net getITermCount] > $widest && [$net getSigType] eq "SIGNAL"
                && ![$net isSpecial] && ![$net isDoNotTouch] && ![dict exists $clocks [$net getName]]} { lappend wide $net }
    }
    if {![llength $wide]} { return }
    global_placement -density $::density -skip_nesterov_place
    set master [group_buffer]
    set count 0
    foreach net $wide {
        set loads {}
        foreach pin [$net getITerms] {
            if {![$pin isInputSignal] || [[$pin getInst] isDoNotTouch]} { continue }
            set box [[$pin getInst] getBBox]
            lappend loads [list [$box xMin] [$box yMin] $pin]
        }
        # Halve the loads along their longer spread until each group is small enough.
        set queue [list $loads]
        while {[llength $queue]} {
            set loads [lindex $queue end]
            set queue [lrange $queue 0 end-1]
            foreach axis {0 1} {
                set sorted($axis) [lsort -integer -index $axis $loads]
                set spread($axis) [expr {[lindex $sorted($axis) end $axis] - [lindex $sorted($axis) 0 $axis]}]
            }
            set loads $sorted([expr {$spread(1) > $spread(0)}])
            set half [expr {[llength $loads] / 2}]
            if {[llength $loads] > $group} {
                lappend queue [lrange $loads 0 $half-1] [lrange $loads $half end]
                continue
            }
            set name "wide_net_buffer_[incr count]"
            set buffer [odb::dbInst_create $block $master $name]
            set output [odb::dbNet_create $block ${name}_net]
            foreach pin [$buffer getITerms] {
                if {[$pin isInputSignal]} { $pin connect $net }
                if {[$pin isOutputSignal]} { $pin connect $output }
            }
            foreach load $loads {
                set pin [lindex $load 2]
                $pin disconnect
                $pin connect $output
            }
            lassign [lindex $loads $half] x y
            $buffer setOrigin $x $y
            $buffer setPlacementStatus PLACED
        }
        puts "Split [$net getName] with [$master getName]"
    }
    puts "Added $count buffers to [llength $wide] wide nets"
}
split_wide_nets
# Resizing or adding a cell makes the timer walk every pin of the supply nets it touches.
# Detach the standard cells until repair is over, then restore them with global_connect.
proc detach_supplies {} {
    set count 0
    foreach net [[ord::get_db_block] getNets] {
        if {[$net getSigType] ni {POWER GROUND}} { continue }
        foreach pin [$net getITerms] {
            if {[[$pin getInst] isCore]} { $pin disconnect; incr count }
        }
    }
    puts "Detached $count supply pins"
}
detach_supplies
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
global_connect
detailed_placement
check_placement
pin_access
global_route
estimate_parasitics -global_routing
detailed_route -output_drc [file join $::env(COLLECTION_WORK) drc.rpt]
filler_placement $fillers
connect_and_check_supply_terms [ord::get_db_block] $supply_options
write_db [file join $::env(COLLECTION_WORK) 6_final.odb]
