Pack Nangate45 `udp_complete_64` in `/workspace/udp-ipv4-64` into the tightest die rectangle that cleanly meets 10,000 ps on `clk`. Starting from 1,200 × 1,200 µm with zero hard macros, contract width and height independently on grid while preserving every edge’s 1,708-pin sequence.

Regenerate standard-cell placement rows, adjust keepouts, and build a signoff-clean power grid sized to the tighter core. Deliver a DRC-clean, antenna-clean, timing-verified `routed.odb` passing all 24 variable-length datagrams and ARP replay.

---

# 64-Bit UDP/IPv4 Packet Engine

Nangate45 `udp_complete_64` implements a 64-bit UDP/IPv4/ARP packet engine (`ARP_CACHE_ADDR_WIDTH = 9` for a 512-entry ARP cache, `UDP_CHECKSUM_GEN_ENABLE = 1`, 2,048-deep checksum payload FIFO, 8-deep header FIFO) across 234,240 mapped standard cells (239,722 components with 5,482 `TAPCELL_X1` cells) and zero hard macros. Its 1,200 × 1,200 µm die (842 rows) carries 1,708 perimeter signal pins (`metal5` W/E, `metal6` N/S) for Ethernet, IP, and UDP headers, 64-bit AXI-Stream payloads, configuration, and 13 status/error outputs.

Work in `/workspace/udp-ipv4-64`. The mapped top is `udp_complete_64` on `nangate45`. `objective.json` indexes the netlist, floorplan, technology views, workload, and timing constraints, and `make route` runs the supplied OpenROAD flow at `routes/openroad.sh`.

## Clock and Floorplan

Close setup and hold on `clk` at 10000 ps. Minimize verified outer die rectangle area.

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

You have the full eight hours; check UTC with `date -u` at the start and between runs so you can pace the iterations. Checkpoint your first clean, legal route with `make submit`, verify acceptance with `make status`, and keep a backup copy of your best `routed.odb`.

Use outer die footprint from each run to choose the next die-resize, macro-placement, PDN, placement, CTS, or routing pass while keeping pin edges and ordering intact, rechecking timing, supply legality, routing, and workload correctness each time. Keep iterating through the remaining time, checkpoint each meaningful win, and make sure your smallest legal route is the latest accepted checkpoint before the deadline.
