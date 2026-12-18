add_global_connection -net VDD -inst_pattern {.*} -pin_pattern {^VDD$} -power
add_global_connection -net VSS -inst_pattern {.*} -pin_pattern {^VSS$} -ground
global_connect
set_voltage_domain -name CORE -power VDD -ground VSS
define_pdn_grid -name core -voltage_domains CORE -pins M8
add_pdn_stripe -grid core -layer M1 -width 0.018 -pitch 0.54 -offset 0 -followpins
add_pdn_stripe -grid core -layer M2 -width 0.018 -pitch 0.54 -offset 0 -followpins
add_pdn_stripe -grid core -layer M5 -width 0.120 -spacing 0.072 -pitch 5.4 -offset 0.300
add_pdn_stripe -grid core -layer M6 -width 0.288 -spacing 0.096 -pitch 5.4 -offset 0.513
add_pdn_stripe -grid core -layer M7 -width 0.288 -spacing 0.096 -pitch 5.4 -offset 0.513
add_pdn_stripe -grid core -layer M8 -width 0.4 -spacing 0.16 -pitch 10.8 -offset 0.60
foreach pair {{M1 M2} {M2 M5} {M5 M6} {M6 M7} {M7 M8}} {add_pdn_connect -grid core -layers $pair}
define_pdn_grid -name tcms -voltage_domains CORE -macro -orient R0 -halo {2.16 2.16 2.16 2.16} -default
add_pdn_connect -grid tcms -layers {M7 M8}
pdngen
