current_design $::env(DESIGN_NAME)
set_units -time ns

###############################################################################
# Clock definitions

set CLK_SYS_MHZ 24
set DCK_MHZ 20

set CLK_SYS_PERIOD   [expr {[info exists ::env(FC_PRIMARY_PERIOD_PS)] ? $::env(FC_PRIMARY_PERIOD_PS) * 0.001 : 41.667}]
set DCK_PERIOD       [expr 1000.0 / $DCK_MHZ]

# System clock: clocks processors, SRAM interface, audio filters + SDM, and
# LCD interface.
create_clock [get_pins i_chip_core.clkroot_sys_u.magic_clkroot_anchor_u/Z] \
    -name clk_sys \
    -period $CLK_SYS_PERIOD

# Debug clock: clocks the debug transport module and one side of its bus CDC.
# Defined at the pad so we can constrain IO against it.
create_clock [get_pins pad_DCK/PAD] \
    -name dck \
    -period $DCK_PERIOD

###############################################################################
# CDC constraints

proc cdc_maxdelay {clk_from clk_to period_to} {
    # Allow two cycles of propagation; really this is putting an upper bound on the skew
    set_max_delay [expr 2.0 * $period_to] -from [get_clocks $clk_from] -to [get_clocks $clk_to]
    # OpenROAD doesn't support set_max_delay -datapath_only!
    # Instead, manually disable hold checks between unrelated clocks:
    set_false_path -hold -from [get_clocks $clk_from] -to [get_clocks $clk_to]
}

# All paths between clk_sys and DCK should be in the APB CDC, or reset
# controls which go into synchronisers in the destination domain. MCP of 2 is
# sufficient.
cdc_maxdelay dck clk_sys $CLK_SYS_PERIOD
cdc_maxdelay clk_sys dck $DCK_PERIOD

# Apply RTL-inserted false path constraints (setup/hold only, still constrain slew)
set riscboy_falsepath_pins [get_pins {
    i_chip_core.apu_u.sync_rst_n_ipc.fp_rst_n_in_u.magic_falsepath_anchor_u/Z
    i_chip_core.apu_u.sync_rst_n_spi.fp_rst_n_in_u.magic_falsepath_anchor_u/Z
    i_chip_core.apu_u.sync_rst_n_sram.fp_rst_n_in_u.magic_falsepath_anchor_u/Z
    i_chip_core.apu_u.sync_rst_n_timer.fp_rst_n_in_u.magic_falsepath_anchor_u/Z
    i_chip_core.fp_fixed_output_enable_u.magic_falsepath_anchor_u/Z
    i_chip_core.fp_ndtmresetreq_u.magic_falsepath_anchor_u/Z
    i_chip_core.gpio_u.loop_g[10].fp_g.fp_io_u[1].magic_falsepath_anchor_u/Z
    i_chip_core.gpio_u.loop_g[10].fp_g.fp_io_u[2].magic_falsepath_anchor_u/Z
    i_chip_core.gpio_u.loop_g[10].fp_g.fp_io_u[3].magic_falsepath_anchor_u/Z
    i_chip_core.gpio_u.loop_g[11].fp_g.fp_io_u[1].magic_falsepath_anchor_u/Z
    i_chip_core.gpio_u.loop_g[11].fp_g.fp_io_u[2].magic_falsepath_anchor_u/Z
    i_chip_core.gpio_u.loop_g[11].fp_g.fp_io_u[3].magic_falsepath_anchor_u/Z
    i_chip_core.gpio_u.loop_g[12].fp_g.fp_io_u[1].magic_falsepath_anchor_u/Z
    i_chip_core.gpio_u.loop_g[12].fp_g.fp_io_u[2].magic_falsepath_anchor_u/Z
    i_chip_core.gpio_u.loop_g[12].fp_g.fp_io_u[3].magic_falsepath_anchor_u/Z
    i_chip_core.gpio_u.loop_g[4].fp_g.fp_io_u[1].magic_falsepath_anchor_u/Z
    i_chip_core.gpio_u.loop_g[4].fp_g.fp_io_u[2].magic_falsepath_anchor_u/Z
    i_chip_core.gpio_u.loop_g[4].fp_g.fp_io_u[3].magic_falsepath_anchor_u/Z
    i_chip_core.gpio_u.loop_g[5].fp_g.fp_io_u[1].magic_falsepath_anchor_u/Z
    i_chip_core.gpio_u.loop_g[5].fp_g.fp_io_u[2].magic_falsepath_anchor_u/Z
    i_chip_core.gpio_u.loop_g[5].fp_g.fp_io_u[3].magic_falsepath_anchor_u/Z
    i_chip_core.gpio_u.loop_g[6].fp_g.fp_io_u[1].magic_falsepath_anchor_u/Z
    i_chip_core.gpio_u.loop_g[6].fp_g.fp_io_u[2].magic_falsepath_anchor_u/Z
    i_chip_core.gpio_u.loop_g[6].fp_g.fp_io_u[3].magic_falsepath_anchor_u/Z
    i_chip_core.gpio_u.loop_g[7].fp_g.fp_io_u[1].magic_falsepath_anchor_u/Z
    i_chip_core.gpio_u.loop_g[7].fp_g.fp_io_u[2].magic_falsepath_anchor_u/Z
    i_chip_core.gpio_u.loop_g[7].fp_g.fp_io_u[3].magic_falsepath_anchor_u/Z
    i_chip_core.gpio_u.loop_g[8].fp_g.fp_io_u[1].magic_falsepath_anchor_u/Z
    i_chip_core.gpio_u.loop_g[8].fp_g.fp_io_u[2].magic_falsepath_anchor_u/Z
    i_chip_core.gpio_u.loop_g[8].fp_g.fp_io_u[3].magic_falsepath_anchor_u/Z
    i_chip_core.gpio_u.loop_g[9].fp_g.fp_io_u[1].magic_falsepath_anchor_u/Z
    i_chip_core.gpio_u.loop_g[9].fp_g.fp_io_u[2].magic_falsepath_anchor_u/Z
    i_chip_core.gpio_u.loop_g[9].fp_g.fp_io_u[3].magic_falsepath_anchor_u/Z
    i_chip_core.padctrl_u.fp_audio_drive_u[0].magic_falsepath_anchor_u/Z
    i_chip_core.padctrl_u.fp_audio_drive_u[1].magic_falsepath_anchor_u/Z
    i_chip_core.padctrl_u.fp_audio_schmitt_u.magic_falsepath_anchor_u/Z
    i_chip_core.padctrl_u.fp_audio_slew_u.magic_falsepath_anchor_u/Z
    i_chip_core.padctrl_u.fp_dio_drive_u[0].magic_falsepath_anchor_u/Z
    i_chip_core.padctrl_u.fp_dio_drive_u[1].magic_falsepath_anchor_u/Z
    i_chip_core.padctrl_u.fp_dio_schmitt_u.magic_falsepath_anchor_u/Z
    i_chip_core.padctrl_u.fp_dio_slew_u.magic_falsepath_anchor_u/Z
    i_chip_core.padctrl_u.fp_gpio_drive_u[0].magic_falsepath_anchor_u/Z
    i_chip_core.padctrl_u.fp_gpio_drive_u[1].magic_falsepath_anchor_u/Z
    i_chip_core.padctrl_u.fp_gpio_pd_u[0].magic_falsepath_anchor_u/Z
    i_chip_core.padctrl_u.fp_gpio_pd_u[10].magic_falsepath_anchor_u/Z
    i_chip_core.padctrl_u.fp_gpio_pd_u[11].magic_falsepath_anchor_u/Z
    i_chip_core.padctrl_u.fp_gpio_pd_u[12].magic_falsepath_anchor_u/Z
    i_chip_core.padctrl_u.fp_gpio_pd_u[1].magic_falsepath_anchor_u/Z
    i_chip_core.padctrl_u.fp_gpio_pd_u[2].magic_falsepath_anchor_u/Z
    i_chip_core.padctrl_u.fp_gpio_pd_u[3].magic_falsepath_anchor_u/Z
    i_chip_core.padctrl_u.fp_gpio_pd_u[4].magic_falsepath_anchor_u/Z
    i_chip_core.padctrl_u.fp_gpio_pd_u[5].magic_falsepath_anchor_u/Z
    i_chip_core.padctrl_u.fp_gpio_pd_u[6].magic_falsepath_anchor_u/Z
    i_chip_core.padctrl_u.fp_gpio_pd_u[7].magic_falsepath_anchor_u/Z
    i_chip_core.padctrl_u.fp_gpio_pd_u[8].magic_falsepath_anchor_u/Z
    i_chip_core.padctrl_u.fp_gpio_pd_u[9].magic_falsepath_anchor_u/Z
    i_chip_core.padctrl_u.fp_gpio_pu_u[0].magic_falsepath_anchor_u/Z
    i_chip_core.padctrl_u.fp_gpio_pu_u[10].magic_falsepath_anchor_u/Z
    i_chip_core.padctrl_u.fp_gpio_pu_u[11].magic_falsepath_anchor_u/Z
    i_chip_core.padctrl_u.fp_gpio_pu_u[12].magic_falsepath_anchor_u/Z
    i_chip_core.padctrl_u.fp_gpio_pu_u[1].magic_falsepath_anchor_u/Z
    i_chip_core.padctrl_u.fp_gpio_pu_u[2].magic_falsepath_anchor_u/Z
    i_chip_core.padctrl_u.fp_gpio_pu_u[3].magic_falsepath_anchor_u/Z
    i_chip_core.padctrl_u.fp_gpio_pu_u[4].magic_falsepath_anchor_u/Z
    i_chip_core.padctrl_u.fp_gpio_pu_u[5].magic_falsepath_anchor_u/Z
    i_chip_core.padctrl_u.fp_gpio_pu_u[6].magic_falsepath_anchor_u/Z
    i_chip_core.padctrl_u.fp_gpio_pu_u[7].magic_falsepath_anchor_u/Z
    i_chip_core.padctrl_u.fp_gpio_pu_u[8].magic_falsepath_anchor_u/Z
    i_chip_core.padctrl_u.fp_gpio_pu_u[9].magic_falsepath_anchor_u/Z
    i_chip_core.padctrl_u.fp_gpio_schmitt_u.magic_falsepath_anchor_u/Z
    i_chip_core.padctrl_u.fp_gpio_slew_u.magic_falsepath_anchor_u/Z
    i_chip_core.padctrl_u.fp_lcd_bl_drive_u[0].magic_falsepath_anchor_u/Z
    i_chip_core.padctrl_u.fp_lcd_bl_drive_u[1].magic_falsepath_anchor_u/Z
    i_chip_core.padctrl_u.fp_lcd_bl_slew_u.magic_falsepath_anchor_u/Z
    i_chip_core.padctrl_u.fp_lcd_clk_drive_u[0].magic_falsepath_anchor_u/Z
    i_chip_core.padctrl_u.fp_lcd_clk_drive_u[1].magic_falsepath_anchor_u/Z
    i_chip_core.padctrl_u.fp_lcd_clk_slew_u.magic_falsepath_anchor_u/Z
    i_chip_core.padctrl_u.fp_lcd_dat_drive_u[0].magic_falsepath_anchor_u/Z
    i_chip_core.padctrl_u.fp_lcd_dat_drive_u[1].magic_falsepath_anchor_u/Z
    i_chip_core.padctrl_u.fp_lcd_dat_schmitt_u.magic_falsepath_anchor_u/Z
    i_chip_core.padctrl_u.fp_lcd_dat_slew_u.magic_falsepath_anchor_u/Z
    i_chip_core.padctrl_u.fp_lcd_dc_drive_u[0].magic_falsepath_anchor_u/Z
    i_chip_core.padctrl_u.fp_lcd_dc_drive_u[1].magic_falsepath_anchor_u/Z
    i_chip_core.padctrl_u.fp_lcd_dc_slew_u.magic_falsepath_anchor_u/Z
    i_chip_core.padctrl_u.fp_sram_a_drive_u[0].magic_falsepath_anchor_u/Z
    i_chip_core.padctrl_u.fp_sram_a_drive_u[1].magic_falsepath_anchor_u/Z
    i_chip_core.padctrl_u.fp_sram_a_slew_u.magic_falsepath_anchor_u/Z
    i_chip_core.padctrl_u.fp_sram_dq_drive_u[0].magic_falsepath_anchor_u/Z
    i_chip_core.padctrl_u.fp_sram_dq_drive_u[1].magic_falsepath_anchor_u/Z
    i_chip_core.padctrl_u.fp_sram_dq_schmitt_u.magic_falsepath_anchor_u/Z
    i_chip_core.padctrl_u.fp_sram_dq_slew_u.magic_falsepath_anchor_u/Z
    i_chip_core.padctrl_u.fp_sram_strobe_drive_u[0].magic_falsepath_anchor_u/Z
    i_chip_core.padctrl_u.fp_sram_strobe_drive_u[1].magic_falsepath_anchor_u/Z
    i_chip_core.padctrl_u.fp_sram_strobe_slew_u.magic_falsepath_anchor_u/Z
    i_chip_core.sync_drst_n_u.fp_rst_n_in_u.magic_falsepath_anchor_u/Z
    i_chip_core.sync_root_rst_n_u.fp_rst_n_in_u.magic_falsepath_anchor_u/Z
    i_chip_core.sync_rst_n_apu.fp_rst_n_in_u.magic_falsepath_anchor_u/Z
    i_chip_core.sync_rst_n_cpu.fp_rst_n_in_u.magic_falsepath_anchor_u/Z
    i_chip_core.sync_rst_n_gpio.fp_rst_n_in_u.magic_falsepath_anchor_u/Z
    i_chip_core.sync_rst_n_padctrl.fp_rst_n_in_u.magic_falsepath_anchor_u/Z
    i_chip_core.sync_rst_n_ppu.fp_rst_n_in_u.magic_falsepath_anchor_u/Z
    i_chip_core.sync_rst_n_sramctrl.fp_rst_n_in_u.magic_falsepath_anchor_u/Z
    i_chip_core.sync_rst_n_sys_dbg.fp_rst_n_in_u.magic_falsepath_anchor_u/Z
    i_chip_core.sync_rst_n_sys_vuart.fp_rst_n_in_u.magic_falsepath_anchor_u/Z
    i_chip_core.sync_rst_n_timer.fp_rst_n_in_u.magic_falsepath_anchor_u/Z
    i_chip_core.uart_u.inst_reset_sync.fp_rst_n_in_u.magic_falsepath_anchor_u/Z
}]
if {[llength $riscboy_falsepath_pins] != 106} {
    error "missing required SDC anchor: falsepath pins has [llength $riscboy_falsepath_pins] physical pins, expected 106"
}
set_false_path -setup -hold -through $riscboy_falsepath_pins

# Bound asynchronous pad-to-synchronizer input anchors with a 2-cycle max delay
# instead of a setup false path so OpenSTA constrains every input synchronizer
# flop (/D) with zero unconstrained endpoints and zero phantom violations.
set riscboy_sync_in_pins [get_pins {
    fp_padin_u[0].magic_falsepath_anchor_u/Z
    fp_padin_u[10].magic_falsepath_anchor_u/Z
    fp_padin_u[11].magic_falsepath_anchor_u/Z
    fp_padin_u[12].magic_falsepath_anchor_u/Z
    fp_padin_u[13].magic_falsepath_anchor_u/Z
    fp_padin_u[14].magic_falsepath_anchor_u/Z
    fp_padin_u[15].magic_falsepath_anchor_u/Z
    fp_padin_u[1].magic_falsepath_anchor_u/Z
    fp_padin_u[2].magic_falsepath_anchor_u/Z
    fp_padin_u[3].magic_falsepath_anchor_u/Z
    fp_padin_u[4].magic_falsepath_anchor_u/Z
    fp_padin_u[5].magic_falsepath_anchor_u/Z
    fp_padin_u[6].magic_falsepath_anchor_u/Z
    fp_padin_u[7].magic_falsepath_anchor_u/Z
    fp_padin_u[8].magic_falsepath_anchor_u/Z
    fp_padin_u[9].magic_falsepath_anchor_u/Z
    i_chip_core.gpio_u.loop_g[10].fp_g.fp_io_u[0].magic_falsepath_anchor_u/Z
    i_chip_core.gpio_u.loop_g[11].fp_g.fp_io_u[0].magic_falsepath_anchor_u/Z
    i_chip_core.gpio_u.loop_g[12].fp_g.fp_io_u[0].magic_falsepath_anchor_u/Z
    i_chip_core.gpio_u.loop_g[4].fp_g.fp_io_u[0].magic_falsepath_anchor_u/Z
    i_chip_core.gpio_u.loop_g[5].fp_g.fp_io_u[0].magic_falsepath_anchor_u/Z
    i_chip_core.gpio_u.loop_g[6].fp_g.fp_io_u[0].magic_falsepath_anchor_u/Z
    i_chip_core.gpio_u.loop_g[7].fp_g.fp_io_u[0].magic_falsepath_anchor_u/Z
    i_chip_core.gpio_u.loop_g[8].fp_g.fp_io_u[0].magic_falsepath_anchor_u/Z
    i_chip_core.gpio_u.loop_g[9].fp_g.fp_io_u[0].magic_falsepath_anchor_u/Z
    i_chip_core.uart_u.fp_rx_u.magic_falsepath_anchor_u/Z
}]
if {[llength $riscboy_sync_in_pins] != 26} {
    error "missing required SDC anchor: sync-in pins has [llength $riscboy_sync_in_pins] physical pins, expected 26"
}
set_max_delay [expr {2.0 * $CLK_SYS_PERIOD}] -through $riscboy_sync_in_pins
set_false_path -hold -through $riscboy_sync_in_pins

# Analyze bidirectional pad output transitions in fast-slew (SL=0), 16 mA drive
# (PDRV0=1, PDRV1=1) mode: the GF180 IO Liberty sets max_transition=1.0 ns on PAD
# while slow-slew mode (SL=1) has a 1.54 ns minimum zero-load rise transition.
set riscboy_pad_slew_pins [get_pins {
    i_chip_core.padctrl_u.fp_audio_slew_u.magic_falsepath_anchor_u/Z
    i_chip_core.padctrl_u.fp_dio_slew_u.magic_falsepath_anchor_u/Z
    i_chip_core.padctrl_u.fp_gpio_slew_u.magic_falsepath_anchor_u/Z
    i_chip_core.padctrl_u.fp_lcd_bl_slew_u.magic_falsepath_anchor_u/Z
    i_chip_core.padctrl_u.fp_lcd_clk_slew_u.magic_falsepath_anchor_u/Z
    i_chip_core.padctrl_u.fp_lcd_dat_slew_u.magic_falsepath_anchor_u/Z
    i_chip_core.padctrl_u.fp_lcd_dc_slew_u.magic_falsepath_anchor_u/Z
    i_chip_core.padctrl_u.fp_sram_a_slew_u.magic_falsepath_anchor_u/Z
    i_chip_core.padctrl_u.fp_sram_dq_slew_u.magic_falsepath_anchor_u/Z
    i_chip_core.padctrl_u.fp_sram_strobe_slew_u.magic_falsepath_anchor_u/Z
}]
if {[llength $riscboy_pad_slew_pins] != 10} {
    error "missing required SDC anchor: padctrl slew pins has [llength $riscboy_pad_slew_pins] physical pins, expected 10"
}
set_case_analysis 0 $riscboy_pad_slew_pins
set riscboy_pad_drive_pins [get_pins {
    i_chip_core.padctrl_u.fp_audio_drive_u[0].magic_falsepath_anchor_u/Z
    i_chip_core.padctrl_u.fp_audio_drive_u[1].magic_falsepath_anchor_u/Z
    i_chip_core.padctrl_u.fp_dio_drive_u[0].magic_falsepath_anchor_u/Z
    i_chip_core.padctrl_u.fp_dio_drive_u[1].magic_falsepath_anchor_u/Z
    i_chip_core.padctrl_u.fp_gpio_drive_u[0].magic_falsepath_anchor_u/Z
    i_chip_core.padctrl_u.fp_gpio_drive_u[1].magic_falsepath_anchor_u/Z
    i_chip_core.padctrl_u.fp_lcd_bl_drive_u[0].magic_falsepath_anchor_u/Z
    i_chip_core.padctrl_u.fp_lcd_bl_drive_u[1].magic_falsepath_anchor_u/Z
    i_chip_core.padctrl_u.fp_lcd_clk_drive_u[0].magic_falsepath_anchor_u/Z
    i_chip_core.padctrl_u.fp_lcd_clk_drive_u[1].magic_falsepath_anchor_u/Z
    i_chip_core.padctrl_u.fp_lcd_dat_drive_u[0].magic_falsepath_anchor_u/Z
    i_chip_core.padctrl_u.fp_lcd_dat_drive_u[1].magic_falsepath_anchor_u/Z
    i_chip_core.padctrl_u.fp_lcd_dc_drive_u[0].magic_falsepath_anchor_u/Z
    i_chip_core.padctrl_u.fp_lcd_dc_drive_u[1].magic_falsepath_anchor_u/Z
    i_chip_core.padctrl_u.fp_sram_a_drive_u[0].magic_falsepath_anchor_u/Z
    i_chip_core.padctrl_u.fp_sram_a_drive_u[1].magic_falsepath_anchor_u/Z
    i_chip_core.padctrl_u.fp_sram_dq_drive_u[0].magic_falsepath_anchor_u/Z
    i_chip_core.padctrl_u.fp_sram_dq_drive_u[1].magic_falsepath_anchor_u/Z
    i_chip_core.padctrl_u.fp_sram_strobe_drive_u[0].magic_falsepath_anchor_u/Z
    i_chip_core.padctrl_u.fp_sram_strobe_drive_u[1].magic_falsepath_anchor_u/Z
}]
if {[llength $riscboy_pad_drive_pins] != 20} {
    error "missing required SDC anchor: padctrl drive pins has [llength $riscboy_pad_drive_pins] physical pins, expected 20"
}
set_case_analysis 1 $riscboy_pad_drive_pins

###############################################################################
# IO constraints (non-SRAM)

set_output_delay     [expr 0.5 * $DCK_PERIOD] [get_ports DIO] -clock [get_clock dck]
set_input_delay -min 0                        [get_ports DIO] -clock [get_clock dck]
set_input_delay -max [expr 0.5 * $DCK_PERIOD] [get_ports DIO] -clock [get_clock dck]

# GPIO: half period I guess? Keeping the round trip to a whole period seems good.
set_output_delay      [expr 0.50 * $CLK_SYS_PERIOD] -clock [get_clock clk_sys] [get_ports {GPIO[*]}]
set_input_delay  -max [expr 0.50 * $CLK_SYS_PERIOD] -clock [get_clock clk_sys] [get_ports {GPIO[*]}]
set_input_delay  -min 0                             -clock [get_clock clk_sys] [get_ports {GPIO[*]}]

# Reasonably tight on audio paths so we get the final flop and buffers fairly
# close to the quiet supply pins. Note this is just the audio path; the GPIO
# controls from clk_sys are false-pathed as they're not really important.
set_output_delay      [expr 0.65 * $CLK_SYS_PERIOD] -clock [get_clock clk_sys] [get_ports {AUDIO}]

# LCD_SCK has the same consideration as SRAM_WEn as it's generated using an
# ICGTN. Other than that just keep the SPI output paths rather tight as a way
# of controlling skew.
set LCD_SPI_OUTDELAY [expr 0.70 * $CLK_SYS_PERIOD]
set_output_delay $LCD_SPI_OUTDELAY -clock [get_clock clk_sys] [get_ports {
    LCD_DAT
    LCD_DC
}]

set_output_delay [expr $LCD_SPI_OUTDELAY - 0.50 * $CLK_SYS_PERIOD] -clock [get_clock clk_sys] [get_ports {
    LCD_CLK
}]

# Backlight PWM: low-frequency, timing unimportant
set_false_path -setup -hold -through [get_ports LCD_BL]

# Bidirectional LCD_DAT[*] and AUDIO pads feed GPIO/UART input synchronizers;
# supply nominal clk_sys input delays matching GPIO[*] so every synchronizer
# endpoint is constrained.
set_input_delay  -max [expr 0.50 * $CLK_SYS_PERIOD] -clock [get_clock clk_sys] [get_ports {LCD_DAT[*] AUDIO}]
set_input_delay  -min 0                             -clock [get_clock clk_sys] [get_ports {LCD_DAT[*] AUDIO}]

# Input-only inout pads (CLK, DCK, RSTn) have tied-off output drivers, and LCD_BL
# is false-pathed; bound their departures so OpenSTA check_setup sees 0 unconstrained endpoints.
set_max_delay [expr {2.0 * $CLK_SYS_PERIOD}] -to [get_ports {CLK DCK RSTn LCD_BL}]

###############################################################################
# SRAM constraints

# Timings for 12 ns (slow grade) R1RP0416DI:
#
#                                                MIN MAX
#     Read cycle time..................... tRC   12  -
#     Address access time................. tAA   -   12
#     Chip select access time............. tACS  -   12
#     Output enable to output valid....... tOE   -   6
#     Byte select to output valid......... tBA   -   6
#     Output hold from address change..... tOH   3   -
#     Chip select to output in low-Z...... tCLZ  3   -
#     Output enable to output in low-Z.... tOLZ  0   -
#     Byte select to output in low-Z...... tBLZ  0   -
#     Chip deselect to output in high-Z... tCHZ  -   6
#     Output disable to output in high-Z.. tOHZ  -   6
#     Byte deselect to output in high-Z... tBHZ  -   6
#
#                                               MIN MAX
#     Write cycle time.................... tWC  12  -
#     Address valid to end of write....... tAW  8   -
#     Chip select to end of write......... tCW  8   -
#     Write pulse width................... tWP  8   -
#     Byte select to end of write......... tBW  8   -
#     Address setup time.................. tAS  0   -
#     Write recovery time................. tWR  0   -
#     Data to write time overlap.......... tDW  6   -
#     Data hold from write time........... tDH  0   -
#     Write disable to output in low-Z.... tOW  3   -
#     Output disable to output in high-Z.. tOHZ -   6

# Pad tRC/tWC so we can use faster RAMs or shorter clk_sys period:
# The budget keeps its 25 ns share of the 41.667 ns nominal period.
set SRAM_A_TO_Q [expr {$CLK_SYS_PERIOD * 25 / 41.667}]

# Put more delay on the Q -> pad paths than on the harder pad -> D paths
# (partly harder because we're timing from the clock origin but oh well):
set SRAM_A_TO_Q_INPUT_FRACTION 0.65

# Put A-to-Q delay roughly in middle of cycle:
set SRAM_OUT_DELAY [expr 0.50 * $CLK_SYS_PERIOD + $SRAM_A_TO_Q * (1 - $SRAM_A_TO_Q_INPUT_FRACTION)]
set SRAM_IN_DELAY  [expr 0.50 * $CLK_SYS_PERIOD + $SRAM_A_TO_Q *      $SRAM_A_TO_Q_INPUT_FRACTION ]

# Recovery time requirement tWR is 0, so WEn deassertion must be no later than
# next rising edge. Add a little padding between WEn deassertion and A
# arrival:
set SRAM_WE_TO_A_MARGIN [expr {$CLK_SYS_PERIOD * 2.5 / 41.667}]

set_output_delay $SRAM_OUT_DELAY -clock [get_clock clk_sys] [get_ports {
    SRAM_A[*]
    SRAM_DQ[*]
    SRAM_OEn
    SRAM_CSn
}]

# The SRAM D data (pad /A) paths launch on a negedge and are aligned to the
# falling edge of WEn, half a cycle after the SRAM_A outputs. Therefore allow
# 1.5 clock periods (I think usually you would use `set_sense` here but
# OpenSTA doesn't support this for datapath). We launch on a negedge because
# we need a little extra time here for some muxing on the write data (which
# may come from the previous cycle's SRAM_Q as byte writes are
# read-modify-write).
#
# The SRAM has two requirements on its D inputs: tDW is a setup on the
# deassertion of WEn and tWR is a hold on the deassertion of WEn. These are
# both on the second edge of WEn so launching the data with the first edge and
# holding stable across the second edge is sufficient to meet them. Note this
# is only for the path through the /A on the pad, not the /OE (which is
# address-aligned and must stay that way to avoid drive contention).
#
# The check point is ahead of the clock by the output delay, so this
# constraint gives +50% slack over the OE path, still taking output delay from
# the previous `set_output_delay` into account:

# set_max_delay [expr $CLK_SYS_PERIOD * 1.5] \
#     -from [get_pins {i_chip_core.sram_phy_u.reg_out_u_sram_dq_out*/Q} ] -to [get_ports {SRAM_DQ*} ]

# OpenSTA: Q iS nOT a VAliD StArT PoInT (this is what you sound like)

set riscboy_sram_dq_pins [get_pins {
    pad_SRAM_DQ[0].u/A
    pad_SRAM_DQ[10].u/A
    pad_SRAM_DQ[11].u/A
    pad_SRAM_DQ[12].u/A
    pad_SRAM_DQ[13].u/A
    pad_SRAM_DQ[14].u/A
    pad_SRAM_DQ[15].u/A
    pad_SRAM_DQ[1].u/A
    pad_SRAM_DQ[2].u/A
    pad_SRAM_DQ[3].u/A
    pad_SRAM_DQ[4].u/A
    pad_SRAM_DQ[5].u/A
    pad_SRAM_DQ[6].u/A
    pad_SRAM_DQ[7].u/A
    pad_SRAM_DQ[8].u/A
    pad_SRAM_DQ[9].u/A
}]
if {[llength $riscboy_sram_dq_pins] != 16} {
    error "missing required SDC anchor: pad_SRAM_DQ/A has [llength $riscboy_sram_dq_pins] physical pins, expected 16"
}
set_max_delay [expr $CLK_SYS_PERIOD * 1.5] \
    -through $riscboy_sram_dq_pins

# Delay on WEn is measured to negedge because it's from an ICGTN. The virtual
# start of its write cycle is still at the posedge (where the A is asserted),
# there's just no transition there. Can't figure out how to explain this to
# OpenSTA (it says the default source edge is posedge but 1. no specified way
# to change it 2. it's clearly timing from negedge) so just add a half-period
# of slack (which is a subtraction of delay).
set_output_delay [expr $SRAM_OUT_DELAY - 0.50 * $CLK_SYS_PERIOD + $SRAM_WE_TO_A_MARGIN] \
    -clock [get_clock clk_sys] [get_ports {SRAM_WEn}]

set_input_delay [expr $SRAM_IN_DELAY] -clock [get_clock clk_sys] [get_ports {
    SRAM_DQ[*]
}]

###############################################################################
# The Machine Spirit is angry. Brother, get the holy oils

puts "(SCANMAP) Adding hold waivers to pseudo-DFFE scan flops:"
set scan_flops [get_cells -hier -filter "ref_name =~ gf180mcu_fd_sc_mcu9t5v0__sdffq_*"]
foreach flop $scan_flops {
    set flop_name [sta::get_full_name $flop]
    set q [sta::get_full_name [get_nets -of_object [get_pins ${flop_name}/Q]]]
    set d [sta::get_full_name [get_nets -of_object [get_pins ${flop_name}/D]]]
    set si [sta::get_full_name [get_nets -of_object [get_pins ${flop_name}/SI]]]
    if {[string equal $q $d]} {
        puts "(SCANMAP) Disabling hold checks -> D for pseudo-DFFE $flop_name (Q = ${q})"
        set_false_path -hold -to [get_pins ${flop_name}/D]
    } elseif {[string equal $q $si]} {
        puts "(SCANMAP) Disabling hold checks -> SI for pseudo-DFFE $flop_name (Q = ${q})"
        set_false_path -hold -to [get_pins ${flop_name}/SI]
    } else {
        puts "(SCANMAP) Skipping scan flop ${flop_name}: D = ${d} SI = ${si} Q = ${q}"
    }
}

###############################################################################
# Cargo-culted from project template :)

# Output load
set cap_load [expr $::env(OUTPUT_CAP_LOAD) / 1000.0]
puts "\[INFO] Setting load to: $cap_load"
set_load $cap_load [all_outputs]

puts "\[INFO] Setting clock uncertainty to: $::env(CLOCK_UNCERTAINTY_CONSTRAINT)"
set_clock_uncertainty $::env(CLOCK_UNCERTAINTY_CONSTRAINT) clk_sys
set_clock_uncertainty $::env(CLOCK_UNCERTAINTY_CONSTRAINT) dck

puts "\[INFO] Setting clock transition to: $::env(CLOCK_TRANSITION_CONSTRAINT)"
set_clock_transition $::env(CLOCK_TRANSITION_CONSTRAINT) clk_sys
set_clock_transition $::env(CLOCK_TRANSITION_CONSTRAINT) dck

puts "\[INFO] Setting timing derate to: $::env(TIME_DERATING_CONSTRAINT)%"
set_timing_derate -early [expr {1.0 - $::env(TIME_DERATING_CONSTRAINT) / 100.0}]
set_timing_derate -late [expr {1.0 + $::env(TIME_DERATING_CONSTRAINT) / 100.0}]

# if { [info exists ::env(OPENLANE_SDC_IDEAL_CLOCKS)] && $::env(OPENLANE_SDC_IDEAL_CLOCKS) } {
#     unset_propagated_clock [all_clocks]
# } else {
#     set_propagated_clock [all_clocks]
# }

# That OPENLANE variable doesn't seem to be set at the times I expect.

# (reset case analysis does get sensible pre-CTS STA, but makes timing worse,
# so removed. It might be useful if there was any gate resizing done prior to
# CTS, but there is not.)

set main_clk_pin [get_pins i_chip_core.clkroot_sys_u.magic_clkroot_anchor_u/Z]
# set rst_pins [get_pins i_chip_core.*sync*flop2/Q]

set clk_pins [get_pins  -of_objects [get_net -of_objects ${main_clk_pin}]]
set clk_loads [llength ${clk_pins}]
puts "clk_sys has ${clk_loads} directly connected pins"

if { [expr $clk_loads > 10] } {
    puts "Setting all clocks to ideal!"
    unset_propagated_clock [all_clocks]
    # puts "Case analysing reset nets:"
    # foreach pin ${rst_pins} {puts [sta::get_full_name ${pin}]}
    # set_case_analysis 1 ${rst_pins}
} else {
    puts "Setting all clocks to non-ideal"
    set_propagated_clock [all_clocks]
    # unset_case_analysis ${rst_pins}
}
