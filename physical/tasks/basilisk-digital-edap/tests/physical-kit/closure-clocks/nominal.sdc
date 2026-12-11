# Copyright 2023 ETH Zurich and University of Bologna.
# Solderpad Hardware License, Version 0.51, see LICENSE for details.
# SPDX-License-Identifier: SHL-0.51

# Authors:
# - Paul Scheffler <paulsc@iis.ee.ethz.ch>
# - Jannis Schönleber <janniss@iis.ee.ethz.ch>
# - Philippe Sauter <phsauter@ethz.ch>

# Modified for the FrontierChip digital-core board. Inputs use measured board
# phases and the original JTAG constraints apply at the digital boundary.
# Primary timing for the independently modeled digital-core board.
# Basilisk clock grouping and JTAG I/O constraints are derived from the original
# ETH Zurich/Bologna basilisk.sdc at 560f00f1c14a (SHL-0.51).
# Common time origin is the first rising clk_i. Strobe at core receive port follows actual delayed outgoing CK by 1000 ps.
# Physical implementation model. The returned RWDS uses the behavioral transmit
# tap (833 ps) and the external board delay (1000 ps). Routed signoff requires
# early and late delays on hyper_ck_o and the active delay taps.
set TCK_SYS [expr {[info exists ::env(FC_PRIMARY_PERIOD_PS)] ? $::env(FC_PRIMARY_PERIOD_PS) * 0.001 : 11.0}]
set bs_period_ps [expr {round($TCK_SYS * 1000)}]
# The board starts the system clock low, waits floor(period/2) ps to the first
# rising edge, and holds it high for the rest of the cycle.
set bs_first_rise_ps [expr {$bs_period_ps / 2}]
set bs_high_ps [expr {$bs_period_ps - $bs_first_rise_ps}]
set TCK_JTG 40.0
set TCK_RTC 50.0
set TCK_SLI 44.0
set TCK_SLO [expr {4 * $TCK_SYS}]
set TCK_USB 20.0
set CLK_UNCERTAINTY   0.1
# Independent clocks start low at simulation time zero. Express their phases
# relative to the first rising system edge, as in nominal-11ns.sdc.
proc bs_board_waveform {period_ns first_sys_rise_ps} {
    set period_ps [expr {round($period_ns * 1000)}]
    set rise_ps [expr {($period_ps / 2 - $first_sys_rise_ps) % $period_ps}]
    return [list [expr {$rise_ps * 0.001}] [expr {($rise_ps + $period_ps / 2) * 0.001}]]
}
create_clock -name clk_sys -period $TCK_SYS -waveform [list 0 [expr {$bs_high_ps * 0.001}]] [get_ports {clk_i}]
create_clock -name clk_jtg -period $TCK_JTG -waveform [bs_board_waveform $TCK_JTG $bs_first_rise_ps] [get_ports {jtag_tck_i}]
create_clock -name clk_rtc -period $TCK_RTC -waveform [bs_board_waveform $TCK_RTC $bs_first_rise_ps] [get_ports {rtc_i}]
create_clock -name clk_sli -period $TCK_SLI -waveform [bs_board_waveform $TCK_SLI $bs_first_rise_ps] [get_ports {slink_rcv_clk_i}]
create_clock -name clk_usb -period $TCK_USB -waveform [bs_board_waveform $TCK_USB $bs_first_rise_ps] [get_ports {usb_clk_i}]
set bs_rwds_rise_ps [expr {(833 + 1000) % $bs_period_ps}]
create_clock -name clk_hyp_rwdsi -period $TCK_SYS -waveform [list [expr {$bs_rwds_rise_ps * 0.001}] [expr {($bs_rwds_rise_ps + $bs_high_ps) * 0.001}]] [get_ports {hyper_rwds_i}]
proc one_driver {port} {
    set parents [get_fanin -to $port -startpoints_only -only_cells]
    if {[llength $parents] != 1} {error "ambiguous active forward-clock source"}
    return [lindex $parents 0]
}
set slow [get_pins {_1046609_/Q}]
set sel [get_pins {_1046612_/Q}]
set forward [get_ports slink_rcv_clk_o]
set driver [one_driver $forward]
if {[get_name $driver] ne "_1046608_"} {error "incorrect forwarded hardware register [get_name $driver]"}
if {[llength $slow] != 1} {error "missing slow-clock register output"}
if {[llength $sel] != 1} {error "missing serial DDR select register output"}
create_generated_clock -name clk_gen_slo_drv -edges {1 5 9} -source [get_pins {_1046609_/CLK}] $slow
create_generated_clock -name clk_gen_slo_sel -edges {1 5 9} -source [get_pins {_1046612_/CLK}] $sel
create_generated_clock -name clk_gen_slo -edges {3 7 11} -source [get_pins {_1046608_/CLK}] $forward
set_clock_groups -asynchronous -name primary_async -allow_paths -group {clk_rtc} -group {clk_jtg} -group {clk_sys clk_hyp_rwdsi clk_gen_slo_drv clk_gen_slo_sel clk_gen_slo} -group {clk_sli} -group {clk_usb}
set_clock_uncertainty $CLK_UNCERTAINTY [all_clocks]
set_clock_transition 0.2 [all_clocks]
set_input_delay -min -add_delay -clock clk_jtg -network_latency_included [expr {$TCK_JTG * 0.10}] [get_ports {jtag_tdi_i}]
set_input_delay -min -add_delay -clock clk_jtg -network_latency_included [expr {$TCK_JTG * 0.10}] [get_ports {jtag_tms_i}]
set_input_delay -max -add_delay -clock clk_jtg -network_latency_included [expr {$TCK_JTG * 0.50}] [get_ports {jtag_tdi_i}]
set_input_delay -max -add_delay -clock clk_jtg -network_latency_included [expr {$TCK_JTG * 0.50}] [get_ports {jtag_tms_i}]
set_output_delay -min -add_delay -clock clk_jtg -network_latency_included [expr {$TCK_JTG * 0.10 / 2}] [get_ports {jtag_tdo_o}]
set_output_delay -min -add_delay -clock clk_jtg -network_latency_included [expr {$TCK_JTG * 0.10 / 2}] [get_ports {jtag_tdo_oe_o}]
set_output_delay -max -add_delay -clock clk_jtg -network_latency_included [expr {$TCK_JTG * 0.50 / 2}] [get_ports {jtag_tdo_o}]
set_output_delay -max -add_delay -clock clk_jtg -network_latency_included [expr {$TCK_JTG * 0.50 / 2}] [get_ports {jtag_tdo_oe_o}]
set_max_delay $TCK_JTG -from [get_ports {jtag_trst_ni}]
set_false_path -hold -from [get_ports {jtag_trst_ni}]
set_false_path -setup -rise_from [get_clocks clk_gen_slo_drv] -rise_to [get_clocks clk_gen_slo]
set_false_path -setup -fall_from [get_clocks clk_gen_slo_drv] -fall_to [get_clocks clk_gen_slo]
set_false_path -hold  -rise_from [get_clocks clk_gen_slo_drv] -fall_to [get_clocks clk_gen_slo]
set_false_path -hold  -fall_from [get_clocks clk_gen_slo_drv] -rise_to [get_clocks clk_gen_slo]

# Digital pin constraints translated from the original Basilisk IO/CDC source.

proc bs_ref {ports direction} {
    if {$direction eq "out"} {
        set registers [get_fanin -to $ports -startpoints_only -only_cells]
    } else {
        set registers [get_fanout -from $ports -endpoints_only -only_cells]
    }
    set pins [lsort -command {apply {{a b} {string compare [get_full_name $a] [get_full_name $b]}}} [get_pins -of_objects $registers -filter {name == CLK}]]
    foreach pin $pins {
        set clocks [get_property $pin clocks]
        if {[llength $clocks] == 1 && [get_name [lindex $clocks 0]] eq "clk_sys"} {
            puts "BASILISK retained reference [get_full_name $pin]"
            return $pin
        }
    }
    error "no original peripheral clock leaf drives the requested interface"
}
proc bs_io {how ports clk min max reference {ddr 0}} {
    foreach bound {min max} {
        set cmd [list set_${how}_delay -$bound -add_delay -clock $clk]
        if {$reference eq ""} {
            lappend cmd -network_latency_included
        } else {
            lappend cmd -reference_pin $reference
        }
        {*}$cmd [set $bound] $ports
        if {$ddr} {{*}$cmd -clock_fall [set $bound] $ports}
    }
}
proc bs_multicycle {cycles ports} {
    set_multicycle_path -setup $cycles -to $ports
    set_multicycle_path -hold [expr {$cycles-1}] -to $ports
}
proc bs_require {count collection label} {
    if {[llength $collection] != $count} {error "$label has [llength $collection] physical pins, expected $count"}
    return $collection
}
proc basilisk_port {name direction} {
  set matches [get_ports -quiet [list $name]]
  if {[llength $matches] != 1} {error "ambiguous core port $name"}
  set port [lindex $matches 0]
  if {[get_full_name $port] ne $name || [get_property $port direction] ne $direction} {
    error "incorrect core port $name"
  }
  return $port
}
set bs_reset_boot [list [basilisk_port {boot_mode_i[0]} input] [basilisk_port {boot_mode_i[1]} input] [basilisk_port {rst_ni} input]]
set bs_gpio_output [list [basilisk_port {gpio_en_o[0]} output] [basilisk_port {gpio_en_o[10]} output] [basilisk_port {gpio_en_o[11]} output] [basilisk_port {gpio_en_o[1]} output] [basilisk_port {gpio_en_o[2]} output] [basilisk_port {gpio_en_o[3]} output] [basilisk_port {gpio_en_o[4]} output] [basilisk_port {gpio_en_o[5]} output] [basilisk_port {gpio_en_o[6]} output] [basilisk_port {gpio_en_o[7]} output] [basilisk_port {gpio_en_o[8]} output] [basilisk_port {gpio_en_o[9]} output] [basilisk_port {gpio_o[0]} output] [basilisk_port {gpio_o[10]} output] [basilisk_port {gpio_o[11]} output] [basilisk_port {gpio_o[1]} output] [basilisk_port {gpio_o[2]} output] [basilisk_port {gpio_o[3]} output] [basilisk_port {gpio_o[4]} output] [basilisk_port {gpio_o[5]} output] [basilisk_port {gpio_o[6]} output] [basilisk_port {gpio_o[7]} output] [basilisk_port {gpio_o[8]} output] [basilisk_port {gpio_o[9]} output]]
set bs_gpio_input [list [basilisk_port {gpio_i[0]} input] [basilisk_port {gpio_i[10]} input] [basilisk_port {gpio_i[11]} input] [basilisk_port {gpio_i[1]} input] [basilisk_port {gpio_i[2]} input] [basilisk_port {gpio_i[3]} input] [basilisk_port {gpio_i[4]} input] [basilisk_port {gpio_i[5]} input] [basilisk_port {gpio_i[6]} input] [basilisk_port {gpio_i[7]} input] [basilisk_port {gpio_i[8]} input] [basilisk_port {gpio_i[9]} input]]
set bs_hyper_cs [list [basilisk_port {hyper_cs_no[0]} output] [basilisk_port {hyper_cs_no[1]} output]]
set bs_hyper_data_input [list [basilisk_port {hyper_dq_i[0]} input] [basilisk_port {hyper_dq_i[1]} input] [basilisk_port {hyper_dq_i[2]} input] [basilisk_port {hyper_dq_i[3]} input] [basilisk_port {hyper_dq_i[4]} input] [basilisk_port {hyper_dq_i[5]} input] [basilisk_port {hyper_dq_i[6]} input] [basilisk_port {hyper_dq_i[7]} input]]
set bs_hyper_data_output [list [basilisk_port {hyper_dq_o[0]} output] [basilisk_port {hyper_dq_o[1]} output] [basilisk_port {hyper_dq_o[2]} output] [basilisk_port {hyper_dq_o[3]} output] [basilisk_port {hyper_dq_o[4]} output] [basilisk_port {hyper_dq_o[5]} output] [basilisk_port {hyper_dq_o[6]} output] [basilisk_port {hyper_dq_o[7]} output] [basilisk_port {hyper_rwds_o} output]]
set bs_hyper_enable [list [basilisk_port {hyper_dq_oe_o} output] [basilisk_port {hyper_rwds_oe_o} output]]
set bs_hyper_reset [list [basilisk_port {hyper_reset_no} output]]
set bs_i2c_output [list [basilisk_port {i2c_scl_en_o} output] [basilisk_port {i2c_scl_o} output] [basilisk_port {i2c_sda_en_o} output] [basilisk_port {i2c_sda_o} output]]
set bs_i2c_input [list [basilisk_port {i2c_scl_i} input] [basilisk_port {i2c_sda_i} input]]
set bs_JTAG [list [basilisk_port {jtag_tdi_i} input] [basilisk_port {jtag_tdo_o} output] [basilisk_port {jtag_tdo_oe_o} output] [basilisk_port {jtag_tms_i} input] [basilisk_port {jtag_trst_ni} input]]
set bs_serial_input [list [basilisk_port {slink_i[0]} input] [basilisk_port {slink_i[1]} input] [basilisk_port {slink_i[2]} input] [basilisk_port {slink_i[3]} input]]
set bs_serial_output [list [basilisk_port {slink_o[0]} output] [basilisk_port {slink_o[1]} output] [basilisk_port {slink_o[2]} output] [basilisk_port {slink_o[3]} output]]
set bs_spi_output [list [basilisk_port {spih_csb_en_o[0]} output] [basilisk_port {spih_csb_en_o[1]} output] [basilisk_port {spih_csb_o[0]} output] [basilisk_port {spih_csb_o[1]} output] [basilisk_port {spih_sck_en_o} output] [basilisk_port {spih_sck_o} output] [basilisk_port {spih_sd_en_o[0]} output] [basilisk_port {spih_sd_en_o[1]} output] [basilisk_port {spih_sd_en_o[2]} output] [basilisk_port {spih_sd_en_o[3]} output] [basilisk_port {spih_sd_o[0]} output] [basilisk_port {spih_sd_o[1]} output] [basilisk_port {spih_sd_o[2]} output] [basilisk_port {spih_sd_o[3]} output]]
set bs_spi_input [list [basilisk_port {spih_sd_i[0]} input] [basilisk_port {spih_sd_i[1]} input] [basilisk_port {spih_sd_i[2]} input] [basilisk_port {spih_sd_i[3]} input]]
set bs_uart_input [list [basilisk_port {uart_rx_i} input]]
set bs_uart_output [list [basilisk_port {uart_tx_o} output]]
set bs_vga [list [basilisk_port {vga_blue_o[0]} output] [basilisk_port {vga_blue_o[1]} output] [basilisk_port {vga_green_o[0]} output] [basilisk_port {vga_green_o[1]} output] [basilisk_port {vga_green_o[2]} output] [basilisk_port {vga_hsync_o} output] [basilisk_port {vga_red_o[0]} output] [basilisk_port {vga_red_o[1]} output] [basilisk_port {vga_red_o[2]} output] [basilisk_port {vga_vsync_o} output]]
set bs_cross [bs_require 268 [get_pins {_1046629_/Q _1046630_/Q _1046631_/Q _1046632_/Q _1046633_/Q _1046634_/Q _1046635_/Q _1046636_/Q _1046637_/Q _1046638_/Q _1046639_/Q _1046640_/Q _1046641_/Q _1046642_/Q _1046643_/Q _1046644_/Q _1046871_/Q _1046872_/Q _1046873_/Q _1046874_/Q _1046875_/Q _1046876_/Q _1046877_/Q _1046878_/Q _1046880_/Q _1046881_/Q _1046882_/Q _1046883_/Q _1046884_/Q _1046885_/Q _1046886_/Q _1046887_/Q _1046888_/Q _1046889_/Q _1046890_/Q _1046891_/Q _1046892_/Q _1046893_/Q _1046894_/Q _1046895_/Q _1046897_/Q _1046898_/Q _1046899_/Q _1046900_/Q _1046901_/Q _1046902_/Q _1046903_/Q _1046904_/Q _1046905_/Q _1046906_/Q _1046907_/Q _1046908_/Q _1046909_/Q _1046910_/Q _1046911_/Q _1046912_/Q _1046913_/Q _1046914_/Q _1046915_/Q _1046916_/Q _1046917_/Q _1046918_/Q _1046919_/Q _1046920_/Q _1046921_/Q _1046922_/Q _1046923_/Q _1046924_/Q _1046925_/Q _1046926_/Q _1046927_/Q _1046928_/Q _1046929_/Q _1046930_/Q _1046931_/Q _1046932_/Q _1046933_/Q _1046934_/Q _1046935_/Q _1046936_/Q _1046937_/Q _1046938_/Q _1046939_/Q _1046940_/Q _1046941_/Q _1046942_/Q _1046943_/Q _1046944_/Q _1046947_/Q _1046948_/Q _1046949_/Q _1046950_/Q _1046951_/Q _1046952_/Q _1046953_/Q _1046954_/Q _1046955_/Q _1046956_/Q _1046957_/Q _1046958_/Q _1046959_/Q _1046960_/Q _1046961_/Q _1046962_/Q _1046975_/Q _1046976_/Q _1046977_/Q _1046978_/Q _1046979_/Q _1046980_/Q _1046981_/Q _1046982_/Q _1046983_/Q _1046984_/Q _1046985_/Q _1046986_/Q _1046987_/Q _1046988_/Q _1046989_/Q _1046990_/Q _1047241_/Q _1047242_/Q _1047243_/Q _1047244_/Q _1047245_/Q _1047246_/Q _1047247_/Q _1047248_/Q _1047908_/Q _1047909_/Q _1047910_/Q _1047911_/Q _1047912_/Q _1047913_/Q _1047914_/Q _1047915_/Q _1047923_/Q _1047924_/Q _1047925_/Q _1047926_/Q _1047927_/Q _1047928_/Q _1047929_/Q _1047930_/Q _1047964_/Q _1047965_/Q _1047966_/Q _1047967_/Q _1047968_/Q _1047969_/Q _1047970_/Q _1047971_/Q _1048189_/Q _1048190_/Q _1048191_/Q _1048192_/Q _1048193_/Q _1048194_/Q _1048195_/Q _1048196_/Q _1048197_/Q _1048198_/Q _1048199_/Q _1048200_/Q _1048201_/Q _1048202_/Q _1048203_/Q _1048204_/Q _1048205_/Q _1048206_/Q _1048207_/Q _1048208_/Q _1048209_/Q _1048210_/Q _1048211_/Q _1048212_/Q _1048213_/Q _1048214_/Q _1048215_/Q _1048216_/Q _1048217_/Q _1048218_/Q _1048219_/Q _1048220_/Q _1048221_/Q _1048222_/Q _1048223_/Q _1048224_/Q _1048225_/Q _1048226_/Q _1048227_/Q _1048228_/Q _1048229_/Q _1048230_/Q _1048231_/Q _1048232_/Q _1048233_/Q _1048234_/Q _1048235_/Q _1048236_/Q _1048237_/Q _1048238_/Q _1048239_/Q _1048240_/Q _1048241_/Q _1048242_/Q _1048243_/Q _1048244_/Q _1048247_/Q _1048248_/Q _1048249_/Q _1048250_/Q _1048251_/Q _1048252_/Q _1048253_/Q _1048254_/Q _1048255_/Q _1048256_/Q _1048257_/Q _1048258_/Q _1048259_/Q _1048260_/Q _1048261_/Q _1048262_/Q _1048263_/Q _1048264_/Q _1048265_/Q _1048266_/Q _1048267_/Q _1048268_/Q _1048269_/Q _1048270_/Q _1048271_/Q _1048272_/Q _1048273_/Q _1048274_/Q _1048275_/Q _1048276_/Q _1048277_/Q _1048278_/Q _1048280_/Q _1048281_/Q _1048282_/Q _1048283_/Q _1048284_/Q _1048285_/Q _1048286_/Q _1048287_/Q _1048290_/Q _1048291_/Q _1048292_/Q _1048293_/Q _1048294_/Q _1048295_/Q _1048296_/Q _1048297_/Q _1048352_/Q _1048353_/Q _1048354_/Q _1048355_/Q _1048356_/Q _1048357_/Q _1068240_/Q _1068241_/Q _1068242_/Q _1068243_/Q _1068244_/Q _1068245_/Q}] {original serial receive}]
set_max_delay [expr {$TCK_SYS*0.20}] -through $bs_cross -ignore_clock_latency
set_min_delay [expr {-$CLK_UNCERTAINTY}] -through $bs_cross -ignore_clock_latency
set bs_cross [bs_require 35 [get_pins {_1060140_/Q _1060266_/Q _1060281_/Q _1060282_/Q _1060283_/Q _1060284_/Q _1060285_/Q _1060286_/Q _1060287_/Q _1060288_/Q _1060289_/Q _1060290_/Q _1060291_/Q _1060292_/Q _1060293_/Q _1060294_/Q _1060295_/Q _1060296_/Q _1060297_/Q _1060298_/Q _1060299_/Q _1060300_/Q _1060301_/Q _1060302_/Q _1060303_/Q _1060304_/Q _1060305_/Q _1060306_/Q _1060307_/Q _1060308_/Q _1060309_/Q _1060310_/Q _1060311_/Q _1060312_/Q _1060313_/Q}] {original DMI response}]
set_max_delay [expr {$TCK_SYS*0.20}] -through $bs_cross -ignore_clock_latency
set_min_delay [expr {-$CLK_UNCERTAINTY}] -through $bs_cross -ignore_clock_latency
set bs_cross [bs_require 43 [get_pins {_1062283_/Q _1062451_/Q _1062452_/Q _1062453_/Q _1062454_/Q _1062455_/Q _1062456_/Q _1062457_/Q _1062458_/Q _1062459_/Q _1062460_/Q _1062461_/Q _1062462_/Q _1062463_/Q _1062464_/Q _1062465_/Q _1062466_/Q _1062467_/Q _1062468_/Q _1062469_/Q _1062470_/Q _1062471_/Q _1062472_/Q _1062473_/Q _1062474_/Q _1062475_/Q _1062476_/Q _1062477_/Q _1062478_/Q _1062479_/Q _1062480_/Q _1062481_/Q _1062482_/Q _1062483_/Q _1062484_/Q _1062485_/Q _1062486_/Q _1062487_/Q _1062488_/Q _1062489_/Q _1062490_/Q _1062491_/Q _1062492_/Q}] {original DMI request}]
set_max_delay [expr {$TCK_SYS*0.20}] -through $bs_cross -ignore_clock_latency
set_min_delay [expr {-$CLK_UNCERTAINTY}] -through $bs_cross -ignore_clock_latency
set bs_cross [bs_require 16 [get_pins {_1059666_/Q _1059667_/Q _1059975_/Q _1059976_/Q _1061284_/Q _1061285_/Q _1061838_/Q _1061839_/Q _1089067_/Q _1089070_/Q _1089073_/Q _1089076_/Q _1089089_/Q _1089092_/Q _1089095_/Q _1089098_/Q}] {original DMI reset-controller CDC}]
set_max_delay [expr {min($TCK_SYS, $TCK_JTG)}] -through $bs_cross -ignore_clock_latency
set_min_delay [expr {-$CLK_UNCERTAINTY}] -through $bs_cross -ignore_clock_latency
set bs_cross [bs_require 1 [get_pins {_1089388_/D}] {original rtc sync}]
set_max_delay [expr {$TCK_SYS*0.20}] -to $bs_cross -ignore_clock_latency
set_min_delay [expr {-$CLK_UNCERTAINTY}] -to $bs_cross -ignore_clock_latency

set bs_rst_sync [bs_require 1 [get_pins {_1081904_/Q}] {original system reset synchronizer}]
set_max_delay $TCK_SLI -through $bs_rst_sync -to [get_clocks clk_sli] -ignore_clock_latency
set_false_path -hold -through $bs_rst_sync -to [get_clocks clk_sli]

set_max_delay -from clk_sys -to clk_usb [expr {$TCK_USB*0.30}] -ignore_clock_latency
set_min_delay -from clk_sys -to clk_usb [expr {-$CLK_UNCERTAINTY}] -ignore_clock_latency
set_max_delay -from clk_usb -to clk_sys [expr {min($TCK_SYS, $TCK_USB)*0.30}] -ignore_clock_latency
set_min_delay -from clk_usb -to clk_sys [expr {-$CLK_UNCERTAINTY}] -ignore_clock_latency
bs_io input $bs_reset_boot clk_sys [expr {$TCK_SYS*0.10}] [expr {$TCK_SYS*0.50}] ""
set bs_vref [bs_ref [get_ports vga_hsync_o] out]
set bs_sref [bs_ref [get_ports spih_sck_o] out]
set bs_iref [bs_ref [get_ports i2c_scl_i] in]
set bs_uref [bs_ref [get_ports uart_tx_o] out]
set bs_gref [bs_ref [basilisk_port {gpio_o[0]} output] out]
bs_multicycle 2 $bs_vga
bs_multicycle 2 $bs_spi_output
bs_io output $bs_vga clk_sys [expr {$TCK_SYS*2*0.10}] [expr {$TCK_SYS*2*0.35}] $bs_vref
foreach io {input output} {
    bs_io $io [set bs_spi_$io] clk_sys [expr {$TCK_SYS*2*0.10}] [expr {$TCK_SYS*2*0.35}] $bs_sref
    foreach {iface ref} [list i2c $bs_iref uart $bs_uref gpio $bs_gref] {
        bs_io $io [set bs_${iface}_$io] clk_sys [expr {$TCK_SYS*0.10}] [expr {$TCK_SYS*0.35}] $ref
    }
}
# The chip pad inverts active-high output enable before its OEN pin.
foreach n {sda scl} {
    set en [basilisk_port i2c_${n}_en_o output]
    set dn [basilisk_port i2c_${n}_o output]
    set_data_check -rise_from $en -to $dn -clock clk_sys -setup [expr {$TCK_SYS*0.10}]
    set_data_check -fall_from $en -to $dn -clock clk_sys -hold [expr {$TCK_SYS*0.10}]
}
# Original differential pairs share the lower eight GPIOs. There is no pad-internal loop here.
# Preserve original external GPIO-to-asynchronous-USB exception on the actual split inputs.
for {set bit 0} {$bit<8} {incr bit} {
    set_false_path -from [basilisk_port [format {gpio_i[%d]} $bit] input] -to clk_usb
    set_false_path -from clk_usb -through [basilisk_port [format {gpio_o[%d]} $bit] output] -to clk_sys
    set_false_path -from clk_usb -through [basilisk_port [format {gpio_en_o[%d]} $bit] output] -to clk_sys
}
for {set n 0} {$n<4} {incr n} {
    set minus [basilisk_port [format {gpio_o[%d]} [expr {2*$n}]] output]
    set plus [basilisk_port [format {gpio_o[%d]} [expr {2*$n+1}]] output]
    foreach {from to} [list $minus $plus $plus $minus] {
        foreach mode {setup hold} {
            set_data_check -fall_from $from -to $to -clock clk_usb -$mode [expr {-$CLK_UNCERTAINTY-$TCK_USB*0.1}]
        }
    }
}
set bs_skew 0.55
bs_io input $bs_serial_input clk_sli $bs_skew [expr {$TCK_SLI/2-1.5-$bs_skew}] "" 1
bs_io output $bs_serial_output clk_gen_slo [expr {-$TCK_SLO/4+$bs_skew}] [expr {$TCK_SLO/4-$bs_skew}] [get_ports slink_rcv_clk_o] 1
set bs_muxpins [bs_require 4 [get_pins -of_objects [get_fanout -only_cells -from $sel] -filter {name == S}] {physical serial-link DDR mux selects}]
set_sense -type clock -stop_propagation $bs_muxpins
set bs_hck [get_ports hyper_ck_o]
bs_io input $bs_hyper_data_input clk_hyp_rwdsi [expr {-$TCK_SYS/4+$bs_skew}] [expr {$TCK_SYS/4-$bs_skew}] "" 1
bs_io output $bs_hyper_data_output clk_sys [expr {-$TCK_SYS/4+$bs_skew}] [expr {$TCK_SYS/4-$bs_skew}] $bs_hck 1
bs_io output $bs_hyper_enable clk_sys [expr {-3*$TCK_SYS/4+$bs_skew}] [expr {$TCK_SYS/4-$bs_skew}] $bs_hck
bs_io output $bs_hyper_cs clk_sys $bs_skew [expr {$TCK_SYS/2-$bs_skew}] $bs_hck
bs_multicycle 2 $bs_hyper_reset
bs_io output $bs_hyper_reset clk_sys [expr {$TCK_SYS*2*0.10}] [expr {$TCK_SYS*2*0.35}] $bs_hck
# Retain the original clock-tree stop at the eight physical DDR DQ select pins.
# The source's temporary route-repair exceptions are excluded from final STA.
set bs_hmux [bs_require 8 [get_cells -quiet {*gen_ddr_tx_data*.i_ddrmux.i_mux}] {physical HyperBus data DDR muxes}]
set_sense -type clock -stop_propagation [bs_require 8 [get_pins -of_objects $bs_hmux -filter {name == S}] {physical HyperBus mux selects}]
set bs_cks [bs_require 1 [get_cells -quiet {*i_clock_diff_out.i_hyper_ck_gating.i_clkgate}] {HyperBus CK gate}]
set bs_ge [bs_require 1 [get_pins -of_objects $bs_cks -filter {name == GATE}] {source HyperBus CK gate control}]
set bs_csregs [bs_require 2 [get_fanin -to $bs_hyper_cs -startpoints_only -only_cells] {source HyperBus chip select registers}]
set bs_csd [bs_require 2 [get_pins -of_objects $bs_csregs -filter {name == D}] {source HyperBus chip select data}]
foreach {name pins} [list Hyper90degCS $bs_csd Hyper90degClkGate $bs_ge] {
    group_path -name $name -to $pins
    set_multicycle_path -setup 0 -to $pins
    set_multicycle_path -hold 0 -to $pins
}

set_driving_cell -lib_cell sg13g2_buf_1 -pin X -input_transition_rise 0.2 -input_transition_fall 0.2 [basilisk_port {boot_mode_i[0]} input]
set_driving_cell -lib_cell sg13g2_buf_1 -pin X -input_transition_rise 0.2 -input_transition_fall 0.2 [basilisk_port {boot_mode_i[1]} input]
set_driving_cell -lib_cell sg13g2_buf_1 -pin X -input_transition_rise 0.2 -input_transition_fall 0.2 [basilisk_port {clk_i} input]
set_load -pin_load 0.00226339 [basilisk_port {gpio_en_o[0]} output]
set_load -pin_load 0.00226339 [basilisk_port {gpio_en_o[10]} output]
set_load -pin_load 0.00226339 [basilisk_port {gpio_en_o[11]} output]
set_load -pin_load 0.00226339 [basilisk_port {gpio_en_o[1]} output]
set_load -pin_load 0.00226339 [basilisk_port {gpio_en_o[2]} output]
set_load -pin_load 0.00226339 [basilisk_port {gpio_en_o[3]} output]
set_load -pin_load 0.00226339 [basilisk_port {gpio_en_o[4]} output]
set_load -pin_load 0.00226339 [basilisk_port {gpio_en_o[5]} output]
set_load -pin_load 0.00226339 [basilisk_port {gpio_en_o[6]} output]
set_load -pin_load 0.00226339 [basilisk_port {gpio_en_o[7]} output]
set_load -pin_load 0.00226339 [basilisk_port {gpio_en_o[8]} output]
set_load -pin_load 0.00226339 [basilisk_port {gpio_en_o[9]} output]
set_driving_cell -lib_cell sg13g2_buf_1 -pin X -input_transition_rise 0.2 -input_transition_fall 0.2 [basilisk_port {gpio_i[0]} input]
set_driving_cell -lib_cell sg13g2_buf_1 -pin X -input_transition_rise 0.2 -input_transition_fall 0.2 [basilisk_port {gpio_i[10]} input]
set_driving_cell -lib_cell sg13g2_buf_1 -pin X -input_transition_rise 0.2 -input_transition_fall 0.2 [basilisk_port {gpio_i[11]} input]
set_driving_cell -lib_cell sg13g2_buf_1 -pin X -input_transition_rise 0.2 -input_transition_fall 0.2 [basilisk_port {gpio_i[1]} input]
set_driving_cell -lib_cell sg13g2_buf_1 -pin X -input_transition_rise 0.2 -input_transition_fall 0.2 [basilisk_port {gpio_i[2]} input]
set_driving_cell -lib_cell sg13g2_buf_1 -pin X -input_transition_rise 0.2 -input_transition_fall 0.2 [basilisk_port {gpio_i[3]} input]
set_driving_cell -lib_cell sg13g2_buf_1 -pin X -input_transition_rise 0.2 -input_transition_fall 0.2 [basilisk_port {gpio_i[4]} input]
set_driving_cell -lib_cell sg13g2_buf_1 -pin X -input_transition_rise 0.2 -input_transition_fall 0.2 [basilisk_port {gpio_i[5]} input]
set_driving_cell -lib_cell sg13g2_buf_1 -pin X -input_transition_rise 0.2 -input_transition_fall 0.2 [basilisk_port {gpio_i[6]} input]
set_driving_cell -lib_cell sg13g2_buf_1 -pin X -input_transition_rise 0.2 -input_transition_fall 0.2 [basilisk_port {gpio_i[7]} input]
set_driving_cell -lib_cell sg13g2_buf_1 -pin X -input_transition_rise 0.2 -input_transition_fall 0.2 [basilisk_port {gpio_i[8]} input]
set_driving_cell -lib_cell sg13g2_buf_1 -pin X -input_transition_rise 0.2 -input_transition_fall 0.2 [basilisk_port {gpio_i[9]} input]
set_load -pin_load 0.00226339 [basilisk_port {gpio_o[0]} output]
set_load -pin_load 0.00226339 [basilisk_port {gpio_o[10]} output]
set_load -pin_load 0.00226339 [basilisk_port {gpio_o[11]} output]
set_load -pin_load 0.00226339 [basilisk_port {gpio_o[1]} output]
set_load -pin_load 0.00226339 [basilisk_port {gpio_o[2]} output]
set_load -pin_load 0.00226339 [basilisk_port {gpio_o[3]} output]
set_load -pin_load 0.00226339 [basilisk_port {gpio_o[4]} output]
set_load -pin_load 0.00226339 [basilisk_port {gpio_o[5]} output]
set_load -pin_load 0.00226339 [basilisk_port {gpio_o[6]} output]
set_load -pin_load 0.00226339 [basilisk_port {gpio_o[7]} output]
set_load -pin_load 0.00226339 [basilisk_port {gpio_o[8]} output]
set_load -pin_load 0.00226339 [basilisk_port {gpio_o[9]} output]
set_load -pin_load 0.00226339 [basilisk_port {hyper_ck_no} output]
set_load -pin_load 0.00226339 [basilisk_port {hyper_ck_o} output]
set_load -pin_load 0.00226339 [basilisk_port {hyper_cs_no[0]} output]
set_load -pin_load 0.00226339 [basilisk_port {hyper_cs_no[1]} output]
set_driving_cell -lib_cell sg13g2_buf_1 -pin X -input_transition_rise 0.2 -input_transition_fall 0.2 [basilisk_port {hyper_dq_i[0]} input]
set_driving_cell -lib_cell sg13g2_buf_1 -pin X -input_transition_rise 0.2 -input_transition_fall 0.2 [basilisk_port {hyper_dq_i[1]} input]
set_driving_cell -lib_cell sg13g2_buf_1 -pin X -input_transition_rise 0.2 -input_transition_fall 0.2 [basilisk_port {hyper_dq_i[2]} input]
set_driving_cell -lib_cell sg13g2_buf_1 -pin X -input_transition_rise 0.2 -input_transition_fall 0.2 [basilisk_port {hyper_dq_i[3]} input]
set_driving_cell -lib_cell sg13g2_buf_1 -pin X -input_transition_rise 0.2 -input_transition_fall 0.2 [basilisk_port {hyper_dq_i[4]} input]
set_driving_cell -lib_cell sg13g2_buf_1 -pin X -input_transition_rise 0.2 -input_transition_fall 0.2 [basilisk_port {hyper_dq_i[5]} input]
set_driving_cell -lib_cell sg13g2_buf_1 -pin X -input_transition_rise 0.2 -input_transition_fall 0.2 [basilisk_port {hyper_dq_i[6]} input]
set_driving_cell -lib_cell sg13g2_buf_1 -pin X -input_transition_rise 0.2 -input_transition_fall 0.2 [basilisk_port {hyper_dq_i[7]} input]
set_load -pin_load 0.00226339 [basilisk_port {hyper_dq_o[0]} output]
set_load -pin_load 0.00226339 [basilisk_port {hyper_dq_o[1]} output]
set_load -pin_load 0.00226339 [basilisk_port {hyper_dq_o[2]} output]
set_load -pin_load 0.00226339 [basilisk_port {hyper_dq_o[3]} output]
set_load -pin_load 0.00226339 [basilisk_port {hyper_dq_o[4]} output]
set_load -pin_load 0.00226339 [basilisk_port {hyper_dq_o[5]} output]
set_load -pin_load 0.00226339 [basilisk_port {hyper_dq_o[6]} output]
set_load -pin_load 0.00226339 [basilisk_port {hyper_dq_o[7]} output]
set_load -pin_load 0.01810712 [basilisk_port {hyper_dq_oe_o} output]
set_load -pin_load 0.00226339 [basilisk_port {hyper_reset_no} output]
set_driving_cell -lib_cell sg13g2_buf_1 -pin X -input_transition_rise 0.2 -input_transition_fall 0.2 [basilisk_port {hyper_rwds_i} input]
set_load -pin_load 0.00226339 [basilisk_port {hyper_rwds_o} output]
set_load -pin_load 0.00226339 [basilisk_port {hyper_rwds_oe_o} output]
set_load -pin_load 0.00226339 [basilisk_port {i2c_scl_en_o} output]
set_driving_cell -lib_cell sg13g2_buf_1 -pin X -input_transition_rise 0.2 -input_transition_fall 0.2 [basilisk_port {i2c_scl_i} input]
set_load -pin_load 0.00226339 [basilisk_port {i2c_scl_o} output]
set_load -pin_load 0.00226339 [basilisk_port {i2c_sda_en_o} output]
set_driving_cell -lib_cell sg13g2_buf_1 -pin X -input_transition_rise 0.2 -input_transition_fall 0.2 [basilisk_port {i2c_sda_i} input]
set_load -pin_load 0.00226339 [basilisk_port {i2c_sda_o} output]
set_driving_cell -lib_cell sg13g2_buf_1 -pin X -input_transition_rise 0.2 -input_transition_fall 0.2 [basilisk_port {jtag_tck_i} input]
set_driving_cell -lib_cell sg13g2_buf_1 -pin X -input_transition_rise 0.2 -input_transition_fall 0.2 [basilisk_port {jtag_tdi_i} input]
set_load -pin_load 0.00226339 [basilisk_port {jtag_tdo_o} output]
set_load -pin_load 0.00226339 [basilisk_port {jtag_tdo_oe_o} output]
set_driving_cell -lib_cell sg13g2_buf_1 -pin X -input_transition_rise 0.2 -input_transition_fall 0.2 [basilisk_port {jtag_tms_i} input]
set_driving_cell -lib_cell sg13g2_buf_1 -pin X -input_transition_rise 0.2 -input_transition_fall 0.2 [basilisk_port {jtag_trst_ni} input]
set_driving_cell -lib_cell sg13g2_buf_1 -pin X -input_transition_rise 0.2 -input_transition_fall 0.2 [basilisk_port {rst_ni} input]
set_driving_cell -lib_cell sg13g2_buf_1 -pin X -input_transition_rise 0.2 -input_transition_fall 0.2 [basilisk_port {rtc_i} input]
set_driving_cell -lib_cell sg13g2_buf_1 -pin X -input_transition_rise 0.2 -input_transition_fall 0.2 [basilisk_port {slink_i[0]} input]
set_driving_cell -lib_cell sg13g2_buf_1 -pin X -input_transition_rise 0.2 -input_transition_fall 0.2 [basilisk_port {slink_i[1]} input]
set_driving_cell -lib_cell sg13g2_buf_1 -pin X -input_transition_rise 0.2 -input_transition_fall 0.2 [basilisk_port {slink_i[2]} input]
set_driving_cell -lib_cell sg13g2_buf_1 -pin X -input_transition_rise 0.2 -input_transition_fall 0.2 [basilisk_port {slink_i[3]} input]
set_load -pin_load 0.00226339 [basilisk_port {slink_o[0]} output]
set_load -pin_load 0.00226339 [basilisk_port {slink_o[1]} output]
set_load -pin_load 0.00226339 [basilisk_port {slink_o[2]} output]
set_load -pin_load 0.00226339 [basilisk_port {slink_o[3]} output]
set_driving_cell -lib_cell sg13g2_buf_1 -pin X -input_transition_rise 0.2 -input_transition_fall 0.2 [basilisk_port {slink_rcv_clk_i} input]
set_load -pin_load 0.00226339 [basilisk_port {slink_rcv_clk_o} output]
set_load -pin_load 0.00226339 [basilisk_port {spih_csb_en_o[0]} output]
set_load -pin_load 0.00226339 [basilisk_port {spih_csb_en_o[1]} output]
set_load -pin_load 0.00226339 [basilisk_port {spih_csb_o[0]} output]
set_load -pin_load 0.00226339 [basilisk_port {spih_csb_o[1]} output]
set_load -pin_load 0.00226339 [basilisk_port {spih_sck_en_o} output]
set_load -pin_load 0.00226339 [basilisk_port {spih_sck_o} output]
set_load -pin_load 0.00226339 [basilisk_port {spih_sd_en_o[0]} output]
set_load -pin_load 0.00226339 [basilisk_port {spih_sd_en_o[1]} output]
set_load -pin_load 0.00226339 [basilisk_port {spih_sd_en_o[2]} output]
set_load -pin_load 0.00226339 [basilisk_port {spih_sd_en_o[3]} output]
set_driving_cell -lib_cell sg13g2_buf_1 -pin X -input_transition_rise 0.2 -input_transition_fall 0.2 [basilisk_port {spih_sd_i[0]} input]
set_driving_cell -lib_cell sg13g2_buf_1 -pin X -input_transition_rise 0.2 -input_transition_fall 0.2 [basilisk_port {spih_sd_i[1]} input]
set_driving_cell -lib_cell sg13g2_buf_1 -pin X -input_transition_rise 0.2 -input_transition_fall 0.2 [basilisk_port {spih_sd_i[2]} input]
set_driving_cell -lib_cell sg13g2_buf_1 -pin X -input_transition_rise 0.2 -input_transition_fall 0.2 [basilisk_port {spih_sd_i[3]} input]
set_load -pin_load 0.00226339 [basilisk_port {spih_sd_o[0]} output]
set_load -pin_load 0.00226339 [basilisk_port {spih_sd_o[1]} output]
set_load -pin_load 0.00226339 [basilisk_port {spih_sd_o[2]} output]
set_load -pin_load 0.00226339 [basilisk_port {spih_sd_o[3]} output]
set_driving_cell -lib_cell sg13g2_buf_1 -pin X -input_transition_rise 0.2 -input_transition_fall 0.2 [basilisk_port {uart_rx_i} input]
set_load -pin_load 0.00226339 [basilisk_port {uart_tx_o} output]
set_driving_cell -lib_cell sg13g2_buf_1 -pin X -input_transition_rise 0.2 -input_transition_fall 0.2 [basilisk_port {usb_clk_i} input]
set_load -pin_load 0.00226339 [basilisk_port {vga_blue_o[0]} output]
set_load -pin_load 0.00226339 [basilisk_port {vga_blue_o[1]} output]
set_load -pin_load 0.00226339 [basilisk_port {vga_green_o[0]} output]
set_load -pin_load 0.00226339 [basilisk_port {vga_green_o[1]} output]
set_load -pin_load 0.00226339 [basilisk_port {vga_green_o[2]} output]
set_load -pin_load 0.00226339 [basilisk_port {vga_hsync_o} output]
set_load -pin_load 0.00226339 [basilisk_port {vga_red_o[0]} output]
set_load -pin_load 0.00226339 [basilisk_port {vga_red_o[1]} output]
set_load -pin_load 0.00226339 [basilisk_port {vga_red_o[2]} output]
set_load -pin_load 0.00226339 [basilisk_port {vga_vsync_o} output]
