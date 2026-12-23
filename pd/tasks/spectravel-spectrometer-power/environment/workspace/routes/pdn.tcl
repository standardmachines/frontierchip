# Core power grid for the Caravel user area. The issued template supplies eight
# rails as rings outside the die with short met4 and met5 stubs at its edge. Core
# cells use vccd1 and vssd1. This grid adds their met1 rails and puts met4 and met5
# straps on the stub positions. The other six rails stay as issued.
add_global_connection -net {vccd1} -inst_pattern {.*} -pin_pattern {^VPWR$} -power
add_global_connection -net {vccd1} -inst_pattern {.*} -pin_pattern {^VPB$}
add_global_connection -net {vssd1} -inst_pattern {.*} -pin_pattern {^VGND$} -ground
add_global_connection -net {vssd1} -inst_pattern {.*} -pin_pattern {^VNB$}
global_connect
set_voltage_domain -name {CORE} -power {vccd1} -ground {vssd1}
define_pdn_grid -name {grid} -starts_with POWER -voltage_domains {CORE}
add_pdn_stripe -grid {grid} -layer {met1} -width {0.48} -pitch {5.44} -offset {0} -followpins
add_pdn_stripe -grid {grid} -layer {met4} -width {3.0} -pitch {180.0} -offset {0}
add_pdn_stripe -grid {grid} -layer {met5} -width {3.0} -pitch {180.0} -offset {0}
add_pdn_connect -grid {grid} -layers {met1 met4}
add_pdn_connect -grid {grid} -layers {met4 met5}

# Wire boxes of one net on one layer, as {x0 y0 x1 y1}.
proc supply_boxes {net layer} {
    set boxes {}
    foreach wire [$net getSWires] {
        foreach box [$wire getWires] {
            if {[$box isVia] || [[$box getTechLayer] getName] ne $layer} { continue }
            lappend boxes [list [$box xMin] [$box yMin] [$box xMax] [$box yMax]]
        }
    }
    return $boxes
}

# Record the issued harness before pdngen adds straps.
set harness_wires [dict create]
foreach name {vccd1 vssd1} {
    set net [[ord::get_db_block] findNet $name]
    foreach layer {met4 met5} { dict set harness_wires $name $layer [supply_boxes $net $layer] }
}

# pdngen ends each strap at its last via and keeps clearance to the issued stubs, even
# on the same net. Bridge each stub to the strap on its centerline.
proc join_stubs {name layer} {
    global harness_wires
    set block [ord::get_db_block]
    set net [$block findNet $name]
    set stubs [dict get $harness_wires $name $layer]
    set wire [lindex [$net getSWires] 0]
    set metal [[ord::get_db_tech] findLayer $layer]
    set vertical [expr {$layer eq "met4"}]
    set die [$block getDieArea]
    foreach stub $stubs {
        lassign $stub sx0 sy0 sx1 sy1
        # Ring segments lie wholly outside the die.
        if {$sx1 <= [$die xMin] || $sx0 >= [$die xMax] || $sy1 <= [$die yMin] || $sy0 >= [$die yMax]} {
            continue
        }
        set joined 0
        foreach strap [supply_boxes $net $layer] {
            if {$strap in $stubs} { continue }
            lassign $strap x0 y0 x1 y1
            if {$vertical && $x0 == $sx0 && $x1 == $sx1} {
                set gap [expr {$sy1 < $y0 ? [list $x0 $sy1 $x1 $y0] : [list $x0 $y1 $x1 $sy0]}]
            } elseif {!$vertical && $y0 == $sy0 && $y1 == $sy1} {
                set gap [expr {$sx1 < $x0 ? [list $sx1 $y0 $x0 $y1] : [list $x1 $y0 $sx0 $y1]}]
            } else {
                continue
            }
            odb::dbSBox_create $wire $metal {*}$gap STRIPE
            set joined 1
            break
        }
        if {!$joined} { error "no $layer strap meets the $name stub at $stub" }
    }
}

# Run after pdngen.
proc finish_supply_grid {} {
    foreach name {vccd1 vssd1} {
        foreach layer {met4 met5} { join_stubs $name $layer }
    }
}
