set_units -time ns
create_clock -name core -period 100 [get_ports clk]
create_clock -name jtag -period 1000 [get_ports {io_in[29]}]
set_input_delay -clock jtag -min 5 [get_ports {io_in[28] io_in[32]}]
set_input_delay -clock jtag -max 100 [get_ports {io_in[28] io_in[32]}]
set_output_delay -clock jtag -min -5 [get_ports {io_out[13]}]
set_output_delay -clock jtag -max 100 [get_ports {io_out[13]}]
