# The JTAG host drives TCK and the scan pins independently of the GCD core.
set_units -time ns
set core_period_ns [expr {[info exists ::env(FC_PRIMARY_PERIOD_PS)] ? $::env(FC_PRIMARY_PERIOD_PS) * 0.001 : 100}]
create_clock -name core -period $core_period_ns [get_ports clk]
create_clock -name jtag -period 1000 [get_ports {io_in[29]}]
set_input_delay -clock jtag -min 5 [get_ports {io_in[28] io_in[32]}]
set_input_delay -clock jtag -max 100 [get_ports {io_in[28] io_in[32]}]
set_output_delay -clock jtag -min -5 [get_ports {io_out[13]}]
set_output_delay -clock jtag -max 100 [get_ports {io_out[13]}]
