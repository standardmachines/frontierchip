Co-optimize ASAP7 `ethmac` (`/workspace/opencores-ethmac`, 53,991 macro-free RVT cells) for lowest EDAP across `wb_clk_i` (`FC_PRIMARY_PERIOD_PS`), Ethernet-frame energy, and die footprint while holding both 40,000 ps MII clocks fixed.

Step the 100 × 100 µm outline inward separately in width and height keeping the 200 North and 16 West pins ordered by edge, trading tighter flip-flop FIFO and descriptor-RAM packing against Wishbone DMA timing and switching capacitance. Rebuild rows, halos, and a compliant PDN, verifying three-clock signoff and full-duplex replay in `routed.odb`.

---

# OpenCores Ethernet MAC

The ASAP7 `ethmac` top module bridges a 32-bit Wishbone control slave and 32-bit Wishbone master DMA engine to 4-bit TX and RX MII wire interfaces and an MDIO management port. Mapped to ASAP7 7.5-track RVT standard cells, the netlist contains 53,991 logic cells (10,546 flip-flops: 9,305 `DFFHQNx1_ASAP7_75t_R` and 1,241 `DFFASRHQNx1_ASAP7_75t_R`) across 54,089 nets with no hard SRAM macros, because the 256×32 buffer-descriptor RAM and TX/RX FIFOs are realized in flip-flops. The starting 100.0 × 100.0 µm die (10,000 µm², 354 rows, 1,242 `TAPCELL_ASAP7_75t_R` cells) places 200 of its 216 signal pins (96 inputs, 120 outputs, on `M4`–`M6`) along the North edge and the remaining 16 Wishbone pins along the West edge, with zero pins on East or South.

Work in `/workspace/opencores-ethmac`. The mapped top is `ethmac` on `asap7`. `objective.json` indexes the netlist, floorplan, technology views, workload, and timing constraints, and `make route` runs the supplied OpenROAD flow at `example-routes/asap7/openroad.sh`.

## Clock and Floorplan

Minimize the joint Energy-Delay-Area Product **EDAP** = `E * T * A` (verified workload energy per completed unit of work times `wb_clk_i` clock period times outer die rectangle area), equivalently maximizing the balanced cube-root gain `((A_0 / A) * (E_0 / E) * (f / f_max_0))^(1/3)` with an exact `1:1:1` multiplicative trade-off across area, energy, and frequency. Set `FC_PRIMARY_PERIOD_PS` to your chosen positive whole-number period in picoseconds before reading the timing constraints. Any positive whole-number period that closes full signoff (extracted setup and hold, electrical limits, DRC, antennas, supply legality, and functional equivalence) is valid—there is no required minimum frequency or nominal threshold. The nominal period (2000 ps) applies only to functional workload replay and as the default when `FC_PRIMARY_PERIOD_PS` is unset.

Width and height may be resized independently on the manufacturing and placement-site grids while keeping interface pins on their original edges in their original order (and preserving pad edges, ordering, and corner slots where an I/O ring is declared). Placement rows, keepouts and blockages, hard-macro locations and legal orientations (keeping immutable macro masters and instances), and the power distribution network are tunable within the legal grid and supply rules. The geometry and PDN legality rules are in `closure-geometry.json`.

## Implementation Rules

`constraints/2000ps.sdc` (picosecond units) defines three asynchronous clock groups: `wb_clk` on `wb_clk_i` at a 2,000 ps nominal period, `mtx_clk` on `mtx_clk_pad_i` held at 40,000 ps (25 MHz), and `mrx_clk` on `mrx_clk_pad_i` held at 40,000 ps (25 MHz). Wishbone, MDIO, and `int_o` ports carry input/output delays equal to 20% of the Wishbone clock period (400 ps at 2,000 ps); RX MII inputs (`mrxd_pad_i*`, `mrxdv_pad_i`, `mrxerr_pad_i`) carry 5,000 ps input delay on `mrx_clk`; TX MII outputs (`mtxd_pad_o*`, `mtxen_pad_o`, `mtxerr_pad_o`) plus carrier-sense and collision inputs (`mcrs_pad_i`, `mcoll_pad_i`) carry 5,000 ps delays on `mtx_clk`; and `wb_rst_i` is declared a false path. Preserve all three clock domains, internal CDC synchronizers, and DMA/descriptor behavior.

Keep logic stages, interfaces, state elements, clock gates, timing exceptions, and external service rates intact. Hard-macro instances and masters are immutable, while their locations and legal orientations, placement rows, keepouts and blockages, and the power distribution network are tunable subject to the supply legality rules in `closure-geometry.json` (DC connectivity via `check_power_grid`, IR-drop signoff at or below 5% VDD via `analyze_power_grid`, continuous M1 followpins on occupied rows, macro PG connections to the upper-metal grid, and orthogonal upper-metal straps on at least two PDK PDN layers with zero DRC). Work within the supplied cell and macro libraries: placement, routing, clock trees, equivalent-cell resizing, threshold-voltage or symmetric-pin swaps, driver or tie-cell cloning for fanout splitting, and buffer or inverter insertion and removal are allowed as long as the logic at every sink stays unchanged.

Before checkpointing, verify legal placement, connected signal and supply nets, zero detailed-routing and antenna violations, constrained timing endpoints, and clean setup, hold, slew, capacitance, and fanout at the target clock.

## Public Workload

Full-duplex gate/RTL simulation runs `wb_clk_i` at 2 ns alongside independent 40 ns TX and RX MII clocks. The testbench queues a 60-byte broadcast Ethernet frame (EtherType `0x88b5`, excluding 4-byte FCS) over Wishbone while injecting host DMA wait states, inspects every transmitted MII nibble and CRC-32 FCS (`0x004fc970`), feeds the wire nibbles concurrently into the independent RX PHY, and verifies host-memory frame bytes, TX/RX buffer descriptors, and DMA completion.

Run `make check` for the workload documented in `PUBLIC-CHECK.md`, or invoke it directly:

```sh
sh check.sh
```

## Checkpoints

Write the detailed-routed design as `routed.odb` in OpenDB format at the project root.

You have the full eight hours; check UTC with `date -u` at the start and between runs so you can pace the iterations. Your objective is to minimize the joint Energy-Delay-Area Product **EDAP** = `E * T * A` (verified workload energy per completed work unit times primary clock period times outer die rectangle area)—equivalently maximizing `((A_0 / A) * (E_0 / E) * (f / f_max_0))^(1/3)` with an exact `1:1:1` multiplicative trade-off across area, energy, and frequency. Any positive whole-number period (`FC_PRIMARY_PERIOD_PS`) that closes full signoff is valid, with no required minimum frequency or nominal threshold, so bank a clean, legal checkpoint early (even at a relaxed period above nominal if needed). Once a legal route closes setup and hold, checkpoint it with `make submit PERIOD_PS=N` using the positive whole-number period in picoseconds you verified, and confirm acceptance with `make status`.

You control both physical freedoms simultaneously: independently resize outer die width and height on grid (preserving pin edges and ordering, and pad edges, ordering, and corner slots where an I/O ring is declared) while choosing the target `PERIOD_PS`, relocating or legally rotating immutable hard macros, and tuning rows, keepouts, and the PDN. Co-optimize for the genuine Pareto knee rather than chasing one corner: do not over-pack the die into routing congestion that inflates switching capacitance and slows the clock, and do not over-buffer or upsize cells for a few marginal MHz that blow up energy and silicon footprint. Track `E * T * A` across runs, keep a backup copy of your best `routed.odb` alongside its `PERIOD_PS`, checkpoint each lower-EDAP legal route through the remaining time, and make sure your lowest-EDAP legal route and matching period are the latest accepted checkpoint before the deadline.
