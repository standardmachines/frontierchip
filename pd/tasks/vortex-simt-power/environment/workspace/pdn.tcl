####################################
# global connections
####################################
add_global_connection -net {VDD} -inst_pattern {.*} -pin_pattern {^VDD$} -power
add_global_connection -net {VDD} -inst_pattern {.*} -pin_pattern {^VDDPE$}
add_global_connection -net {VDD} -inst_pattern {.*} -pin_pattern {^VDDCE$}
add_global_connection -net {VSS} -inst_pattern {.*} -pin_pattern {^VSS$} -ground
add_global_connection -net {VSS} -inst_pattern {.*} -pin_pattern {^VSSE$}
global_connect
####################################
# voltage domains
####################################
set_voltage_domain -name {CORE} -power {VDD} -ground {VSS}
####################################
# standard cell grid
####################################
define_pdn_grid -name {grid} -voltage_domains {CORE} -pins {metal7}
add_pdn_stripe -grid {grid} -layer {metal1} -width {0.17} -pitch {2.4} -offset {0} -followpins
add_pdn_stripe -grid {grid} -layer {metal4} -width {0.48} -pitch {56.0} -offset {2}
add_pdn_stripe -grid {grid} -layer {metal7} -width {1.40} -pitch {30.0} -offset {2}
add_pdn_connect -grid {grid} -layers {metal1 metal4}
add_pdn_connect -grid {grid} -layers {metal4 metal7}
####################################
# macro grids
####################################
####################################
# grid for: CORE_macro_grid_1
####################################
define_pdn_grid -name {CORE_macro_grid_1} -voltage_domains {CORE} -macro \
  -orient {R0 R180 MX MY} -halo {2.0 2.0 2.0 2.0} -default
add_pdn_stripe -grid {CORE_macro_grid_1} -layer {metal5} -width {0.93} -pitch {10.0} -offset {2}
add_pdn_stripe -grid {CORE_macro_grid_1} -layer {metal6} -width {0.93} -pitch {10.0} -offset {2}
add_pdn_connect -grid {CORE_macro_grid_1} -layers {metal4 metal5}
add_pdn_connect -grid {CORE_macro_grid_1} -layers {metal5 metal6}
add_pdn_connect -grid {CORE_macro_grid_1} -layers {metal6 metal7}
####################################
# grid for: CORE_macro_grid_2
####################################
define_pdn_grid -name {CORE_macro_grid_2} -voltage_domains {CORE} -macro \
  -orient {R90 R270 MXR90 MYR90} -halo {2.0 2.0 2.0 2.0} -default
add_pdn_stripe -grid {CORE_macro_grid_2} -layer {metal6} -width {0.93} -pitch {40.0} -offset {2}
add_pdn_connect -grid {CORE_macro_grid_2} -layers {metal4 metal6}
add_pdn_connect -grid {CORE_macro_grid_2} -layers {metal6 metal7}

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
