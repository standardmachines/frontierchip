(* blackbox *) module floo_mesh_cluster_ni
  import floo_pkg::*;
  import floo_axi_mesh_noc_pkg::*;
(
  input logic clk_i, rst_ni, test_enable_i, sram_cfg_i,
  input logic [cc_pkg::iomsb(RouteCfg.NumRoutes):0] route_table_i,
  input id_t id_i,
  input axi_in_req_t axi_in_req_i,
  output axi_in_rsp_t axi_in_rsp_o,
  output axi_out_req_t axi_out_req_o,
  input axi_out_rsp_t axi_out_rsp_i,
  output floo_req_t floo_req_o,
  output floo_rsp_t floo_rsp_o,
  input floo_req_t floo_req_i,
  input floo_rsp_t floo_rsp_i
);
endmodule

(* blackbox *) module floo_mesh_hbm_ni
  import floo_pkg::*;
  import floo_axi_mesh_noc_pkg::*;
(
  input logic clk_i, rst_ni, test_enable_i, sram_cfg_i,
  input logic [cc_pkg::iomsb(RouteCfg.NumRoutes):0] route_table_i,
  input id_t id_i,
  input axi_in_req_t axi_in_req_i,
  output axi_in_rsp_t axi_in_rsp_o,
  output axi_out_req_t axi_out_req_o,
  input axi_out_rsp_t axi_out_rsp_i,
  output floo_req_t floo_req_o,
  output floo_rsp_t floo_rsp_o,
  input floo_req_t floo_req_i,
  input floo_rsp_t floo_rsp_i
);
endmodule
