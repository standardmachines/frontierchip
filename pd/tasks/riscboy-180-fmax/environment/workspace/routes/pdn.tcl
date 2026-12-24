make_fake_io_site -name GF_IO_Site -width 0.1 -height 350
make_fake_io_site -name GF_COR_Site -width 355 -height 355
make_io_sites -horizontal_site GF_IO_Site -vertical_site GF_IO_Site -corner_site GF_COR_Site -offset 26
foreach side {NORTH SOUTH EAST WEST} {
    place_io_fill -row IO_$side gf180mcu_fd_io__fill10 gf180mcu_fd_io__fill5 gf180mcu_fd_io__fill1 gf180mcu_fd_io__fillnc
}
remove_io_rows
add_global_connection -net {VDD} -inst_pattern {^IO_FILL_.*} -pin_pattern {^DVDD$}
add_global_connection -net {VSS} -inst_pattern {^IO_FILL_.*} -pin_pattern {^DVSS$}
add_global_connection -net {VDD} -inst_pattern {.*} -pin_pattern {^VDD$} -power
add_global_connection -net {VDD} -inst_pattern {.*} -pin_pattern {^VNW$}
add_global_connection -net {VSS} -inst_pattern {.*} -pin_pattern {^VSS$} -ground
add_global_connection -net {VSS} -inst_pattern {.*} -pin_pattern {^VPW$}
global_connect
set_voltage_domain -name {CORE} -power {VDD} -ground {VSS}
define_pdn_grid -name {grid} -starts_with POWER -voltage_domains {CORE}
add_pdn_ring -grid {grid} -layers {Metal2 Metal3} -widths {25.0 25.0} -spacings {1.0 1.0} -core_offsets {2.0 2.0} -connect_to_pads
add_pdn_stripe -grid {grid} -layer {Metal1} -width {0.60} -pitch {5.04} -offset {0} -followpins -extend_to_core_ring
add_pdn_stripe -grid {grid} -layer {Metal4} -width {5.0} -pitch {75.0} -spacing {1.0} -offset {13.6} -starts_with POWER -extend_to_core_ring
add_pdn_stripe -grid {grid} -layer {Metal5} -width {5.0} -pitch {75.0} -spacing {1.0} -offset {13.6} -starts_with POWER -extend_to_core_ring
add_pdn_connect -grid {grid} -layers {Metal1 Metal4}
add_pdn_connect -grid {grid} -layers {Metal4 Metal5}
add_pdn_connect -grid {grid} -layers {Metal2 Metal5}
add_pdn_connect -grid {grid} -layers {Metal3 Metal4}
add_pdn_connect -grid {grid} -layers {Metal2 Metal3}
define_pdn_grid -name {macro} -macro -default -starts_with POWER -halo {1.0 1.0}
add_pdn_connect -grid {macro} -layers {Metal3 Metal4}
add_pdn_connect -grid {macro} -layers {Metal4 Metal5}


# Run after pdngen. The core grid and the grids of neighbouring macros can all place the same via on
# one strap crossing. Signoff allows two identical vias at one spot but no more, so where there are
# more, this keeps one.
proc remove_repeated_power_vias {} {
    set removed 0
    foreach net [[ord::get_db_block] getNets] {
        if {![$net isSpecial] || [$net getSigType] ni {POWER GROUND}} { continue }
        set placed [dict create]
        foreach wire [$net getSWires] {
            foreach shape [$wire getWires] {
                if {![$shape isVia]} { continue }
                set via [$shape getBlockVia]
                if {$via eq "NULL"} { set via [$shape getTechVia] }
                dict lappend placed [list [$via getName] {*}[$shape getViaXY]] $shape
            }
        }
        dict for {spot shapes} $placed {
            if {[llength $shapes] <= 2} { continue }
            foreach shape [lrange $shapes 1 end] {
                odb::dbSBox_destroy $shape
                incr removed
            }
        }
    }
    puts "Removed $removed repeated power vias."
}
