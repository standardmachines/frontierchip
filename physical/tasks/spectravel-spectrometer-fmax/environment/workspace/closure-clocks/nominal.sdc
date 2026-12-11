create_clock -name wb_clk_i -period [expr {[info exists ::env(FC_PRIMARY_PERIOD_PS)] ? $::env(FC_PRIMARY_PERIOD_PS) * 0.001 : 50}] [get_ports wb_clk_i]
