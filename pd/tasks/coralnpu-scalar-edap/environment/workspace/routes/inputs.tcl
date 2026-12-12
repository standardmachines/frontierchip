set seed {collection-seed/seed.odb}
set expected_top {CoreMiniAxi}
set libs {memories/Sram_2048x128.lib memories/Sram_512x128.lib technology/AO.lib technology/INVBUF.lib technology/OA.lib technology/SEQ.lib technology/SIMPLE.lib}
set setrc {technology/setRC.tcl}
set signal_layers {M2-M7}
set clock_layers {M4-M7}
set fillers {FILLER_ASAP7_75t_R FILLERxp5_ASAP7_75t_R}
set pdn {}
