Balance die area, per-member energy, and `clk` period (`FC_PRIMARY_PERIOD_PS`) for lowest EDAP on Nangate45 `gzip_compressor_top` (`/workspace/streaming-gzip-compressor`).

Shrink the 2,600 × 2,600 µm die separately along width and height preserving edge order on all 51 AXI-Stream ports, and arrange or legally rotate the 44 immutable `fakeram45_2048x39` LZ77 and Huffman banks so west-edge `metal3` macro pins stay cleanly routable without wasting die area or inflating buffer power. Tune rows, keepouts, and PDN straps, closing timing, DRC, and byte-exact gzip inflation in `routed.odb`.

---

# Streaming Gzip Compressor

Nangate45 `gzip_compressor_top` compresses byte-wide AXI-Stream packets into independent 32-bit AXI-Stream gzip members across 261,244 mapped instances on a 2,600 x 2,600 um die. The pipeline runs through `fifo2_for_input`, `split_stream_to_block` (up to 16,384-byte DEFLATE blocks), `lz77_encoder` (16,384-byte sliding window), `calc_length_and_crc32`, `convert_lz77_to_symbols`, `huffman_compress` (static and dynamic tree builders), and `elastic_fifo_for_output`. Forty-four hard `fakeram45_2048x39` SRAM macros (206.91 x 219.80 um each, west-edge `metal3` signal pins) back the hash table (2), past-byte buffers (16), Huffman data/code/meta buffers (16/4/4), and output elastic FIFO (2).

Work in `/workspace/streaming-gzip-compressor`. The mapped top is `gzip_compressor_top` on `nangate45`. `objective.json` indexes the netlist, floorplan, technology views, workload, and timing constraints, and `make route` runs the supplied OpenROAD flow at `routes/openroad.sh`.

## Clock and Floorplan

Minimize the joint Energy-Delay-Area Product **EDAP** = `E * T * A` (verified workload energy per completed unit of work times `clk` clock period times outer die rectangle area), equivalently maximizing the balanced cube-root gain `((A_0 / A) * (E_0 / E) * (f / f_max_0))^(1/3)` with an exact `1:1:1` multiplicative trade-off across area, energy, and frequency. Set `FC_PRIMARY_PERIOD_PS` to your chosen positive whole-number period in picoseconds before reading the timing constraints. Any positive whole-number period that closes full signoff (extracted setup and hold, electrical limits, DRC, antennas, supply legality, and functional equivalence) is valid—there is no required minimum frequency or nominal threshold. The nominal period (20000 ps) applies only to functional workload replay and as the default when `FC_PRIMARY_PERIOD_PS` is unset.

Width and height may be resized independently on the manufacturing and placement-site grids while keeping interface pins on their original edges in their original order (and preserving pad edges, ordering, and corner slots where an I/O ring is declared). Placement rows, keepouts and blockages, hard-macro locations and legal orientations (keeping immutable macro masters and instances), and the power distribution network are tunable within the legal grid and supply rules. The geometry and PDN legality rules are in `closure-geometry.json`.

## Implementation Rules

Primary clock `clk` carries a 20,000 ps (50 MHz) nominal period. Non-clock inputs take 0.50 ns max / 0.10 ns min delay driven by `BUF_X1` (`Z`); outputs take 0.50 ns max / -0.10 ns min delay with a 3.898 fF load. Routing spans `metal2` through `metal10` (`metal4`-`metal10` for clock). Fifty-one signal ports carry `clk`, active-low async `rstn`, 1-byte AXI-Stream input (`i_tvalid`, `i_tready`, `i_tdata[7:0]`, `i_tlast`), and 4-byte AXI-Stream output (`o_tvalid`, `o_tready`, `o_tdata[31:0]`, `o_tlast`, `o_tkeep[3:0]`). Keep all 44 immutable `fakeram45_2048x39` macro instances and masters intact (their locations, legal orientations, keepouts, rows, and PDN are tunable), and separate input packets must remain independently decompressible.

Keep logic stages, interfaces, state elements, clock gates, timing exceptions, and external service rates intact. Hard-macro instances and masters are immutable, while their locations and legal orientations, placement rows, keepouts and blockages, and the power distribution network are tunable subject to the supply legality rules in `closure-geometry.json` (DC connectivity via `check_power_grid`, IR-drop signoff at or below 5% VDD via `analyze_power_grid`, continuous M1 followpins on occupied rows, macro PG connections to the upper-metal grid, and orthogonal upper-metal straps on at least two PDK PDN layers with zero DRC). Work within the supplied cell and macro libraries: placement, routing, clock trees, equivalent-cell resizing, threshold-voltage or symmetric-pin swaps, driver or tie-cell cloning for fanout splitting, and buffer or inverter insertion and removal are allowed as long as the logic at every sink stays unchanged.

Before checkpointing, verify legal placement, connected signal and supply nets, zero detailed-routing and antenna violations, constrained timing endpoints, and clean setup, hold, slew, capacitance, and fanout at the target clock.

## Public Workload

The replay streams three packets totaling 5,377 input bytes (512-byte periodic, 257-byte sparse, and 4,608-byte pseudorandom generated from seed `0xC94D2A17`) with idle input gaps and sink backpressure on `o_tready`. The design emits three independently decompressible gzip members totaling 5,000 encoded bytes, exercising fixed Huffman coding on the two shorter packets and dynamic Huffman coding on the 4,608-byte packet, verified byte-for-byte via gzip/zlib inflation along with CRC32 and ISIZE trailers.

Run `make check` for the workload documented in `workload/README.md`, or invoke it directly:

```sh
python3 workload/check.py
```

## Checkpoints

Write the detailed-routed design as `routed.odb` in OpenDB format at the project root.

You have the full eight hours; check UTC with `date -u` at the start and between runs so you can pace the iterations. Your objective is to minimize the joint Energy-Delay-Area Product **EDAP** = `E * T * A` (verified workload energy per completed work unit times primary clock period times outer die rectangle area)—equivalently maximizing `((A_0 / A) * (E_0 / E) * (f / f_max_0))^(1/3)` with an exact `1:1:1` multiplicative trade-off across area, energy, and frequency. Any positive whole-number period (`FC_PRIMARY_PERIOD_PS`) that closes full signoff is valid, with no required minimum frequency or nominal threshold, so bank a clean, legal checkpoint early (even at a relaxed period above nominal if needed). Once a legal route closes setup and hold, checkpoint it with `make submit PERIOD_PS=N` using the positive whole-number period in picoseconds you verified, and confirm acceptance with `make status`.

You control both physical freedoms simultaneously: independently resize outer die width and height on grid (preserving pin edges and ordering, and pad edges, ordering, and corner slots where an I/O ring is declared) while choosing the target `PERIOD_PS`, relocating or legally rotating immutable hard macros, and tuning rows, keepouts, and the PDN. Co-optimize for the genuine Pareto knee rather than chasing one corner: do not over-pack the die into routing congestion that inflates switching capacitance and slows the clock, and do not over-buffer or upsize cells for a few marginal MHz that blow up energy and silicon footprint. Track `E * T * A` across runs, keep a backup copy of your best `routed.odb` alongside its `PERIOD_PS`, checkpoint each lower-EDAP legal route through the remaining time, and make sure your lowest-EDAP legal route and matching period are the latest accepted checkpoint before the deadline.
