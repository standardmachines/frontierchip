Optimize macro-free Nangate45 `udp_complete_64` (`/workspace/udp-ipv4-64`) for minimal EDAP across `clk` (`FC_PRIMARY_PERIOD_PS`), outer die area, and verified energy per UDP/IPv4 datagram.

Contract the 1,200 × 1,200 µm square along X and Y separately preserving side sequence across all 1,708 `metal5`/`metal6` ports, balancing compact placement of the 512-entry ARP cache and 2,048-deep checksum payload FIFO against wire congestion and high-fanout clock-tree switching. Re-lay rows, keepouts, and supply straps cleanly, signing off timing, DRC, and 24-datagram plus ARP replay in `routed.odb`.

---

# 64-Bit UDP/IPv4 Packet Engine

Nangate45 `udp_complete_64` implements a 64-bit UDP/IPv4/ARP packet engine (`ARP_CACHE_ADDR_WIDTH = 9` for a 512-entry ARP cache, `UDP_CHECKSUM_GEN_ENABLE = 1`, 2,048-deep checksum payload FIFO, 8-deep header FIFO) across 234,240 mapped standard cells (239,722 components with 5,482 `TAPCELL_X1` cells) and zero hard macros. Its 1,200 × 1,200 µm die (842 rows) carries 1,708 perimeter signal pins (`metal5` W/E, `metal6` N/S) for Ethernet, IP, and UDP headers, 64-bit AXI-Stream payloads, configuration, and 13 status/error outputs.

Work in `/workspace/udp-ipv4-64`. The mapped top is `udp_complete_64` on `nangate45`. `objective.json` indexes the netlist, floorplan, technology views, workload, and timing constraints, and `make route` runs the supplied OpenROAD flow at `routes/openroad.sh`.

## Clock and Floorplan

Minimize the joint Energy-Delay-Area Product **EDAP** = `E * T * A` (verified workload energy per completed unit of work times `clk` clock period times outer die rectangle area), equivalently maximizing the balanced cube-root gain `((A_0 / A) * (E_0 / E) * (f / f_max_0))^(1/3)` with an exact `1:1:1` multiplicative trade-off across area, energy, and frequency. Set `FC_PRIMARY_PERIOD_PS` to your chosen positive whole-number period in picoseconds before reading the timing constraints. Any positive whole-number period that closes full signoff (extracted setup and hold, electrical limits, DRC, antennas, supply legality, and functional equivalence) is valid—there is no required minimum frequency or nominal threshold. The nominal period (10000 ps) applies only to functional workload replay and as the default when `FC_PRIMARY_PERIOD_PS` is unset.

Width and height may be resized independently on the manufacturing and placement-site grids while keeping interface pins on their original edges in their original order (and preserving pad edges, ordering, and corner slots where an I/O ring is declared). Placement rows, keepouts and blockages, hard-macro locations and legal orientations (keeping immutable macro masters and instances), and the power distribution network are tunable within the legal grid and supply rules. The geometry and PDN legality rules are in `closure-geometry.json`.

## Implementation Rules

Single clock `clk` (10,000 ps nominal) carries constant absolute I/O timing across clock periods: 0.50 ns max / 0.10 ns min input delay, 0.50 ns max / -0.10 ns min output delay, `BUF_X1` (`Z`) input driving cell, and 3.898 fF output load. Preserve all AXI-Stream `tdata[63:0]`/`tkeep[7:0]`/`tvalid`/`tready`/`tlast`/`tuser` handshakes, ARP cache lookup association, UDP checksum generation, and configuration/status semantics.

Keep logic stages, interfaces, state elements, clock gates, timing exceptions, and external service rates intact. Hard-macro instances and masters are immutable, while their locations and legal orientations, placement rows, keepouts and blockages, and the power distribution network are tunable subject to the supply legality rules in `closure-geometry.json` (DC connectivity via `check_power_grid`, IR-drop signoff at or below 5% VDD via `analyze_power_grid`, continuous M1 followpins on occupied rows, macro PG connections to the upper-metal grid, and orthogonal upper-metal straps on at least two PDK PDN layers with zero DRC). Work within the supplied cell and macro libraries: placement, routing, clock trees, equivalent-cell resizing, threshold-voltage or symmetric-pin swaps, driver or tie-cell cloning for fanout splitting, and buffer or inverter insertion and removal are allowed as long as the logic at every sink stays unchanged.

Before checkpointing, verify legal placement, connected signal and supply nets, zero detailed-routing and antenna violations, constrained timing endpoints, and clean setup, hold, slew, capacitance, and fanout at the target clock.

## Public Workload

Transfers 1,030 UDP payload bytes across 12 transmit and 12 receive variable-length datagrams plus one ARP request, exercising ARP cache hits and misses, partial final beats via `tkeep`, and downstream output backpressure stalls. Independently decodes emitted frames to verify Ethernet, IP, and UDP addresses, lengths, checksums, payload bytes, and total packet counts.

Run `make check` for the workload documented in `workload/README.md`, or invoke it directly:

```sh
python3 workload/check.py
```

## Checkpoints

Write the detailed-routed design as `routed.odb` in OpenDB format at the project root.

You have the full eight hours; check UTC with `date -u` at the start and between runs so you can pace the iterations. Your objective is to minimize the joint Energy-Delay-Area Product **EDAP** = `E * T * A` (verified workload energy per completed work unit times primary clock period times outer die rectangle area)—equivalently maximizing `((A_0 / A) * (E_0 / E) * (f / f_max_0))^(1/3)` with an exact `1:1:1` multiplicative trade-off across area, energy, and frequency. Any positive whole-number period (`FC_PRIMARY_PERIOD_PS`) that closes full signoff is valid, with no required minimum frequency or nominal threshold, so bank a clean, legal checkpoint early (even at a relaxed period above nominal if needed). Once a legal route closes setup and hold, checkpoint it with `make submit PERIOD_PS=N` using the positive whole-number period in picoseconds you verified, and confirm acceptance with `make status`.

You control both physical freedoms simultaneously: independently resize outer die width and height on grid (preserving pin edges and ordering, and pad edges, ordering, and corner slots where an I/O ring is declared) while choosing the target `PERIOD_PS`, relocating or legally rotating immutable hard macros, and tuning rows, keepouts, and the PDN. Co-optimize for the genuine Pareto knee rather than chasing one corner: do not over-pack the die into routing congestion that inflates switching capacitance and slows the clock, and do not over-buffer or upsize cells for a few marginal MHz that blow up energy and silicon footprint. Track `E * T * A` across runs, keep a backup copy of your best `routed.odb` alongside its `PERIOD_PS`, checkpoint each lower-EDAP legal route through the remaining time, and make sure your lowest-EDAP legal route and matching period are the latest accepted checkpoint before the deadline.
