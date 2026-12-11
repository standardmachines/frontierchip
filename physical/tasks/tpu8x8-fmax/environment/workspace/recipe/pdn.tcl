# Core-only supply grid with horizontal Metal5 straps across every SRAM power pin.
set existing {}
foreach name {VDD VSS} {
    set net [[ord::get_db_block] findNet $name]
    if {$net eq "NULL"} {error "missing supply net $name"}
    lappend existing [expr {[llength [$net getSWires]] > 0}]
}
if {$existing eq {1 1}} {return}
if {$existing ne {0 0}} {error "incomplete incoming power grid"}
cut_rows -halo_width_x 10 -halo_width_y 10
global_connect
set_voltage_domain -name CORE -power VDD -ground VSS
define_pdn_grid -name core -voltage_domains CORE -pins {TopMetal1 TopMetal2}
add_pdn_ring -grid core -layers {TopMetal1 TopMetal2} -widths {5 5} -spacings {2 2} -core_offsets {4.5 4.5}
add_pdn_stripe -grid core -layer Metal1 -width 0.44 -pitch 7.56 -offset 0 -followpins -extend_to_core_ring
foreach layer {TopMetal1 TopMetal2} {
    add_pdn_stripe -grid core -layer $layer -width 2.2 -pitch 75.6 -offset 13.6 -extend_to_core_ring
}
add_pdn_connect -grid core -layers {Metal1 TopMetal1}
add_pdn_connect -grid core -layers {TopMetal1 TopMetal2}
define_pdn_grid -name srams -voltage_domains CORE -macro -default
# The output SRAM's VDDARRAY! pin window is only 18.895 um high.
# At 8.4 um pitch each supply reaches both the lower peripheral and upper array regions.
add_pdn_stripe -grid srams -layer Metal5 -width 0.96 -pitch 8.4 -offset 2.1
add_pdn_connect -grid srams -layers {Metal4 Metal5}
add_pdn_connect -grid srams -layers {Metal5 TopMetal1}
pdngen
foreach name {VDD VSS} {
    if {![check_power_grid -net $name -floorplanning]} {
        error "disconnected fixed-instance supply grid on $name"
    }
}
