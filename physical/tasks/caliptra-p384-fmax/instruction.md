Take Caliptra's `ecc_top` NIST P-384 engine in `/workspace/caliptra-p384` (Nangate45, standard cells only, no SRAM macros) and minimize the `clk` cycle via integer `FC_PRIMARY_PERIOD_PS`—any clean closure is valid, with 1,751 ps serving strictly as the workload replay rate rather than a floor.

Leave the 1,165.85 × 1,165.85 µm outer frame and every one of its 1,404 boundary pin locations untouched. Inside that canvas, reshape cell rows, adjust blockages, and synthesize a valid PDN to tame routing congestion across the wide `pcr_signing_data` bus and modular multiplier. Land the tightest legal cycle in `routed.odb` that clears P-384 verification.

---

# Caliptra P-384 Elliptic-Curve Engine

The Nangate45 `ecc_top` block implements Caliptra's NIST P-384 elliptic-curve engine across 445,967 mapped standard cells (52,263 sequential elements, dominated by 52,254 `DFFR_X1` flip-flops) with no hard SRAM macros; internal operand storage, modular arithmetic (`ecc_arith_unit`), micro-op sequencing (`ecc_dsa_ctrl`, `ecc_pm_ctrl`), SHA-512/HMAC-DRBG logic, AHB-Lite registers, and key-vault clients all map to standard cells. The initial floorplan spans 1165.85 × 1165.85 µm (1,359,206.22 µm²) with 817 placement rows, 5,319 `TAPCELL_X1` cells, and 1,404 signal pins (1,298 inputs, 106 outputs): 1,152 `pcr_signing_data` inputs wrap the South (555), West (397), and North (200) edges, while the 32-bit AHB-Lite bus, key-vault read/write channels, `clk`, and `error_intr` sit along East (200 pins) and South (50 non-PCR pins, including `notif_intr`), with `reset_n` and `hresp_o` on West.

Work in `/workspace/caliptra-p384`. The mapped top is `ecc_top` on `nangate45`. `objective.json` indexes the netlist, floorplan, technology views, workload, and timing constraints, and `make route` runs the supplied OpenROAD flow at `routes/openroad.sh`.

## Clock and Floorplan

Minimize `FC_PRIMARY_PERIOD_PS` (maximize `clk` frequency) subject to full signoff: clean extracted setup and hold, electrical limits (slew, capacitance, fanout), DRC, antennas, supply legality, and functional equivalence. Set `FC_PRIMARY_PERIOD_PS` to your chosen positive whole-number period in picoseconds before reading the timing constraints. Any positive whole-number period that closes full signoff is valid and scored strictly by achieved frequency—there is no required minimum frequency or nominal threshold. The nominal period (1751 ps) applies only to functional workload replay and as the default when `FC_PRIMARY_PERIOD_PS` is unset.

Keep the die boundary and perimeter interface pin locations exact (and exact I/O ring pad and corner locations where an I/O ring is declared). Placement rows, keepouts and blockages, hard-macro locations and legal orientations (keeping immutable macro masters and instances), and the power distribution network are tunable within the legal grid and supply rules. The geometry and PDN legality rules are in `closure-geometry.json`.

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

You have the full eight hours; check UTC with `date -u` at the start and between runs so you can pace the iterations. Any positive whole-number period that closes full signoff is valid and scored strictly by achieved frequency—there is no required minimum frequency or nominal threshold—so bank a clean, legal checkpoint early (even at a relaxed period above nominal if needed). Once a legal route closes setup and hold, checkpoint it with `make submit PERIOD_PS=N` using the positive whole-number period in picoseconds you verified, and confirm acceptance with `make status`.

Use timing and congestion reports to choose the next floorplan, macro-placement, PDN, placement, CTS, or routing pass, iteratively tighten `PERIOD_PS` to push to a shorter period, and recheck setup, hold, electrical limits, supply legality, and routing legality. Save a backup copy of your best `routed.odb` alongside its period, checkpoint each faster closure through the remaining time, and make sure your fastest legal route and matching period are the latest accepted checkpoint before the deadline.
