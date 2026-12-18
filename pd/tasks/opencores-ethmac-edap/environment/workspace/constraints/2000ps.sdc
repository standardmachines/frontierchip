# ASAP7 uses picoseconds. The two independent 25 MHz MII domains stay fixed.
set wb_ps [expr {[info exists ::env(FC_PRIMARY_PERIOD_PS)] ? $::env(FC_PRIMARY_PERIOD_PS) * 1 : 2000}]
create_clock -name wb_clk  -period $wb_ps [get_ports wb_clk_i]
create_clock -name mtx_clk -period 40000 [get_ports mtx_clk_pad_i]
create_clock -name mrx_clk -period 40000 [get_ports mrx_clk_pad_i]
set_clock_groups -asynchronous -group wb_clk -group mtx_clk -group mrx_clk
set_clock_uncertainty 25 [all_clocks]
set_max_fanout 16 [current_design]
set_input_delay  -clock wb_clk [expr {$wb_ps*0.2}] [get_ports {wb_dat_i* wb_adr_i* wb_sel_i* wb_we_i wb_cyc_i wb_stb_i m_wb_dat_i* m_wb_ack_i m_wb_err_i md_pad_i}]
set_output_delay -clock wb_clk [expr {$wb_ps*0.2}] [get_ports {wb_dat_o* wb_ack_o wb_err_o m_wb_adr_o* m_wb_sel_o* m_wb_we_o m_wb_dat_o* m_wb_cyc_o m_wb_stb_o m_wb_cti_o* int_o mdc_pad_o md_pad_o md_padoe_o}]
set_input_delay  -clock mrx_clk 5000 [get_ports {mrxd_pad_i* mrxdv_pad_i mrxerr_pad_i}]
set_output_delay -clock mtx_clk 5000 [get_ports {mtxd_pad_o* mtxen_pad_o mtxerr_pad_o}]
# Carrier sense and collision are MII controls, synchronized internally by the MAC.
set_input_delay  -clock mtx_clk 5000 [get_ports {mcoll_pad_i mcrs_pad_i}]
set_false_path -from [get_ports wb_rst_i]
