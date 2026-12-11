# Join the real horizontal M7 SRAM supply pins to the parent M8/M9 grid.
add_global_connection -net VDD -pin_pattern {^VDD$} -power
add_global_connection -net VSS -pin_pattern {^VSS$} -ground
global_connect
set_voltage_domain -name CORE -power VDD -ground VSS
define_pdn_grid -name core_grid -voltage_domains CORE -pins metal9
add_pdn_stripe -grid core_grid -layer metal1 -width 0.17 -pitch 2.4 -offset 0 -followpins
add_pdn_stripe -grid core_grid -layer metal4 -width 0.48 -pitch 56 -offset 2
add_pdn_stripe -grid core_grid -layer metal9 -width 1.6 -pitch 32 -offset 8
add_pdn_connect -grid core_grid -layers {metal1 metal4}
add_pdn_connect -grid core_grid -layers {metal4 metal9}
define_pdn_grid -name storage_supply -voltage_domains CORE -macro -orient R0 -halo {2.0 2.0 2.0 2.0} -default
add_pdn_stripe -grid storage_supply -layer metal8 -width 1.6 -pitch 16 -offset 3.2
add_pdn_connect -grid storage_supply -layers {metal7 metal8}
add_pdn_connect -grid storage_supply -layers {metal8 metal9}
