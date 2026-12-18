set seed {collection-seed/seed.odb}
set expected_top {gpu_card}
set libs {technology/NangateOpenCellLibrary_typical.lib technology/small_mem.lib}
set setrc {technology/setRC.tcl}
set signal_layers {metal2-metal10}
set clock_layers {metal4-metal10}
set fillers {FILLCELL_X1 FILLCELL_X16 FILLCELL_X2 FILLCELL_X32 FILLCELL_X4 FILLCELL_X8}
set pdn {technology/grid_strategy-M1-M4-M7.tcl}
