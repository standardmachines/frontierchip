Compact FlooNoC's macro-free 4×4 AXI mesh (`floo_axi_mesh_noc`, Nangate45, `/workspace/floo-axi-mesh`) from its 1,900 × 1,900 µm seed with `clk_i` held at 2,000 ps.

Resize width and height independently on grid while maintaining the 11,831 cluster and HBM pins in sequence along their assigned sides. Re-lay legal rows, revise blockages, and build a PDN sized to the denser NoC. Deliver the smallest DRC-clean, antenna-clean, timing-verified `routed.odb` passing uniform, transpose, and hotspot AXI replay.

---

# FlooNoC 4×4 AXI Mesh

The Nangate45 `floo_axi_mesh_noc` hierarchy flattens to 356,980 standard cells across 463,220 nets with zero hard macros, implementing sixteen XY routers (`floo_mesh_router`), sixteen cluster AXI network interfaces, and four west-edge HBM AXI interfaces with separate request and response channels, FIFOs, and reorder buffers. The initial 1900.0 × 1900.0 µm die (3,610,000 µm², 1,349 placement rows, `metal2` through `metal10` routing) carries 11,831 signal pins on `metal5` (5,251) and `metal6` (6,580): 3,290 pins each on North and South (five cluster ports per edge), 2,635 pins on East (four cluster ports plus `clk_i`, `rst_ni`, and `test_enable_i`), and 2,616 pins on West (two cluster ports plus all four HBM interfaces totaling 980 `hbm_axi_out_req_o` and 320 `hbm_axi_out_rsp_i` pins).

Work in `/workspace/floo-axi-mesh`. The mapped top is `floo_axi_mesh_noc` on `nangate45`. `objective.json` indexes the netlist, floorplan, technology views, workload, and timing constraints, and `make route` runs the supplied OpenROAD flow at `routes/openroad.sh`.

## Clock and Floorplan

Close setup and hold on `clk_i` at 2000 ps. Minimize verified outer die rectangle area.

Width and height may be resized independently on the manufacturing and placement-site grids while keeping interface pins on their original edges in their original order (and preserving pad edges, ordering, and corner slots where an I/O ring is declared). Placement rows, keepouts and blockages, hard-macro locations and legal orientations (keeping immutable macro masters and instances), and the power distribution network are tunable within the legal grid and supply rules. The geometry and PDN legality rules are in `closure-geometry.json`.

## Implementation Rules

`clk_i` drives the single clock `clk` at a 2,000 ps nominal period in the issued SDC. All 5,584 AXI inputs and 6,244 AXI outputs carry 0 ns rising-edge input/output delays relative to `clk`; `rst_ni` has a 0 ns falling-edge input delay (`-clock_fall`); and `test_enable_i` is held at `0` via `set_case_analysis`. All non-clock inputs are driven by `BUF_X1/Z`, and all 6,244 outputs drive the `NangateOpenCellLibrary/BUF_X1/A` pin capacitance. Preserve XY routing, AXI channel ordering, link register stages, reset behavior, functional test mode, and the 11,831-pin bank edge order.

Keep logic stages, interfaces, state elements, clock gates, timing exceptions, and external service rates intact. Hard-macro instances and masters are immutable, while their locations and legal orientations, placement rows, keepouts and blockages, and the power distribution network are tunable subject to the supply legality rules in `closure-geometry.json` (DC connectivity via `check_power_grid`, IR-drop signoff at or below 5% VDD via `analyze_power_grid`, continuous M1 followpins on occupied rows, macro PG connections to the upper-metal grid, and orthogonal upper-metal straps on at least two PDK PDN layers with zero DRC). Work within the supplied cell and macro libraries: placement, routing, clock trees, equivalent-cell resizing, threshold-voltage or symmetric-pin swaps, driver or tie-cell cloning for fanout splitting, and buffer or inverter insertion and removal are allowed as long as the logic at every sink stays unchanged.

Before checkpointing, verify legal placement, connected signal and supply nets, zero detailed-routing and antenna violations, constrained timing endpoints, and clean setup, hold, slew, capacitance, and fanout at the target clock.

## Public Workload

The traffic harness simulates both the reference RTL and the mapped Nangate45 netlist across three distributions under independent AXI channel stalls: uniform (768 writes and 768 ordered reads from every cluster to its 15 peer clusters and row HBM port), transpose (24 writes and 24 reads), and hotspot (30 writes and 30 reads), totaling 822 AXI writes and 822 ordered AXI reads. Verification checks addresses, write strobes, payloads, response IDs, and same-ID response ordering.

Run `make check` for the workload documented in `workload/WORKLOAD.md`, or invoke it directly:

```sh
python3 workload/check.py
```

## Checkpoints

Write the detailed-routed design as `routed.odb` in OpenDB format at the project root.

You have the full eight hours; check UTC with `date -u` at the start and between runs so you can pace the iterations. Checkpoint your first clean, legal route with `make submit`, verify acceptance with `make status`, and keep a backup copy of your best `routed.odb`.

Use outer die footprint from each run to choose the next die-resize, macro-placement, PDN, placement, CTS, or routing pass while keeping pin edges and ordering intact, rechecking timing, supply legality, routing, and workload correctness each time. Keep iterating through the remaining time, checkpoint each meaningful win, and make sure your smallest legal route is the latest accepted checkpoint before the deadline.
