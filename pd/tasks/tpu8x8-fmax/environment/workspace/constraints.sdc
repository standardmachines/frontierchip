set fc_primary_period [expr {[info exists ::env(FC_PRIMARY_PERIOD_PS)] ? $::env(FC_PRIMARY_PERIOD_PS) * 0.001 : 40}]
# I/O delays are 2.5% of the submitted period.
set fc_io_delay [expr {$fc_primary_period * 0.025}]
create_clock -name clk -period $fc_primary_period [get_ports clk]
set_input_delay -clock clk $fc_io_delay [get_ports {srstn tpu_start}]
set_output_delay -clock clk $fc_io_delay [get_ports tpu_done]
