set sdc_version 2.0
set_units -time ns -resistance kOhm -capacitance fF -power mW -voltage V -current uA

set clock_cycle 3
set fc_primary_period [expr {[info exists ::env(FC_PRIMARY_PERIOD_PS)] ? $::env(FC_PRIMARY_PERIOD_PS) * 0.001 : 6}]
# I/O budgets keep their share of the 6 ns nominal period at every submitted period.
# Uncertainty and transition limits below stay at their nominal absolute values.
set fc_io_scale [expr {$fc_primary_period / 6.0}]
set io_cycle [expr {$clock_cycle * $fc_io_scale}]
set uncertainty [expr {$clock_cycle*0.02}]
set io_delay 0
set maxFanout 16
set maxTransition [expr {$clock_cycle*0.01}]
set pre_cts_clock_latency_estimate 0.070

create_clock -name clk_i -period $fc_primary_period [get_ports clk_i]
set_clock_uncertainty $uncertainty [all_clocks]
set_max_transition $maxTransition -clock_path [get_clocks clk_i]
set_clock_latency 0.560 [get_clocks clk_i]
#set_propagated_clock [get_clocks clk_i]


# Create virtual clock.
create_clock -name "vclk_i" -period $fc_primary_period
set_clock_uncertainty $uncertainty [get_clocks vclk_i]
set_clock_latency 0.560 [get_clocks vclk_i]
set_max_transition $maxTransition -clock_path [get_clocks vclk_i]

set_input_delay -clock [get_clocks vclk_i] -add_delay -max $io_delay \
  [all_inputs -no_clocks]
set_input_delay -clock [get_clocks vclk_i] -add_delay -min $io_delay \
  [all_inputs -no_clocks]
set_output_delay -clock [get_clocks vclk_i] -add_delay -max $io_delay [all_outputs]
set_output_delay -clock [get_clocks vclk_i] -add_delay -min $io_delay [all_outputs]

set_case_analysis 0 [get_ports scan_enable_i]
set_max_fanout $maxFanout [current_design]


# False path some of the quasi-static signals.
#set_false_path -from tile_id_i

# TCDM Master
set_input_delay [expr {0.85*$io_cycle}] -clock vclk_i \
  [get_ports -filter { name =~ tcdm_master_*req_*_i}]
set_output_delay [expr {0.85*$io_cycle}] -clock vclk_i \
  [get_ports -filter { name =~ tcdm_master_*req_*_o}]

set_input_delay [expr {0.65*$io_cycle}] -clock vclk_i \
  [get_ports -filter {name =~ tcdm_master_*resp_*_i}]
set_output_delay [expr {0.85*$io_cycle}] -clock vclk_i \
  [get_ports -filter {name =~ tcdm_master_*resp_*_o}]

# TCDM Slave
#set_input_delay  [expr {0.65*$clock_cycle}] -clock vclk_i \
#  [get_ports -filter {name =~ tcdm_slave_*req_*_i}]
set_output_delay [expr {0.85*$io_cycle}] -clock vclk_i \
  [get_ports -filter {name =~ tcdm_slave_*req_*_o}]

set_input_delay [expr {0.85*$io_cycle}] -clock vclk_i \
  [get_ports -filter {name =~ tcdm_slave_*resp_*_i}]
set_output_delay [expr {0.85*$io_cycle}] -clock vclk_i \
  [get_ports -filter {name =~ tcdm_slave_*resp_*_o}]

# Refill port
#set_input_delay  [expr {0.50*$clock_cycle}] -clock vclk_i [get_ports -filter  {name =~ refill_*_i}]
#set_output_delay [expr {0.50*$clock_cycle}] -clock vclk_i [get_ports -filter {name =~ refill_*_o}]

# Reset
set_input_delay [expr {0.30*$io_cycle}] -clock vclk_i [get_ports rst_ni]

# Critical range
# Depending on the synthesis tool used, this can be helpful.
#set_critical_range 0.100 [current_design]

# Source-matched registered northeast neighbors at both boundary pins.
set_input_delay -clock vclk_i -max [expr {0.254*$fc_io_scale}] [get_ports {tcdm_slave_bypass_resp_ready_i}]
set_input_delay -clock vclk_i -min [expr {0.252*$fc_io_scale}] [get_ports {tcdm_slave_bypass_resp_ready_i}]
set_output_delay -clock vclk_i -max [expr {0.247*$fc_io_scale}] [get_ports {tcdm_master_bypass_resp_ready_o}]
set_output_delay -clock vclk_i -min [expr {0.052*$fc_io_scale}] [get_ports {tcdm_master_bypass_resp_ready_o}]
set_input_delay -clock vclk_i -max [expr {0.246*$fc_io_scale}] [get_ports {tcdm_master_bypass_resp_valid_i}]
set_input_delay -clock vclk_i -min [expr {0.111*$fc_io_scale}] [get_ports {tcdm_master_bypass_resp_valid_i}]
set_output_delay -clock vclk_i -max [expr {1.571*$fc_io_scale}] [get_ports {tcdm_slave_bypass_resp_valid_o}]
set_output_delay -clock vclk_i -min [expr {0.075*$fc_io_scale}] [get_ports {tcdm_slave_bypass_resp_valid_o}]
