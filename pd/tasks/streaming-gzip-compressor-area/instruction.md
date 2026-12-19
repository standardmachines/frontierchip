Streaming Gzip (`gzip_compressor_top`, Nangate45, `/workspace/streaming-gzip-compressor`) opens on a 2,600 × 2,600 µm floorplan with 44 `fakeram45_2048x39` SRAM banks. Pull outer silicon area down as hard as clean closure supports while meeting 20,000 ps on `clk`.

Contract X and Y axes on grid while keeping all 51 boundary ports ordered on their assigned sides. Repack, relocate, and legally rotate all 44 immutable SRAM macros alongside tunable keepouts, rebuilt placement rows, and a legal power grid. Close timing, DRC, and byte-exact inflation checks in `routed.odb`.

---

# Streaming Gzip Compressor

Nangate45 `gzip_compressor_top` compresses byte-wide AXI-Stream packets into independent 32-bit AXI-Stream gzip members across 261,244 mapped instances on a 2,600 x 2,600 um die. The pipeline runs through `fifo2_for_input`, `split_stream_to_block` (up to 16,384-byte DEFLATE blocks), `lz77_encoder` (16,384-byte sliding window), `calc_length_and_crc32`, `convert_lz77_to_symbols`, `huffman_compress` (static and dynamic tree builders), and `elastic_fifo_for_output`. Forty-four hard `fakeram45_2048x39` SRAM macros (206.91 x 219.80 um each, west-edge `metal3` signal pins) back the hash table (2), past-byte buffers (16), Huffman data/code/meta buffers (16/4/4), and output elastic FIFO (2).

Work in `/workspace/streaming-gzip-compressor`. The mapped top is `gzip_compressor_top` on `nangate45`. `objective.json` indexes the netlist, floorplan, technology views, and timing constraints, and `make route` runs the supplied OpenROAD flow at `routes/openroad.sh`.

## Clock and Floorplan

Close setup and hold on `clk` at 20000 ps. Routed replay uses 20000 ps. Minimize outer die rectangle area.

Width and height may be resized independently. All four coordinates of a changed die rectangle must lie on the manufacturing grid. The outline need not be a multiple of the placement-site pitch. Preserve signal pin edges and order. The edge and order check uses pin boxes without requiring a layer match. Routing rules still apply. Preserve pad edges, pad order and corner slots on designs with an I/O ring. Place at least one row. Put row origins on the manufacturing grid. Step by the site width horizontally or the site height vertically. A single-site row may use zero step. Fit every site inside the die. Rows of the same site on the same line may abut but must not overlap. See `closure-geometry.json` for the floorplan and supply policy.

## Implementation Rules

Primary clock `clk` carries a 20,000 ps (50 MHz) nominal period. Non-clock inputs take 0.50 ns max / 0.10 ns min delay driven by `BUF_X1` (`Z`); outputs take 0.50 ns max / -0.10 ns min delay with a 3.898 fF load. Routing spans `metal2` through `metal10` (`metal4`-`metal10` for clock). Fifty-one signal ports carry `clk`, active-low async `rstn`, 1-byte AXI-Stream input (`i_tvalid`, `i_tready`, `i_tdata[7:0]`, `i_tlast`), and 4-byte AXI-Stream output (`o_tvalid`, `o_tready`, `o_tdata[31:0]`, `o_tlast`, `o_tkeep[3:0]`). Keep all 44 immutable `fakeram45_2048x39` macro instances and masters intact (their locations, legal orientations, keepouts, rows, and PDN are tunable), and separate input packets must remain independently decompressible.

Preserve logic at every sink, logic stages, interfaces, state, clock gates, timing exceptions and external service rates. Keep hard-macro instances and masters intact. You may change placement, legal orientations, rows, keepouts, blockages, routing, clock trees and the power grid. Within the supplied libraries you may resize equivalent cells, swap threshold variants or symmetric pins, clone combinational drivers or tie cells, and insert or remove buffers or inverters. Preserve a one-to-one match for registers, latches and clock gates. Check the tree after clock synthesis and undo clock-gate cloning before submission.

Signoff requires functional equivalence, legal placement, connected nets, zero routing DRC and antenna violations, constrained timing endpoints and clean extracted setup, hold, slew, capacitance, and active SDC/library max-fanout limits. Minimum period and pulse width must also pass.

If the seed has placed `CORE_WELLTAP` cells, retain welltap coverage. Every active core cell must lie within the seed-derived distance of a tap, measured as the larger of the horizontal and vertical gaps between their boxes.

Each supply rail needs DC connectivity and macro power connections to the upper grid. On every occupied row, a continuous followpin must cover the full occupied span along the top or bottom edge for that rail.

- Orthogonal upper-metal straps must cover at least 80% of occupied width horizontally and 80% of occupied height vertically, using the union of their projections. At least two distinct upper layers must each meet 80% in either direction.
- When the perpendicular span exceeds 4 µm, repeat the 80% directional check across layers using straps that overlap the interior. Exclude 5% at each edge of the occupied span, or 10% for spans of 20 µm or more.
- Keep new supply pin boxes inside or on the die boundary. Only template pins may overhang. For an overhang on an unchanged die, the pin name, layer and box must match the template exactly. After resizing, each side is limited to that pin's maximum template overhang on the same side. Above the followpins, a separate 5 µm cap applies unless the outline policy is exact and the rail's pin records are unchanged.
- Use the rail's highest routed PDN layer or higher for new supply pins. The immediately lower layer qualifies if the top level is at least 3, the rail uses the lower layer and it lies above the followpins. Each box must reach within 5 µm of the perimeter or span at least half the die width or height, except on or above the top PDN layer for an I/O ring. At or below the followpin layer, only die-edge stubs up to 1 µm in both dimensions are allowed.
- IR drop on each power and ground rail must be at most 5% of VDD. Use the configured domain VDD or, if unspecified, nominal core VDD as the reference. The verifier uses discrete bumps. Each die axis has `max(3, ceil(span / 100 µm))` equal grid cells. Each center snaps to the nearest point on the rail's highest routed metal within half a cell on both axes. Empty cells get no bump. If all cells miss, the first wire box on that layer supplies its center. Source width is 5% of the shorter die dimension, limited to 1–10 µm.

## Hosted Verification

Run `make route` (invoking `routes/openroad.sh`) and verify placement legality, routing DRC, antenna rules, extracted timing, and power-grid integrity locally with OpenROAD.

Functional equivalence, signoff checks, and sealed functional evaluation run server-side via the FrontierChip Hosted Grading API (`fc-hosted-v1`). Record your candidate for `streaming-gzip-compressor-area` (`streaming-gzip-compressor`, `area`) with `make submit`. Harbor runs `tests/test.sh` offline to stage the custodian-collected handoff, and your host submits it with `frontierchip submit`.

## Checkpoints

Write the detailed route to `routed.odb` at the project root (OpenDB, up to 4 GiB). Each compressed archive must fit within 512 MiB. The 1,792 MiB total includes all accepted archives, a second copy of the latest archive and 256 bytes per checkpoint, up to 50,000 checkpoints.

Acceptance confirms storage only. The latest accepted checkpoint goes to signoff. A refused upload leaves the previous checkpoint selected. Use `make status` to check the sequence and remaining compressed budget for the next upload, especially if a reply is lost.

You have up to eight hours. A session turn limit can end the run sooner. Allow enough time and turns to confirm your final checkpoint. Check remaining time with `sandbox-timer remaining` (or UTC with `date -u`). Submit a clean route with `make submit` and confirm acceptance with `make status`. Keep a backup of your best `routed.odb` and reserve space for a final checkpoint.

Compare outer die footprint while preserving pin edges and ordering. Recheck timing, power delivery, routing and workload correctness after each resize. Before the deadline, confirm your smallest legal route is the latest accepted checkpoint.
