# FrontierChip PD v1.0.0 candidate

FrontierChip PD contains 30 open-source hardware designs and four objectives (`fmax`, `power`, `area`, `edap`) for 120 Harbor tasks across 5 open PDKs (`gf180mcuD`, `sky130hd`, `ihp-sg13g2`, `nangate45`, `asap7`).

[Scoring](../docs/METHODOLOGY.md) · [Download and run tasks](../docs/RUNNING.md) · [Evaluation protocol](../docs/SUBMITTING.md)

## Designs

The source column links to the packaged revision and names the distributor when it differs from the design origin. The last three columns show rounded calibration values. Eight energy values marked † have [workload or unit mismatches](../RELEASES.md#energy-calibration).

| Block | Domain | PDK | Tier | Std Cells | Macros | IO Pads | Design Origin and Source | License | `A_0` | Stored `E_0` | `f_max,0` |
|---|---|---|---|--:|--:|--:|---|---|--:|--:|--:|
| `zipcpu-fft2048` | DSP / FFT | `nangate45` | `xl` | 766,260 | 4 | 0 | [ZipCPU/dblclockfft](https://github.com/ZipCPU/dblclockfft/blob/3378b77d83a98b06184656a5cb9b54e50dfe4485/rtl/fftmain.v) | LGPL-3.0-or-later | 1.564 mm² | 887.5 pJ | 1,880.1 MHz |
| `basilisk-digital` | SoC / CPU | `ihp-sg13g2` | `xl` | 674,215 | 26 | 0 | [pulp-platform/cheshire-ihp130-o](https://github.com/pulp-platform/cheshire-ihp130-o/blob/560f00f1c14a7f2f22861df6bb4816eacf7f2e7e/hw/iguana_soc.sv) | SHL-0.51 | 12.149 mm² | 25.48 µJ † | 229.8 MHz |
| `quadrocket-cluster` | Multicore CPU | `nangate45` | `xl` | 638,207 | 261 | 0 | [ucb-bar/chipyard](https://github.com/ucb-bar/chipyard/blob/157dd69e49b9866be2bf8db390ee78bc38cd4438/generators/chipyard/src/main/scala/config/RocketConfigs.scala) | BSD-3-Clause | 4.630 mm² | 601.29 nJ | 1,194.6 MHz |
| `vortex-simt` | SIMT GPU | `nangate45` | `xl` | 637,105 | 36 | 0 | [vortexgpgpu/vortex](https://github.com/vortexgpgpu/vortex/tree/7300bc84981c34331b6247cc14500d8e07644988) | Apache-2.0 | 1.523 mm² | 457.40 nJ † | 2,098.7 MHz |
| `xgcd-1024` | Crypto / GCD | `sky130hd` | `xl` | 568,355 | 0 | 0 | [kavyasreedhar/caravel_user_project](https://github.com/kavyasreedhar/caravel_user_project/blob/f3b7f6ffd582d7d8a16b3d18ab40b5724e504431/verilog/gl/user_project_wrapper.v.gz) | Apache-2.0 / BSD-3 | 4.357 mm² | 2.92 µJ | 860.7 MHz |
| `caliptra-p384` | Crypto / ECC | `nangate45` | `large` | 445,967 | 0 | 0 | [chipsalliance/caliptra-rtl](https://github.com/chipsalliance/caliptra-rtl/tree/49370266d12cb0c4a8f71b3a0ff7e54ba7d4866e/src/ecc) | Apache-2.0 | 0.699 mm² | 735.33 µJ † | 595.9 MHz |
| `nvdla-small` | AI Inference | `nangate45` | `xl` | 402,238 | 107 | 0 | [nvdla/hw](https://github.com/nvdla/hw/tree/1a65f1f5b48268accaa47c95f95c2601918be095) | NVIDIA NVDLA v1.0 | 70.920 mm² | 1.84 µJ † | 790.0 MHz |
| `fftgen-four-butterfly` | DSP / FFT | `nangate45` | `large` | 374,416 | 0 | 0 | [steveri/fftgen](https://github.com/steveri/fftgen/blob/fe9c7f7d20182abdc33c53eda1451594b296ed73/tst/top_fft.vp) | MIT / BSD | 0.631 mm² | 353.4 pJ † | 4,664.5 MHz |
| `floo-axi-mesh` | NoC Mesh | `nangate45` | `large` | 356,980 | 0 | 0 | [pulp-platform/FlooNoC](https://github.com/pulp-platform/FlooNoC/blob/3623659e1a8e3c788bb4bbf572caaf537670192f/floogen/examples/axi_mesh_xy.yml) | SHL-0.51 / Apache-2.0 | 0.874 mm² | 296.0 pJ | 3,809.3 MHz |
| `streaming-gzip-compressor` | Compression | `nangate45` | `large` | 261,200 | 44 | 0 | [WangXuan95/FPGA-Gzip-compressor](https://github.com/WangXuan95/FPGA-Gzip-compressor/tree/d1838df20939281d84229b8bd39d09e03fe628ce) | GPL-3.0 | 2.544 mm² | 4.03 nJ | 1,922.6 MHz |
| `greyhound-efpga` | eFPGA Fabric | `ihp-sg13g2` | `medium` | 249,695 | 0 | 0 | [mole99/fabulous_fabric](https://github.com/mole99/fabulous_fabric/tree/404af0f4e4b2d9acc444952f183ee4370a93f8e2/fabric_ihp) | Apache-2.0 | 4.649 mm² | 123.5 pJ | 3,159.8 MHz |
| `udp-ipv4-64` | Network / UDP | `nangate45` | `medium` | 234,240 | 0 | 0 | [alexforencich/verilog-ethernet](https://github.com/alexforencich/verilog-ethernet/blob/77320a9471d19c7dd383914bc049e02d9f4f1ffb/rtl/udp_complete_64.v) | MIT | 0.530 mm² | 85.2 pJ | 3,626.2 MHz |
| `ultraembedded-jpeg-decoder` | Media / Codec | `nangate45` | `medium` | 181,178 | 0 | 0 | [ultraembedded/core_jpeg](https://github.com/ultraembedded/core_jpeg/tree/bb03cce45d0b7459d395486e9e1db3de1b416bd2) | Apache-2.0 | 0.348 mm² | 214.1 pJ | 2,337.5 MHz |
| `opentitan-otbn` | Crypto / OTBN | `nangate45` | `medium` | 162,698 | 10 | 0 | [lowRISC/opentitan](https://github.com/lowRISC/opentitan/tree/32d456014b33af2905006599b5c79c8a3993d7c2/hw/ip/otbn) | Apache-2.0 | 0.733 mm² | 98.40 nJ | 608.6 MHz |
| `mempool-tile` | Manycore Tile | `nangate45` | `medium` | 146,431 | 20 | 0 | pulp-platform/mempool via [OpenROAD-flow-scripts](https://github.com/The-OpenROAD-Project/OpenROAD-flow-scripts/tree/bc334a4aa4093a61080a56f4eb50087bd185dd23/flow/designs/nangate45/mempool_group) | SHL-0.51 | 0.327 mm² | 167.4 pJ † | 1,550.8 MHz |
| `opencores-vga-lcd` | Display / DMA | `nangate45` | `large` | 127,004 | 62 | 0 | freecores/vga_lcd via [ChiPBench](https://github.com/MIRALab-USTC/ChiPBench/blob/ea28bebab06977b348a74d3fd07275bb828ca68e/flow/designs/nangate45/vga_lcd/config.mk) | LGPL-2.1 / BSD-3-Clause | 0.627 mm² | 546.33 nJ | 5,624.1 MHz |
| `pulp-axi-crossbar` | AXI Crossbar | `nangate45` | `medium` | 124,320 | 0 | 0 | [pulp-platform/axi](https://github.com/pulp-platform/axi/blob/ee000c0eba9e1c2b6ffdab163a2957419d143461/src/axi_xbar.sv) | SHL-0.51 | 0.328 mm² | 305.2 pJ | 4,163.1 MHz |
| `spectravel-spectrometer` | DSP / FFT | `sky130hd` | `medium` | 110,581 | 0 | 0 | [milovanovic/caravel_spectrometer](https://github.com/milovanovic/caravel_spectrometer/blob/1fe4a899ec797068163f1e7be3630b1fea45a9fa/openlane/user_project_wrapper/config.tcl) | Apache-2.0 | 0.813 mm² | 372.38 nJ | 1,024.4 MHz |
| `coralnpu-scalar` | AI / NPU | `asap7` | `medium` | 107,617 | 2 | 0 | [google-coral/coralnpu](https://github.com/google-coral/coralnpu/blob/f33009468522a4d6f9845884a8c4c694e25c2997/hdl/chisel/src/coralnpu/Core.scala) | Apache-2.0 | 0.611 mm² | 2.40 nJ † | 1,385.9 MHz |
| `redmule-fp16` | FP16 Matrix | `nangate45` | `medium` | 107,516 | 0 | 0 | [pulp-platform/redmule](https://github.com/pulp-platform/redmule/blob/022bba82986aacb82f8ca9f6b889df7775c58f82/rtl/redmule_engine.sv) | SHL-0.51 | 0.165 mm² | 333.1 pJ | 1,832.6 MHz |
| `trainable-neural-network` | Neural Net | `sky130hd` | `medium` | 102,974 | 0 | 0 | [MPW-007/slot-014](https://foss-eda-tools.googlesource.com/third_party/shuttle/sky130/mpw-007/slot-014/+/00b266850924945eb6554c4c2f7601c5d1fb73c4/verilog/rtl/trainable_nn.v) | MIT / Apache-2.0 | 0.563 mm² | 3.08 nJ | 526.7 MHz |
| `swerv-eh1` | RISC-V CPU | `nangate45` | `large` | 99,455 | 28 | 0 | chipsalliance/Cores-VeeR-EH1 via [ChiPBench](https://github.com/MIRALab-USTC/ChiPBench/blob/ea28bebab06977b348a74d3fd07275bb828ca68e/flow/designs/nangate45/swerv_wrapper/config.mk) | Apache-2.0 | 0.636 mm² | 36.13 nJ | 1,426.8 MHz |
| `cva6-core` | RISC-V CPU | `asap7` | `medium` | 98,519 | 8 | 0 | openhwfoundation/cva6 via [OpenROAD-flow-scripts](https://github.com/The-OpenROAD-Project/OpenROAD-flow-scripts/tree/bc334a4aa4093a61080a56f4eb50087bd185dd23/flow/designs/asap7/cva6) | SHL-0.51 | 13,735 µm² | 795.6 pJ | 5,077.0 MHz |
| `verigpu-four-core` | SIMT GPU | `nangate45` | `medium` | 73,413 | 12 | 0 | hughperkins/VeriGPU via [ChiPBench-D](https://huggingface.co/datasets/MIRA-Lab/ChiPBench-D/blob/7dbe2a0a6af5b72017c323cf74b30dbcb7814baf/data/VeriGPU/VeriGPU.v) | MIT / BSD-3-Clause | 0.265 mm² | 1.49 nJ | 2,240.5 MHz |
| `riscboy-180` | Console SoC | `gf180mcuD` | `large` | 65,948 | 33 | 78 | [Wren6991/RISCBoy-180](https://github.com/Wren6991/RISCBoy-180/blob/8d8606a7f98fca547a0f266fabb9200976f161be/hdl/chip_top.sv) | Apache-2.0 / BSD-3 | 12.211 mm² | 19.19 nJ | 325.6 MHz |
| `core-v-hpdcache` | L1 Cache | `nangate45` | `large` | 62,379 | 36 | 0 | [openhwfoundation/cv-hpdcache](https://github.com/openhwfoundation/cv-hpdcache/tree/e197f94964e89aed5bd30428c57a0c9ed5e5d8ec) | Apache-2.0 / SHL-2.1 | 0.304 mm² | 741.0 pJ | 2,072.8 MHz |
| `opencores-jpeg-encoder` | Media / Codec | `nangate45` | `small` | 56,268 | 0 | 0 | freecores/video_systems via [OpenROAD-flow-scripts](https://github.com/The-OpenROAD-Project/OpenROAD-flow-scripts/blob/bc334a4aa4093a61080a56f4eb50087bd185dd23/flow/designs/nangate45/jpeg/config.mk) | BSD-3-Clause-style | 0.077 mm² | 1.99 nJ | 3,687.7 MHz |
| `opencores-ethmac` | Ethernet MAC | `asap7` | `small` | 53,991 | 0 | 0 | freecores/ethmac via [OpenROAD-flow-scripts](https://github.com/The-OpenROAD-Project/OpenROAD-flow-scripts/tree/bc334a4aa4093a61080a56f4eb50087bd185dd23/flow/designs/asap7/ethmac) | LGPL-2.1-or-later | 5,807 µm² | 10.24 nJ † | 9,661.3 MHz |
| `microwatt-fp64` | POWER CPU | `sky130hd` | `small` | 53,176 | 6 | 0 | antonblanchard/microwatt-mpw5 via [OpenROAD-flow-scripts](https://github.com/The-OpenROAD-Project/OpenROAD-flow-scripts/tree/bc334a4aa4093a61080a56f4eb50087bd185dd23/flow/designs/sky130hd/microwatt) | Apache-2.0 | 4.533 mm² | 922.78 nJ | 283.6 MHz |
| `tpu8x8` | Systolic TPU | `ihp-sg13g2` | `medium` | 48,871 | 8 | 0 | [Kishor5115/TPU8x8](https://github.com/Kishor5115/TPU8x8/tree/092961822cee70e32684541ceafe0b5c233857b2) | Apache-2.0 | 1.008 mm² | 12.5 pJ | 911.1 MHz |

## Layout

```text
pd/
├── README.md              block catalog and scoring references
├── RELEASE                semantic release version (1.0.0)
├── index.json             machine-readable catalog for all 30 blocks and 120 tasks
├── SHA256SUMS             SHA-256 checksums for committed files
├── licenses/              release-level notices listed in index.json
├── scripts/
│   ├── materialize.sh     fetches and verifies blobs from HuggingFace or a local mirror
│   ├── verify.sh          verifies SHA256SUMS, index.json, blobs.json, and task seals
│   ├── score.py           validates trials and reports points and intervals
│   └── test_*.py          offline script tests
└── tasks/<block>-<obj>/   120 Harbor task definitions (text, configs, blobs.json)
```

## Quick Verification

```sh
./pd/scripts/verify.sh
python3 -m unittest discover -s pd/scripts
./pd/scripts/materialize.sh --dry-run --tier small
```
