# Build a JPEG starter from public RTL-derived gates and Nangate45 floorplan views.
read_lef tech.lef
read_lef cells.lef
read_liberty cells.lib
read_verilog mapped.v
link_design jpeg_encoder
read_sdc constraints/1000ps.sdc
initialize_floorplan -utilization $::env(FC_CORE_UTIL) -aspect_ratio 1.0 -core_space 1.0 -site FreePDK45_38x28_10R_NP_162NW_34O
source floorplan/make_tracks.tcl
place_pins -hor_layers metal5 -ver_layers metal6
set ::env(TAP_CELL_NAME) TAPCELL_X1
source floorplan/tapcell.tcl
source floorplan/pdn.tcl
pdngen
set block [ord::get_db_block]
$block setDefUnits [$block getDbUnitsPerMicron]
set bbox [$block getDieArea]
puts "DIE_GEOMETRY [$bbox xMin] [$bbox yMin] [$bbox xMax] [$bbox yMax] [$block getDbUnitsPerMicron]"
write_def -version 5.8 floorplan/initial-$::env(FC_CORE_UTIL).def
write_db floorplan/initial-$::env(FC_CORE_UTIL).odb
