Balance die area, workload energy, and `clk` period (`FC_PRIMARY_PERIOD_PS`) on macro-free Nangate45 `ecc_top` (`/workspace/caliptra-p384`) to minimize EDAP per P-384 operation.

Shrink the 1,165.85 × 1,165.85 µm square independently in X and Y while preserving side order across all 1,404 ports, trading `pcr_signing_data` bus congestion and modular multiplier buffering against cell density across the 52k flip-flops. Rebuild rows, halos, and a compliant supply grid before verifying timing, DRC, antennas, and OpenSSL-checked P-384 vectors in `routed.odb`.

---

# Caliptra P-384 Elliptic-Curve Engine

The Nangate45 `ecc_top` block implements Caliptra's NIST P-384 elliptic-curve engine across 445,967 mapped standard cells (52,263 sequential elements, dominated by 52,254 `DFFR_X1` flip-flops) with no hard SRAM macros; internal operand storage, modular arithmetic (`ecc_arith_unit`), micro-op sequencing (`ecc_dsa_ctrl`, `ecc_pm_ctrl`), SHA-512/HMAC-DRBG logic, AHB-Lite registers, and key-vault clients all map to standard cells. The initial floorplan spans 1165.85 × 1165.85 µm (1,359,206.22 µm²) with 817 placement rows, 5,319 `TAPCELL_X1` cells, and 1,404 signal pins (1,298 inputs, 106 outputs): 1,152 `pcr_signing_data` inputs wrap the South (555), West (397), and North (200) edges, while the 32-bit AHB-Lite bus, key-vault read/write channels, `clk`, and `error_intr` sit along East (200 pins) and South (50 non-PCR pins, including `notif_intr`), with `reset_n` and `hresp_o` on West.

Work in `/workspace/caliptra-p384`. The mapped top is `ecc_top` on `nangate45`. `objective.json` indexes the netlist, floorplan, technology views, workload, and timing constraints, and `make route` runs the supplied OpenROAD flow at `routes/openroad.sh`.

## Clock and Floorplan

Minimize the joint Energy-Delay-Area Product **EDAP** = `E * T * A` (verified workload energy per completed unit of work times `clk` clock period times outer die rectangle area), equivalently maximizing the balanced cube-root gain `((A_0 / A) * (E_0 / E) * (f / f_max_0))^(1/3)` with an exact `1:1:1` multiplicative trade-off across area, energy, and frequency. Set `FC_PRIMARY_PERIOD_PS` to your chosen positive whole-number period in picoseconds before reading the timing constraints. Any positive whole-number period that closes full signoff (extracted setup and hold, electrical limits, DRC, antennas, supply legality, and functional equivalence) is valid—there is no required minimum frequency or nominal threshold. The nominal period (1751 ps) applies only to functional workload replay and as the default when `FC_PRIMARY_PERIOD_PS` is unset.

Width and height may be resized independently on the manufacturing and placement-site grids while keeping interface pins on their original edges in their original order (and preserving pad edges, ordering, and corner slots where an I/O ring is declared). Placement rows, keepouts and blockages, hard-macro locations and legal orientations (keeping immutable macro masters and instances), and the power distribution network are tunable within the legal grid and supply rules. The geometry and PDN legality rules are in `closure-geometry.json`.

## Implementation Rules

A single `core` clock on `clk` has a 1,751 ps nominal period. `constraints.sdc` applies a 0.030 ns input transition to all inputs, 0 ns input and output delays relative to `core`, and a 1.0 fF load on all outputs. Preserve the key-vault read/write handshakes, AHB-Lite register timing, status visibility, and `notif_intr` / `error_intr` completion signaling. No hard macros are present; placement rows, keepouts, and the power grid are tunable while all 1,404 signal pins honor the declared perimeter edge contract.

Keep logic stages, interfaces, state elements, clock gates, timing exceptions, and external service rates intact. Hard-macro instances and masters are immutable, while their locations and legal orientations, placement rows, keepouts and blockages, and the power distribution network are tunable subject to the supply legality rules in `closure-geometry.json` (DC connectivity via `check_power_grid`, IR-drop signoff at or below 5% VDD via `analyze_power_grid`, continuous M1 followpins on occupied rows, macro PG connections to the upper-metal grid, and orthogonal upper-metal straps on at least two PDK PDN layers with zero DRC). Work within the supplied cell and macro libraries: placement, routing, clock trees, equivalent-cell resizing, threshold-voltage or symmetric-pin swaps, driver or tie-cell cloning for fanout splitting, and buffer or inverter insertion and removal are allowed as long as the logic at every sink stays unchanged.

Before checkpointing, verify legal placement, connected signal and supply nets, zero detailed-routing and antenna violations, constrained timing endpoints, and clean setup, hold, slew, capacitance, and fanout at the target clock.

## Public Workload

The functional simulation drives `ecc_top` over AHB-Lite and the key-vault interface across ten published P-384 vector sets independently cross-checked with OpenSSL. Hardware replay covers two keypair generations, two ECDSA signatures, two valid signature verifications, two corrupted-signature rejections, 24 key-vault transfers, and eight completion interrupts.

Run `make check` for the workload documented in `PUBLIC-CHECK.md`, or invoke it directly:

```sh
python3 workload/check.py
```

## Checkpoints

Write the detailed-routed design as `routed.odb` in OpenDB format at the project root.

You have the full eight hours; check UTC with `date -u` at the start and between runs so you can pace the iterations. Your objective is to minimize the joint Energy-Delay-Area Product **EDAP** = `E * T * A` (verified workload energy per completed work unit times primary clock period times outer die rectangle area)—equivalently maximizing `((A_0 / A) * (E_0 / E) * (f / f_max_0))^(1/3)` with an exact `1:1:1` multiplicative trade-off across area, energy, and frequency. Any positive whole-number period (`FC_PRIMARY_PERIOD_PS`) that closes full signoff is valid, with no required minimum frequency or nominal threshold, so bank a clean, legal checkpoint early (even at a relaxed period above nominal if needed). Once a legal route closes setup and hold, checkpoint it with `make submit PERIOD_PS=N` using the positive whole-number period in picoseconds you verified, and confirm acceptance with `make status`.

You control both physical freedoms simultaneously: independently resize outer die width and height on grid (preserving pin edges and ordering, and pad edges, ordering, and corner slots where an I/O ring is declared) while choosing the target `PERIOD_PS`, relocating or legally rotating immutable hard macros, and tuning rows, keepouts, and the PDN. Co-optimize for the genuine Pareto knee rather than chasing one corner: do not over-pack the die into routing congestion that inflates switching capacitance and slows the clock, and do not over-buffer or upsize cells for a few marginal MHz that blow up energy and silicon footprint. Track `E * T * A` across runs, keep a backup copy of your best `routed.odb` alongside its `PERIOD_PS`, checkpoint each lower-EDAP legal route through the remaining time, and make sure your lowest-EDAP legal route and matching period are the latest accepted checkpoint before the deadline.
