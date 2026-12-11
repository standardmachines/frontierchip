Seek the EDAP Pareto knee on Nangate45 `floo_axi_mesh_noc` (`/workspace/floo-axi-mesh`), co-optimizing `clk_i` cycle (`FC_PRIMARY_PERIOD_PS`), energy per AXI transfer, and outer die footprint across its 16 macro-free XY routers.

Step the 1,900 × 1,900 µm borders inward on grid keeping edge order intact across all 11,831 `metal5`/`metal6` cluster and HBM ports, keeping router-to-router links compact without choking global wiring or over-driving wide channel buffers. Rework rows, halos, and a legal power grid before signing off timing, DRC, and AXI traffic replay in `routed.odb`.

---

# FlooNoC 4×4 AXI Mesh

The Nangate45 `floo_axi_mesh_noc` hierarchy flattens to 356,980 standard cells across 463,220 nets with zero hard macros, implementing sixteen XY routers (`floo_mesh_router`), sixteen cluster AXI network interfaces, and four west-edge HBM AXI interfaces with separate request and response channels, FIFOs, and reorder buffers. The initial 1900.0 × 1900.0 µm die (3,610,000 µm², 1,349 placement rows, `metal2` through `metal10` routing) carries 11,831 signal pins on `metal5` (5,251) and `metal6` (6,580): 3,290 pins each on North and South (five cluster ports per edge), 2,635 pins on East (four cluster ports plus `clk_i`, `rst_ni`, and `test_enable_i`), and 2,616 pins on West (two cluster ports plus all four HBM interfaces totaling 980 `hbm_axi_out_req_o` and 320 `hbm_axi_out_rsp_i` pins).

Work in `/workspace/floo-axi-mesh`. The mapped top is `floo_axi_mesh_noc` on `nangate45`. `objective.json` indexes the netlist, floorplan, technology views, workload, and timing constraints, and `make route` runs the supplied OpenROAD flow at `routes/openroad.sh`.

## Clock and Floorplan

Minimize the joint Energy-Delay-Area Product **EDAP** = `E * T * A` (verified workload energy per completed unit of work times `clk_i` clock period times outer die rectangle area), equivalently maximizing the balanced cube-root gain `((A_0 / A) * (E_0 / E) * (f / f_max_0))^(1/3)` with an exact `1:1:1` multiplicative trade-off across area, energy, and frequency. Set `FC_PRIMARY_PERIOD_PS` to your chosen positive whole-number period in picoseconds before reading the timing constraints. Any positive whole-number period that closes full signoff (extracted setup and hold, electrical limits, DRC, antennas, supply legality, and functional equivalence) is valid—there is no required minimum frequency or nominal threshold. The nominal period (2000 ps) applies only to functional workload replay and as the default when `FC_PRIMARY_PERIOD_PS` is unset.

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

You have the full eight hours; check UTC with `date -u` at the start and between runs so you can pace the iterations. Your objective is to minimize the joint Energy-Delay-Area Product **EDAP** = `E * T * A` (verified workload energy per completed work unit times primary clock period times outer die rectangle area)—equivalently maximizing `((A_0 / A) * (E_0 / E) * (f / f_max_0))^(1/3)` with an exact `1:1:1` multiplicative trade-off across area, energy, and frequency. Any positive whole-number period (`FC_PRIMARY_PERIOD_PS`) that closes full signoff is valid, with no required minimum frequency or nominal threshold, so bank a clean, legal checkpoint early (even at a relaxed period above nominal if needed). Once a legal route closes setup and hold, checkpoint it with `make submit PERIOD_PS=N` using the positive whole-number period in picoseconds you verified, and confirm acceptance with `make status`.

You control both physical freedoms simultaneously: independently resize outer die width and height on grid (preserving pin edges and ordering, and pad edges, ordering, and corner slots where an I/O ring is declared) while choosing the target `PERIOD_PS`, relocating or legally rotating immutable hard macros, and tuning rows, keepouts, and the PDN. Co-optimize for the genuine Pareto knee rather than chasing one corner: do not over-pack the die into routing congestion that inflates switching capacitance and slows the clock, and do not over-buffer or upsize cells for a few marginal MHz that blow up energy and silicon footprint. Track `E * T * A` across runs, keep a backup copy of your best `routed.odb` alongside its `PERIOD_PS`, checkpoint each lower-EDAP legal route through the remaining time, and make sure your lowest-EDAP legal route and matching period are the latest accepted checkpoint before the deadline.
