// Concrete five-link hardening boundary from the generated 4x4 AXI mesh.
module floo_mesh_router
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
  floo_axi_router #(
    .AxiCfg(AxiCfg), .RouteAlgo(XYRouting),
    .NumRoutes(5), .NumInputs(5), .NumOutputs(5),
    .InFifoDepth(2), .OutFifoDepth(2),
    .id_t(id_t), .hdr_t(hdr_t), .floo_req_t(floo_req_t), .floo_rsp_t(floo_rsp_t)
  ) i_router (.id_route_map_i('0), .*);
endmodule
