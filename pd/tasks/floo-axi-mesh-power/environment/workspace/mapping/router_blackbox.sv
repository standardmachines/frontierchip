// Concrete five-link hardening boundary from the generated 4x4 AXI mesh.
(* blackbox *) module floo_mesh_router
  import floo_pkg::*;
  import floo_axi_mesh_noc_pkg::*;
(
  input logic clk_i, rst_ni, test_enable_i,
  input id_t id_i,
  input floo_req_t [4:0] floo_req_i,
  input floo_rsp_t [4:0] floo_rsp_i,
  output floo_req_t [4:0] floo_req_o,
  output floo_rsp_t [4:0] floo_rsp_o
);
endmodule
