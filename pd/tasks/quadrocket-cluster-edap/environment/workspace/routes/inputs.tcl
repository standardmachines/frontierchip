set seed {collection-seed/seed.odb}
set expected_top {ChipTop}
set libs {cells.lib sram/fakeram45_1024x32.lib sram/fakeram45_512x64.lib sram/fakeram45_64x28.lib sram/fakeram45_64x32.lib}
set setrc {technology/setRC.tcl}
set signal_layers {metal2-metal10}
set clock_layers {metal4-metal10}
set fillers {FILLCELL_X1 FILLCELL_X16 FILLCELL_X2 FILLCELL_X32 FILLCELL_X4 FILLCELL_X8}
set pdn {routes/pdn.tcl}
