# All three independent clock domains have bounded external IO delays. The clk_i
# delays scale with the submitted period; the fixed EDN and OTP clocks keep theirs.
set fc_primary_period [expr {[info exists ::env(FC_PRIMARY_PERIOD_PS)] ? $::env(FC_PRIMARY_PERIOD_PS) * 0.001 : 10}]
create_clock -name clk_i -period $fc_primary_period [get_ports clk_i]
create_clock -name clk_edn_i -period 10 [get_ports clk_edn_i]
create_clock -name clk_otp_i -period 41.666 [get_ports clk_otp_i]
set_clock_groups -asynchronous -group clk_i -group clk_edn_i -group clk_otp_i
foreach {clk io_max io_min in_names out_names} [list \
  clk_i [expr {$fc_primary_period * 0.05}] [expr {$fc_primary_period * 0.01}] {rst_ni tl_i* alert_rx_i* lc_escalate_en_i* lc_rma_req_i* ram_cfg_imem_i* ram_cfg_dmem_i* keymgr_key_i* kmac_data_i*} {tl_o* idle_o* intr_done_o alert_tx_o* lc_rma_ack_o* ram_cfg_rsp_imem_o* ram_cfg_rsp_dmem_o* kmac_data_o*} \
  clk_edn_i 0.50 0.10 {rst_edn_ni edn_rnd_i* edn_urnd_i*} {edn_rnd_o edn_urnd_o} \
  clk_otp_i 0.50 0.10 {rst_otp_ni otbn_otp_key_i*} {otbn_otp_key_o} \
] {
  set_input_delay -clock $clk -max $io_max [get_ports $in_names]
  set_input_delay -clock $clk -min $io_min [get_ports $in_names]
  set_output_delay -clock $clk -max $io_max [get_ports $out_names]
  set_output_delay -clock $clk -min [expr {-$io_min}] [get_ports $out_names]
}
set_driving_cell -lib_cell BUF_X1 -pin Z [all_inputs -no_clocks]
set_load 3.898 [all_outputs]
