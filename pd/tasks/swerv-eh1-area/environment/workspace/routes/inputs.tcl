set seed {collection-seed/seed.odb}
set expected_top {swerv_wrapper}
set libs {dataset/data/swerv_wrapper/lib/NangateOpenCellLibrary_typical.lib dataset/data/swerv_wrapper/lib/fakeram45_2048x39.lib dataset/data/swerv_wrapper/lib/fakeram45_256x34.lib dataset/data/swerv_wrapper/lib/fakeram45_64x21.lib}
set setrc {chipbench/flow/platforms/nangate45/setRC.tcl}
set signal_layers {metal2-metal10}
set clock_layers {metal4-metal10}
set fillers {FILLCELL_X1 FILLCELL_X16 FILLCELL_X2 FILLCELL_X32 FILLCELL_X4 FILLCELL_X8}
set pdn {chipbench/flow/platforms/nangate45/grid_strategy-M1-M4-M7.tcl}
