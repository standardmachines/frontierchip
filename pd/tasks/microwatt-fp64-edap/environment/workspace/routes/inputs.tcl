set seed {collection-seed/seed.odb}
set expected_top {microwatt}
set libs {technology/cells.lib technology/Microwatt_FP_DFFRFile.lib technology/RAM32_1RW1R.lib technology/RAM512.lib technology/multiply_add_64x64.lib}
set setrc {technology/setRC.tcl}
set signal_layers {met1-met5}
set clock_layers {met3-met5}
set fillers {sky130_fd_sc_hd__fill_1 sky130_fd_sc_hd__fill_2 sky130_fd_sc_hd__fill_4 sky130_fd_sc_hd__fill_8}
set pdn {technology/pdn.tcl}
