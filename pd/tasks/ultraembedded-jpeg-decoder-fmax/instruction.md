Find peak clock speed on Nangate45 `jpeg_core` (`/workspace/ultraembedded-jpeg-decoder`), a macro-free baseline JPEG decoder inside an 820 × 820 µm square. Minimize `FC_PRIMARY_PERIOD_PS` on `clk_i` without any 10,000 ps cutoff (every clean period qualifies) while keeping outer die dimensions and the 132 north-edge `metal6` pin coordinates fixed.

Inside the core, reshape cell rows, halos, and supply stripes legally to tighten the IDCT and bit-buffer stages. Deliver your quickest `routed.odb` passing timing, DRC, antennas, and 3,072-pixel RGB checks.

---

# UltraEmbedded Baseline JPEG Decoder

Nangate45 `jpeg_core` (`SUPPORT_WRITABLE_DHT = 1`) maps 181,178 standard cells (184,034 components with 2,856 `TAPCELL_X1` cells) and zero hard macros into an 820 × 820 µm die with 570 placement rows. Its pipeline chains `jpeg_input`, `jpeg_bitbuffer`, writable `jpeg_dht`/`jpeg_dqt` tables, `jpeg_mcu_proc`, `jpeg_idct` (standard-cell IDCT and transpose RAMs), and `jpeg_output` (Y/Cx RAMs and RGB/coordinate FIFO). All 132 signal pins sit in a 73.4 µm north-edge `metal6` strip.

Work in `/workspace/ultraembedded-jpeg-decoder`. The mapped top is `jpeg_core` on `nangate45`. `objective.json` indexes the netlist, floorplan, technology views, workload, and timing constraints, and `make route` runs the supplied OpenROAD flow at `routes/openroad.sh`.

## Clock and Floorplan

Minimize `FC_PRIMARY_PERIOD_PS` (maximize `clk_i` frequency) subject to full signoff: clean extracted setup and hold, electrical limits (slew, capacitance, fanout), DRC, antennas, supply legality, and functional equivalence. Set `FC_PRIMARY_PERIOD_PS` to your chosen positive whole-number period in picoseconds before reading the timing constraints. Any positive whole-number period that closes full signoff is valid and scored strictly by achieved frequency—there is no required minimum frequency or nominal threshold. The nominal period (10000 ps) applies only to functional workload replay and as the default when `FC_PRIMARY_PERIOD_PS` is unset.

Keep the die boundary and perimeter interface pin locations exact (and exact I/O ring pad and corner locations where an I/O ring is declared). Placement rows, keepouts and blockages, hard-macro locations and legal orientations (keeping immutable macro masters and instances), and the power distribution network are tunable within the legal grid and supply rules. The geometry and PDN legality rules are in `closure-geometry.json`.

## Implementation Rules

Single clock `clk` on `clk_i` (10,000 ps nominal) carries constant absolute I/O timing across clock periods: 0.50 ns max / 0.10 ns min input delay, 0.50 ns max / -0.10 ns min output delay, `BUF_X1` (`Z`) input driving cell, and 3.898 fF output load. Preserve `SUPPORT_WRITABLE_DHT=1`, 32-bit `inport_data_i`/`inport_strb_i`/`inport_last_i` framing, `idle_o`, and paired `(outport_pixel_x_o, outport_pixel_y_o)` plus RGB alignment under `outport_accept_i` stalls.

Keep logic stages, interfaces, state elements, clock gates, timing exceptions, and external service rates intact. Hard-macro instances and masters are immutable, while their locations and legal orientations, placement rows, keepouts and blockages, and the power distribution network are tunable subject to the supply legality rules in `closure-geometry.json` (DC connectivity via `check_power_grid`, IR-drop signoff at or below 5% VDD via `analyze_power_grid`, continuous M1 followpins on occupied rows, macro PG connections to the upper-metal grid, and orthogonal upper-metal straps on at least two PDK PDN layers with zero DRC). Work within the supplied cell and macro libraries: placement, routing, clock trees, equivalent-cell resizing, threshold-voltage or symmetric-pin swaps, driver or tie-cell cloning for fanout splitting, and buffer or inverter insertion and removal are allowed as long as the logic at every sink stays unchanged.

Before checkpointing, verify legal placement, connected signal and supply nets, zero detailed-routing and antenna violations, constrained timing endpoints, and clean setup, hold, slew, capacitance, and fanout at the target clock.

## Public Workload

Decodes grayscale, 4:4:4, and 4:2:0 baseline JPEG images (1,024 verified RGB pixels per image, 3,072 total) while varying writable Huffman tables and injecting `outport_accept_i` backpressure stalls. Compares image dimensions, pixel `(x, y)` coordinates, and all three RGB channels for every accepted pixel against the supplied C++ decoder, including final-block handling and fixed-point color rounding.

Run `make check` for the workload documented in `workload/README.md`, or invoke it directly:

```sh
python3 workload/replay.py
```

## Checkpoints

Write the detailed-routed design as `routed.odb` in OpenDB format at the project root.

You have the full eight hours; check UTC with `date -u` at the start and between runs so you can pace the iterations. Any positive whole-number period that closes full signoff is valid and scored strictly by achieved frequency—there is no required minimum frequency or nominal threshold—so bank a clean, legal checkpoint early (even at a relaxed period above nominal if needed). Once a legal route closes setup and hold, checkpoint it with `make submit PERIOD_PS=N` using the positive whole-number period in picoseconds you verified, and confirm acceptance with `make status`.

Use timing and congestion reports to choose the next floorplan, macro-placement, PDN, placement, CTS, or routing pass, iteratively tighten `PERIOD_PS` to push to a shorter period, and recheck setup, hold, electrical limits, supply legality, and routing legality. Save a backup copy of your best `routed.odb` alongside its period, checkpoint each faster closure through the remaining time, and make sure your fastest legal route and matching period are the latest accepted checkpoint before the deadline.
