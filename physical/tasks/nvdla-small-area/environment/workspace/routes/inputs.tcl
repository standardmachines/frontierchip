set seed {collection-seed/seed.odb}
set expected_top {NV_nvdla}
set libs {cells.lib memories/RAMDP_128X11_GL_M2_E2.lib memories/RAMDP_128X6_GL_M2_E2.lib memories/RAMDP_16X14_GL_M1_E2.lib memories/RAMDP_16X16_GL_M1_E2.lib memories/RAMDP_16X256_GL_M1_E2.lib memories/RAMDP_16X272_GL_M1_E2.lib memories/RAMDP_16X64_GL_M1_E2.lib memories/RAMDP_16X66_GL_M1_E2.lib memories/RAMDP_256X4_GL_M2_E2.lib memories/RAMDP_256X8_GL_M2_E2.lib memories/RAMDP_60X22_GL_M1_E2.lib memories/RAMDP_80X9_GL_M2_E2.lib memories/RAMDP_8X66_GL_M1_E2.lib memories/RAMPDP_128X18_GL_M2_D2.lib memories/RAMPDP_256X64_GL_M2_D2.lib memories/RAMPDP_80X17_GL_M2_D2.lib}
set setrc {setRC.tcl}
set signal_layers {metal2-metal10}
set clock_layers {metal4-metal10}
set fillers {FILLCELL_X1 FILLCELL_X16 FILLCELL_X2 FILLCELL_X32 FILLCELL_X4 FILLCELL_X8}
set pdn {}
