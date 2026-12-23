# Digital integration of the FlooNoC parent at the published traffic clock.
set_cmd_units -time ns -capacitance fF
create_clock -name clk -period [expr {[info exists ::env(FC_PRIMARY_PERIOD_PS)] ? $::env(FC_PRIMARY_PERIOD_PS) * 0.001 : 2.0}] [get_ports clk_i]

foreach {bus width} {
    cluster_axi_in_req_i 3984 cluster_axi_out_rsp_i 1280 hbm_axi_out_rsp_i 320
    cluster_axi_in_rsp_o 1344 cluster_axi_out_req_o 3920 hbm_axi_out_req_o 980
} {
    if {[llength [get_ports [format {%s[*]} $bus]]] != $width} {
        error "FlooNoC parent AXI width differs on $bus"
    }
}
set mesh_inputs [get_ports {cluster_axi_in_req_i[*] cluster_axi_out_rsp_i[*] hbm_axi_out_rsp_i[*]}]
set mesh_outputs [all_outputs]
set mesh_reset [get_ports rst_ni]
set mesh_test [get_ports test_enable_i]
if {[llength $mesh_inputs] != 5584 || [llength $mesh_outputs] != 6244 ||
    [llength [all_inputs]] != 5587 || [llength $mesh_reset] != 1 || [llength $mesh_test] != 1} {
    error "FlooNoC parent application ports differ from the generated mesh"
}

# The registered digital peers launch/sample AXI on rising edges. The source
# workload holds functional mode and releases its asynchronous reset on a falling edge.
set_input_delay 0 -clock clk $mesh_inputs
set_output_delay 0 -clock clk $mesh_outputs
set_input_delay 0 -clock clk -clock_fall $mesh_reset
set_case_analysis 0 $mesh_test

set mesh_receiver [get_lib_pins NangateOpenCellLibrary/BUF_X1/A]
if {[llength $mesh_receiver] != 1} {error "missing Nangate BUF_X1 input load"}
set_driving_cell -lib_cell BUF_X1 -pin Z [concat $mesh_inputs $mesh_reset $mesh_test]
set_load [get_property $mesh_receiver capacitance] $mesh_outputs
