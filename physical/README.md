# FrontierChip-Physical v1.0

FrontierChip-Physical v1.0 contains 30 real open-source hardware designs paired with 4 physical-design objectives (`fmax`, `power`, `area`, `edap`) for 120 Harbor tasks across 5 open PDKs (`gf180mcuD`, `sky130hd`, `ihp-sg13g2`, `nangate45`, `asap7`).

See [Methodology](../docs/METHODOLOGY.md) for the 5-gate signoff verifier and physical roofline bounds, and [Running Tasks](../docs/RUNNING.md) for Harbor execution and blob hydration.

## Public-30 Block Catalog

Blocks are ordered by mapped instance count (standard cells plus hard macros). Bounds record the certified zero-whitespace area limit `A_0`, intrinsic-state workload energy limit `E_0` (per work unit, 30/30 VCD-certified), and zero-wireload frequency limit `f_max,0`.

| Block | Domain | PDK | Tier | Std Cells | Macros | IO Pads | Upstream Repo | License | `A_0` | `E_0` / work | `f_max,0` |
|---|---|---|---|--:|--:|--:|---|---|--:|--:|--:|
| `zipcpu-fft2048` | DSP / FFT | `nangate45` | `xl` | 766,260 | 4 | 0 | [ZipCPU/dblclockfft](https://github.com/ZipCPU/dblclockfft) | LGPL-3.0-or-later | 1.564 mm² | 887.5 pJ | 1,880.1 MHz |
| `basilisk-digital` | SoC / CPU | `ihp-sg13g2` | `xl` | 674,215 | 26 | 0 | [pulp-platform/cheshire-ihp130-o](https://github.com/pulp-platform/cheshire-ihp130-o) | SHL-0.51 | 12.149 mm² | 25.48 µJ | 229.8 MHz |
| `quadrocket-cluster` | Multicore CPU | `nangate45` | `xl` | 638,207 | 261 | 0 | [ucb-bar/chipyard](https://github.com/ucb-bar/chipyard) | BSD-3-Clause | 4.630 mm² | 601.29 nJ | 1,194.6 MHz |
| `vortex-simt` | SIMT GPU | `nangate45` | `xl` | 637,105 | 36 | 0 | [vortexgpgpu/vortex](https://github.com/vortexgpgpu/vortex) | Apache-2.0 | 1.523 mm² | 457.40 nJ | 2,098.7 MHz |
| `xgcd-1024` | Crypto / GCD | `sky130hd` | `xl` | 568,355 | 0 | 0 | [kavyasreedhar/caravel_user_project](https://github.com/kavyasreedhar/caravel_user_project) | Apache-2.0 / BSD-3 | 4.357 mm² | 2.92 µJ | 860.7 MHz |
| `caliptra-p384` | Crypto / ECC | `nangate45` | `large` | 445,967 | 0 | 0 | [chipsalliance/caliptra-rtl](https://github.com/chipsalliance/caliptra-rtl) | Apache-2.0 | 0.699 mm² | 735.33 µJ | 595.9 MHz |
| `nvdla-small` | AI Inference | `nangate45` | `xl` | 402,238 | 107 | 0 | [nvdla/hw](https://github.com/nvdla/hw) | NVIDIA NVDLA v1.0 | 70.920 mm² | 1.84 µJ | 790.0 MHz |
| `fftgen-four-butterfly` | DSP / FFT | `nangate45` | `large` | 374,416 | 0 | 0 | [steveri/fftgen](https://github.com/steveri/fftgen) | MIT / BSD | 0.631 mm² | 353.4 pJ | 4,664.5 MHz |
| `floo-axi-mesh` | NoC Mesh | `nangate45` | `large` | 356,980 | 0 | 0 | [pulp-platform/FlooNoC](https://github.com/pulp-platform/FlooNoC) | SHL-0.51 / Apache-2.0 | 0.874 mm² | 296.0 pJ | 3,809.3 MHz |
| `streaming-gzip-compressor` | Compression | `nangate45` | `large` | 261,200 | 44 | 0 | [WangXuan95/FPGA-Gzip-compressor](https://github.com/WangXuan95/FPGA-Gzip-compressor) | GPL-3.0 | 2.544 mm² | 4.03 nJ | 1,922.6 MHz |
| `greyhound-efpga` | eFPGA Fabric | `ihp-sg13g2` | `medium` | 249,695 | 0 | 0 | [mole99/fabulous_fabric](https://github.com/mole99/fabulous_fabric) | Apache-2.0 | 4.649 mm² | 123.5 pJ | 3,159.8 MHz |
| `udp-ipv4-64` | Network / UDP | `nangate45` | `medium` | 234,240 | 0 | 0 | [alexforencich/verilog-ethernet](https://github.com/alexforencich/verilog-ethernet) | MIT | 0.530 mm² | 85.2 pJ | 3,626.2 MHz |
| `ultraembedded-jpeg-decoder` | Media / Codec | `nangate45` | `medium` | 181,178 | 0 | 0 | [ultraembedded/core_jpeg](https://github.com/ultraembedded/core_jpeg) | Apache-2.0 | 0.348 mm² | 214.1 pJ | 2,337.5 MHz |
| `opentitan-otbn` | Crypto / OTBN | `nangate45` | `medium` | 162,698 | 10 | 0 | [lowRISC/opentitan](https://github.com/lowRISC/opentitan) | Apache-2.0 | 0.733 mm² | 98.40 nJ | 608.6 MHz |
| `mempool-tile` | Manycore Tile | `nangate45` | `medium` | 146,431 | 20 | 0 | [pulp-platform/mempool](https://github.com/The-OpenROAD-Project/OpenROAD-flow-scripts) | SHL-0.51 | 0.327 mm² | 167.4 pJ | 1,550.8 MHz |
| `opencores-vga-lcd` | Display / DMA | `nangate45` | `large` | 127,004 | 62 | 0 | [freecores/vga_lcd](https://github.com/MIRALab-USTC/ChiPBench) | LGPL-2.1 / BSD-3-Clause | 0.627 mm² | 546.33 nJ | 5,624.1 MHz |
| `pulp-axi-crossbar` | AXI Crossbar | `nangate45` | `medium` | 124,320 | 0 | 0 | [pulp-platform/axi](https://github.com/pulp-platform/axi) | SHL-0.51 | 0.328 mm² | 305.2 pJ | 4,163.1 MHz |
| `spectravel-spectrometer` | DSP / FFT | `sky130hd` | `medium` | 110,581 | 0 | 0 | [milovanovic/caravel_spectrometer](https://github.com/milovanovic/caravel_spectrometer) | Apache-2.0 | 0.813 mm² | 372.38 nJ | 1,024.4 MHz |
| `coralnpu-scalar` | AI / NPU | `asap7` | `medium` | 107,617 | 2 | 0 | [google-coral/coralnpu](https://github.com/google-coral/coralnpu) | Apache-2.0 | 0.611 mm² | 2.40 nJ | 1,385.9 MHz |
| `redmule-fp16` | FP16 Matrix | `nangate45` | `medium` | 107,516 | 0 | 0 | [pulp-platform/redmule](https://github.com/pulp-platform/redmule) | SHL-0.51 | 0.165 mm² | 333.1 pJ | 1,832.6 MHz |
| `trainable-neural-network` | Neural Net | `sky130hd` | `medium` | 102,974 | 0 | 0 | [MPW-007/slot-014](https://foss-eda-tools.googlesource.com/third_party/shuttle/sky130/mpw-007/slot-014) | MIT / Apache-2.0 | 0.563 mm² | 3.08 nJ | 526.7 MHz |
| `swerv-eh1` | RISC-V CPU | `nangate45` | `large` | 99,455 | 28 | 0 | [chipsalliance/Cores-VeeR-EH1](https://github.com/MIRALab-USTC/ChiPBench) | Apache-2.0 | 0.636 mm² | 36.13 nJ | 1,426.8 MHz |
| `cva6-core` | RISC-V CPU | `asap7` | `medium` | 98,519 | 8 | 0 | [openhwfoundation/cva6](https://github.com/The-OpenROAD-Project/OpenROAD-flow-scripts) | SHL-0.51 | 13,735 µm² | 795.6 pJ | 5,077.0 MHz |
| `verigpu-four-core` | SIMT GPU | `nangate45` | `medium` | 73,413 | 12 | 0 | [hughperkins/VeriGPU](https://huggingface.co/datasets/MIRA-Lab/ChiPBench-D) | MIT / BSD-3-Clause | 0.265 mm² | 1.49 nJ | 2,240.5 MHz |
| `riscboy-180` | Console SoC | `gf180mcuD` | `large` | 65,948 | 33 | 78 | [Wren6991/RISCBoy-180](https://github.com/Wren6991/RISCBoy-180) | Apache-2.0 / BSD-3 | 12.211 mm² | 19.19 nJ | 325.6 MHz |
| `core-v-hpdcache` | L1 Cache | `nangate45` | `large` | 62,379 | 36 | 0 | [openhwfoundation/cv-hpdcache](https://github.com/openhwfoundation/cv-hpdcache) | Apache-2.0 / SHL-2.1 | 0.304 mm² | 741.0 pJ | 2,072.8 MHz |
| `opencores-jpeg-encoder` | Media / Codec | `nangate45` | `small` | 56,268 | 0 | 0 | [freecores/video_systems](https://github.com/The-OpenROAD-Project/OpenROAD-flow-scripts) | BSD-3-Clause-style | 0.077 mm² | 1.99 nJ | 3,687.7 MHz |
| `opencores-ethmac` | Ethernet MAC | `asap7` | `small` | 53,991 | 0 | 0 | [freecores/ethmac](https://github.com/The-OpenROAD-Project/OpenROAD-flow-scripts) | LGPL-2.1-or-later | 5,807 µm² | 10.24 nJ | 9,661.3 MHz |
| `microwatt-fp64` | POWER CPU | `sky130hd` | `small` | 53,176 | 6 | 0 | [antonblanchard/microwatt-mpw5](https://github.com/The-OpenROAD-Project/OpenROAD-flow-scripts) | Apache-2.0 | 4.533 mm² | 922.78 nJ | 283.6 MHz |
| `tpu8x8` | Systolic TPU | `ihp-sg13g2` | `medium` | 48,871 | 8 | 0 | [Kishor5115/TPU8x8](https://github.com/Kishor5115/TPU8x8) | Apache-2.0 | 1.008 mm² | 12.5 pJ | 911.1 MHz |

## Layout

```text
physical/
├── README.md              block catalog and certified bounds summary
├── RELEASE                semantic release version (1.0.0)
├── index.json             machine-readable catalog for all 30 blocks and 120 tasks
├── SHA256SUMS             SHA-256 checksums for committed files
├── scripts/
│   ├── materialize.sh     fetches and verifies blobs from HuggingFace or a local mirror
│   ├── verify.sh          verifies SHA256SUMS, index.json, blobs.json, and task seals
│   ├── score.py           computes official 0-100 scores and block-clustered 95% CIs
│   └── test_score.py      unit tests for score.py and materialize.sh
└── tasks/<block>-<obj>/   120 Harbor task definitions (text, configs, blobs.json)
```

## Quick Verification

```sh
./physical/scripts/verify.sh
python3 -m unittest physical/scripts/test_score.py
./physical/scripts/materialize.sh --dry-run --tier small
```
