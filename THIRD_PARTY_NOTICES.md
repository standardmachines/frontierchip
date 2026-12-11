# Third-Party Notices

FrontierChip-Physical incorporates open-source hardware designs, open process design kits (PDKs), and open-source EDA toolchains.
The benchmark harness, task definitions, documentation, and scripts authored by Standard Machines are licensed under Apache-2.0 (`LICENSE`); each third-party component below remains under its own upstream license.

## Hardware Designs (Public-30)

Every design below is pinned to an exact upstream commit and ships its verbatim upstream license file inside `environment/workspace/`.

| Block ID | Design | PDK | Upstream Repository | Pinned Revision | License |
|---|---|---|---|---|---|
| `basilisk-digital` | Basilisk Digital SoC | `ihp-sg13g2` | [pulp-platform/cheshire-ihp130-o](https://github.com/pulp-platform/cheshire-ihp130-o) | `560f00f1c14a` | SHL-0.51 |
| `caliptra-p384` | Caliptra P-384 Elliptic-Curve Engine | `nangate45` | [chipsalliance/caliptra-rtl](https://github.com/chipsalliance/caliptra-rtl) | `49370266d12c` | Apache-2.0 |
| `coralnpu-scalar` | Coral NPU Scalar Processor | `asap7` | [google-coral/coralnpu](https://github.com/google-coral/coralnpu) | `f33009468522` | Apache-2.0 |
| `core-v-hpdcache` | CORE-V L1 Data Cache | `nangate45` | [openhwfoundation/cv-hpdcache](https://github.com/openhwfoundation/cv-hpdcache) | `e197f94964e8` | Apache-2.0 / SHL-2.1 |
| `cva6-core` | CVA6 Application Core | `asap7` | [openhwfoundation/cva6](https://github.com/The-OpenROAD-Project/OpenROAD-flow-scripts) | `bc334a4aa409` | SHL-0.51 |
| `fftgen-four-butterfly` | FFTGen Four-Butterfly FFT | `nangate45` | [steveri/fftgen](https://github.com/steveri/fftgen) | `fe9c7f7d2018` | MIT / BSD |
| `floo-axi-mesh` | FlooNoC 4×4 AXI Mesh | `nangate45` | [pulp-platform/FlooNoC](https://github.com/pulp-platform/FlooNoC) | `3623659e1a8e` | SHL-0.51 / Apache-2.0 |
| `greyhound-efpga` | Greyhound eFPGA Fabric | `ihp-sg13g2` | [mole99/fabulous_fabric](https://github.com/mole99/fabulous_fabric) | `404af0f4e4b2` | Apache-2.0 |
| `mempool-tile` | MemPool Compute Tile | `nangate45` | [pulp-platform/mempool](https://github.com/The-OpenROAD-Project/OpenROAD-flow-scripts) | `bc334a4aa409` | SHL-0.51 |
| `microwatt-fp64` | Microwatt FP64 Processor | `sky130hd` | [antonblanchard/microwatt-mpw5](https://github.com/The-OpenROAD-Project/OpenROAD-flow-scripts) | `bc334a4aa409` | Apache-2.0 |
| `nvdla-small` | NVDLA Small Inference Engine | `nangate45` | [nvdla/hw](https://github.com/nvdla/hw) | `1a65f1f5b482` | NVIDIA NVDLA v1.0 |
| `opencores-ethmac` | OpenCores Ethernet MAC | `asap7` | [freecores/ethmac](https://github.com/The-OpenROAD-Project/OpenROAD-flow-scripts) | `bc334a4aa409` | LGPL-2.1-or-later |
| `opencores-jpeg-encoder` | OpenCores JPEG Encoder | `nangate45` | [freecores/video_systems](https://github.com/The-OpenROAD-Project/OpenROAD-flow-scripts) | `bc334a4aa409` | BSD-3-Clause-style |
| `opencores-vga-lcd` | OpenCores VGA/LCD Controller | `nangate45` | [freecores/vga_lcd](https://github.com/MIRALab-USTC/ChiPBench) | `ea28bebab069` | LGPL-2.1 / BSD-3-Clause |
| `opentitan-otbn` | OpenTitan Big Number Accelerator (OTBN) | `nangate45` | [lowRISC/opentitan](https://github.com/lowRISC/opentitan) | `32d456014b33` | Apache-2.0 |
| `pulp-axi-crossbar` | PULP AXI4 Crossbar | `nangate45` | [pulp-platform/axi](https://github.com/pulp-platform/axi) | `ee000c0eba9e` | SHL-0.51 |
| `quadrocket-cluster` | QuadRocket Coherent Cluster | `nangate45` | [ucb-bar/chipyard](https://github.com/ucb-bar/chipyard) | `157dd69e49b9` | BSD-3-Clause |
| `redmule-fp16` | RedMulE FP16 Matrix Engine | `nangate45` | [pulp-platform/redmule](https://github.com/pulp-platform/redmule) | `022bba82986a` | SHL-0.51 |
| `riscboy-180` | RISCBoy-180 Game Console | `gf180mcuD` | [Wren6991/RISCBoy-180](https://github.com/Wren6991/RISCBoy-180) | `8d8606a7f98f` | Apache-2.0 / BSD-3 |
| `spectravel-spectrometer` | Spectravel Digital Spectrometer | `sky130hd` | [milovanovic/caravel_spectrometer](https://github.com/milovanovic/caravel_spectrometer) | `1fe4a899ec79` | Apache-2.0 |
| `streaming-gzip-compressor` | Streaming Gzip Compressor | `nangate45` | [WangXuan95/FPGA-Gzip-compressor](https://github.com/WangXuan95/FPGA-Gzip-compressor) | `d1838df20939` | GPL-3.0 |
| `swerv-eh1` | SweRV EH1 RISC-V Core | `nangate45` | [chipsalliance/Cores-VeeR-EH1](https://github.com/MIRALab-USTC/ChiPBench) | `ea28bebab069` | Apache-2.0 |
| `tpu8x8` | TPU8x8 Systolic Array | `ihp-sg13g2` | [Kishor5115/TPU8x8](https://github.com/Kishor5115/TPU8x8) | `092961822cee` | Apache-2.0 |
| `trainable-neural-network` | Trainable Neural Network | `sky130hd` | [MPW-007/slot-014](https://foss-eda-tools.googlesource.com/third_party/shuttle/sky130/mpw-007/slot-014) | `00b266850924` | MIT / Apache-2.0 |
| `udp-ipv4-64` | 64-Bit UDP/IPv4 Packet Engine | `nangate45` | [alexforencich/verilog-ethernet](https://github.com/alexforencich/verilog-ethernet) | `77320a9471d1` | MIT |
| `ultraembedded-jpeg-decoder` | UltraEmbedded Baseline JPEG Decoder | `nangate45` | [ultraembedded/core_jpeg](https://github.com/ultraembedded/core_jpeg) | `bb03cce45d0b` | Apache-2.0 |
| `verigpu-four-core` | VeriGPU Four-Core GPU | `nangate45` | [hughperkins/VeriGPU](https://huggingface.co/datasets/MIRA-Lab/ChiPBench-D) | `7dbe2a0a6af5` | MIT / BSD-3-Clause |
| `vortex-simt` | Vortex Single-Core SIMT GPU | `nangate45` | [vortexgpgpu/vortex](https://github.com/vortexgpgpu/vortex) | `7300bc84981c` | Apache-2.0 |
| `xgcd-1024` | 1,024-Bit Extended GCD Accelerator | `sky130hd` | [kavyasreedhar/caravel_user_project](https://github.com/kavyasreedhar/caravel_user_project) | `f3b7f6ffd582` | Apache-2.0 / BSD-3 |
| `zipcpu-fft2048` | ZipCPU 2,048-Point FFT | `nangate45` | [ZipCPU/dblclockfft](https://github.com/ZipCPU/dblclockfft) | `3378b77d83a9` | LGPL-3.0-or-later |

## Open Process Design Kits (PDKs)

| PDK | Process Node | Upstream Project | License |
|---|---|---|---|
| `gf180mcuD` | 180 nm | [Google / GlobalFoundries GF180MCU PDK](https://github.com/google/gf180mcu-pdk) | Apache-2.0 |
| `sky130hd` | 130 nm | [Google / SkyWater SKY130 PDK](https://github.com/google/skywater-pdk) | Apache-2.0 |
| `ihp-sg13g2` | 130 nm BiCMOS | [IHP Open PDK (`IHP-Open-PDK`)](https://github.com/IHP-GmbH/IHP-Open-PDK) | Apache-2.0 |
| `nangate45` | 45 nm | [Nangate45 Open Cell Library (via OpenROAD-flow-scripts)](https://github.com/The-OpenROAD-Project/OpenROAD-flow-scripts) | Si2 / OpenROAD FreePDK45 & BSD-3-Clause |
| `asap7` | 7 nm FinFET | [ASU ASAP7 PDK](https://github.com/The-OpenROAD-Project/asap7) | BSD-3-Clause |

## Open-Source EDA Toolchains (Container Images)

The pinned `v1.0` agent and verifier container images bundle standard open-source EDA and verification tools distributed under their respective upstream licenses:

- **OpenROAD** (`The-OpenROAD-Project/OpenROAD`) — BSD-3-Clause (floorplanning, placement, CTS, routing, OpenRCX parasitic extraction, OpenSTA timing/power/IR-drop).
- **OpenROAD-flow-scripts** (`The-OpenROAD-Project/OpenROAD-flow-scripts`) — BSD-3-Clause (reference PDK scripts and technology views).
- **Yosys / ABC** (`YosysHQ/yosys`, `berkeley-abc/abc`) — ISC / MIT (netlist inspection and formal logical equivalence verification).
- **Icarus Verilog** (`steveicarus/iverilog`) and **Verilator** (`verilator/verilator`) — GPL-2.0 / LGPL-3.0 / Artistic-2.0 (post-route functional workload replay and VCD generation).
- **KLayout** (`KLayout/klayout`) and **Netgen** (`RTimothyEdwards/netgen`) — GPL-3.0 / MIT (layout and LVS utilities).
- **OSS CAD Suite** (`YosysHQ/oss-cad-suite-build`) — collection of open-source HDL tools under their respective licenses.
