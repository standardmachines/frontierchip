set seed {collection-seed/seed.odb}
set expected_top {chip_top}
set libs {pdk/gf180mcu_fd_sc_mcu9t5v0__tt_025C_5v00.lib pdk/gf180mcu_fd_io__tt_025C_5v00.lib pdk/gf180mcu_fd_ip_sram__sram256x8m8wm1__tt_025C_5v00.lib pdk/gf180mcu_fd_ip_sram__sram512x8m8wm1__tt_025C_5v00.lib pdk/gf180mcu_ws_io__tt_025C_5v00.lib}
set setrc {routes/setRC.tcl}
set signal_layers {Metal2-Metal5}
set clock_layers {Metal3-Metal5}
set fillers {gf180mcu_fd_sc_mcu9t5v0__fill_1 gf180mcu_fd_sc_mcu9t5v0__fill_16 gf180mcu_fd_sc_mcu9t5v0__fill_2 gf180mcu_fd_sc_mcu9t5v0__fill_32 gf180mcu_fd_sc_mcu9t5v0__fill_4 gf180mcu_fd_sc_mcu9t5v0__fill_64 gf180mcu_fd_sc_mcu9t5v0__fill_8}
set pdn {routes/pdn.tcl}
set ::env(DESIGN_NAME) {chip_top}
set ::env(CLOCK_UNCERTAINTY_CONSTRAINT) {0.25}
set ::env(CLOCK_TRANSITION_CONSTRAINT) {0.15}
set ::env(TIME_DERATING_CONSTRAINT) {5}
set ::env(OUTPUT_CAP_LOAD) {72.91}
