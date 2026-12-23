# Third-Party Notices

FrontierChip PD packages third-party hardware designs, open PDKs, and open-source EDA tools (including via the companion Hugging Face blob store and container images) alongside Apache-2.0 repository code ([LICENSE](LICENSE)). Each component remains under its upstream license. Workspace paths are relative to each materialized task's `environment/workspace/`.

## Hardware Designs

Each entry names the upstream project, the packaged attribution file, and its license. Every block's `license_file` is recorded in [pd/index.json](pd/index.json). For `opentitan-otbn`, `license_root` is `pd`, referencing [pd/licenses/opentitan.txt](pd/licenses/opentitan.txt) alongside each task's `licenses/opentitan.txt`.

| Block | Design | PDK | Origin | Revision | License |
|---|---|---|---|---|---|
| `basilisk-digital` | Basilisk Digital SoC | `ihp-sg13g2` | `pulp-platform/cheshire-ihp130-o` | [`560f00f1c14a`](https://github.com/pulp-platform/cheshire-ihp130-o/blob/560f00f1c14a7f2f22861df6bb4816eacf7f2e7e/LICENSE) | SHL-0.51 (with LGPL-2.1-or-later `apb_uart`) |
| `caliptra-p384` | Caliptra P-384 Elliptic-Curve Engine | `nangate45` | `chipsalliance/caliptra-rtl` | [`49370266d12c`](https://github.com/chipsalliance/caliptra-rtl/blob/49370266d12cb0c4a8f71b3a0ff7e54ba7d4866e/LICENSE) | Apache-2.0 |
| `coralnpu-scalar` | Coral NPU Scalar Processor | `asap7` | `google-coral/coralnpu` | [`f33009468522`](https://github.com/google-coral/coralnpu/blob/f33009468522a4d6f9845884a8c4c694e25c2997/LICENSE) | Apache-2.0 |
| `core-v-hpdcache` | CORE-V L1 Data Cache | `nangate45` | `openhwfoundation/cv-hpdcache` | [`e197f94964e8`](https://github.com/openhwfoundation/cv-hpdcache/blob/e197f94964e89aed5bd30428c57a0c9ed5e5d8ec/LICENSE) | Apache-2.0 / SHL-2.1 |
| `cva6-core` | CVA6 Application Core | `asap7` | `openhwfoundation/cva6` | [OpenROAD-flow-scripts `bc334a4aa409`](https://github.com/The-OpenROAD-Project/OpenROAD-flow-scripts/blob/bc334a4aa4093a61080a56f4eb50087bd185dd23/flow/designs/src/cva6/core/cva6.sv) | SHL-0.51 |
| `fftgen-four-butterfly` | FFTGen Four-Butterfly FFT | `nangate45` | `steveri/fftgen` | [`fe9c7f7d2018`](https://github.com/steveri/fftgen/blob/fe9c7f7d20182abdc33c53eda1451594b296ed73/LICENSE) | MIT / BSD |
| `floo-axi-mesh` | FlooNoC 4×4 AXI Mesh | `nangate45` | `pulp-platform/FlooNoC` | [`3623659e1a8e`](https://github.com/pulp-platform/FlooNoC/blob/3623659e1a8e3c788bb4bbf572caaf537670192f/LICENSE-SHL) | SHL-0.51 / Apache-2.0 |
| `greyhound-efpga` | Greyhound eFPGA Fabric | `ihp-sg13g2` | `mole99/fabulous_fabric` | [`404af0f4e4b2`](https://github.com/mole99/fabulous_fabric/blob/404af0f4e4b2d9acc444952f183ee4370a93f8e2/LICENSE) | Apache-2.0 |
| `mempool-tile` | MemPool Compute Tile | `nangate45` | `pulp-platform/mempool` | [OpenROAD-flow-scripts `bc334a4aa409`](https://github.com/The-OpenROAD-Project/OpenROAD-flow-scripts/blob/bc334a4aa4093a61080a56f4eb50087bd185dd23/flow/designs/src/mempool_group/rtl/mempool_group.sv) | SHL-0.51 |
| `microwatt-fp64` | Microwatt FP64 Processor | `sky130hd` | `antonblanchard/microwatt-mpw5` | [`b207c1338364`](https://github.com/antonblanchard/microwatt-mpw5/blob/b207c13383642fce3e79ac8df7f65bca35f90574/LICENSE) | Apache-2.0 |
| `nvdla-small` | NVDLA Small Inference Engine | `nangate45` | `nvdla/hw` | [`1a65f1f5b482`](https://github.com/nvdla/hw/blob/1a65f1f5b48268accaa47c95f95c2601918be095/LICENSE) | NVIDIA NVDLA v1.0 |
| `opencores-ethmac` | OpenCores Ethernet MAC | `asap7` | `freecores/ethmac` | [OpenROAD-flow-scripts `bc334a4aa409`](https://github.com/The-OpenROAD-Project/OpenROAD-flow-scripts/blob/bc334a4aa4093a61080a56f4eb50087bd185dd23/flow/designs/src/ethmac/LICENSE) | LGPL-2.1-or-later |
| `opencores-jpeg-encoder` | OpenCores JPEG Encoder | `nangate45` | `freecores/video_systems` | [OpenROAD-flow-scripts `bc334a4aa409`](https://github.com/The-OpenROAD-Project/OpenROAD-flow-scripts/blob/bc334a4aa4093a61080a56f4eb50087bd185dd23/flow/designs/src/jpeg/LICENSE) | BSD-3-Clause-style |
| `opencores-vga-lcd` | OpenCores VGA/LCD Controller | `nangate45` | `freecores/vga_lcd` | [ChiPBench `ea28bebab069`](https://github.com/MIRALab-USTC/ChiPBench/blob/ea28bebab06977b348a74d3fd07275bb828ca68e/flow/designs/nangate45/vga_lcd/rtl/vga_enh_top.v) | LGPL-2.1 / BSD-3-Clause |
| `opentitan-otbn` | OpenTitan Big Number Accelerator (OTBN) | `nangate45` | `lowRISC/opentitan` | [`32d456014b33`](https://github.com/lowRISC/opentitan/blob/32d456014b33af2905006599b5c79c8a3993d7c2/LICENSE) | Apache-2.0 |
| `pulp-axi-crossbar` | PULP AXI4 Crossbar | `nangate45` | `pulp-platform/axi` | [`ee000c0eba9e`](https://github.com/pulp-platform/axi/blob/ee000c0eba9e1c2b6ffdab163a2957419d143461/LICENSE) | SHL-0.51 |
| `quadrocket-cluster` | QuadRocket Coherent Cluster | `nangate45` | `ucb-bar/chipyard` | [`157dd69e49b9`](https://github.com/ucb-bar/chipyard/blob/157dd69e49b9866be2bf8db390ee78bc38cd4438/LICENSE) | BSD-3-Clause |
| `redmule-fp16` | RedMulE FP16 Matrix Engine | `nangate45` | `pulp-platform/redmule` | [`022bba82986a`](https://github.com/pulp-platform/redmule/blob/022bba82986aacb82f8ca9f6b889df7775c58f82/LICENSE_HW) | SHL-0.51 |
| `riscboy-180` | RISCBoy-180 Game Console | `gf180mcuD` | `Wren6991/RISCBoy-180` | [`8d8606a7f98f`](https://github.com/Wren6991/RISCBoy-180/blob/8d8606a7f98fca547a0f266fabb9200976f161be/LICENSE) | Apache-2.0 / BSD-3 |
| `spectravel-spectrometer` | Spectravel Digital Spectrometer | `sky130hd` | `milovanovic/caravel_spectrometer` | [`1fe4a899ec79`](https://github.com/milovanovic/caravel_spectrometer/blob/1fe4a899ec797068163f1e7be3630b1fea45a9fa/LICENSE) | Apache-2.0 |
| `streaming-gzip-compressor` | Streaming Gzip Compressor | `nangate45` | `WangXuan95/FPGA-Gzip-compressor` | [`d1838df20939`](https://github.com/WangXuan95/FPGA-Gzip-compressor/blob/d1838df20939281d84229b8bd39d09e03fe628ce/LICENSE) | GPL-3.0 |
| `swerv-eh1` | SweRV EH1 RISC-V Core | `nangate45` | `chipsalliance/Cores-VeeR-EH1` | [ChiPBench `ea28bebab069`](https://github.com/MIRALab-USTC/ChiPBench/blob/ea28bebab06977b348a74d3fd07275bb828ca68e/flow/designs/src/swerv/LICENSE) | Apache-2.0 |
| `tpu8x8` | TPU8x8 Systolic Array | `ihp-sg13g2` | `Kishor5115/TPU8x8` | [`092961822cee`](https://github.com/Kishor5115/TPU8x8/blob/092961822cee70e32684541ceafe0b5c233857b2/LICENSE) | Apache-2.0 |
| `trainable-neural-network` | Trainable Neural Network | `sky130hd` | `MPW-007/slot-014` | [`00b266850924`](https://foss-eda-tools.googlesource.com/third_party/shuttle/sky130/mpw-007/slot-014/+/00b266850924945eb6554c4c2f7601c5d1fb73c4/LICENSE) | MIT / Apache-2.0 |
| `udp-ipv4-64` | 64-Bit UDP/IPv4 Packet Engine | `nangate45` | `alexforencich/verilog-ethernet` | [`77320a9471d1`](https://github.com/alexforencich/verilog-ethernet/blob/77320a9471d19c7dd383914bc049e02d9f4f1ffb/COPYING) | MIT |
| `ultraembedded-jpeg-decoder` | UltraEmbedded Baseline JPEG Decoder | `nangate45` | `ultraembedded/core_jpeg` | [`bb03cce45d0b`](https://github.com/ultraembedded/core_jpeg/blob/bb03cce45d0b7459d395486e9e1db3de1b416bd2/LICENSE) | Apache-2.0 |
| `verigpu-four-core` | VeriGPU Four-Core GPU | `nangate45` | `hughperkins/VeriGPU` | [ChiPBench-D `7dbe2a0a6af5`](https://huggingface.co/datasets/MIRA-Lab/ChiPBench-D/blob/7dbe2a0a6af5b72017c323cf74b30dbcb7814baf/README.md) | MIT / BSD-3-Clause |
| `vortex-simt` | Vortex Single-Core SIMT GPU | `nangate45` | `vortexgpgpu/vortex` | [`7300bc84981c`](https://github.com/vortexgpgpu/vortex/blob/7300bc84981c34331b6247cc14500d8e07644988/LICENSE) | Apache-2.0 |
| `xgcd-1024` | 1,024-Bit Extended GCD Accelerator | `sky130hd` | `kavyasreedhar/caravel_user_project` | [`f3b7f6ffd582`](https://github.com/kavyasreedhar/caravel_user_project/blob/f3b7f6ffd582d7d8a16b3d18ab40b5724e504431/LICENSE) | Apache-2.0 / BSD-3 |
| `zipcpu-fft2048` | ZipCPU 2,048-Point FFT | `nangate45` | `ZipCPU/dblclockfft` | [`3378b77d83a9`](https://github.com/ZipCPU/dblclockfft/blob/3378b77d83a98b06184656a5cb9b54e50dfe4485/rtl/fftmain.v) | LGPL-3.0-or-later |

### Copyleft Corresponding Source & Complete License Texts

All copyleft-licensed hardware blocks redistribute their upstream corresponding source RTL alongside their synthesized mapped netlists and complete license texts:

- **`basilisk-digital` (SHL-0.51 with LGPL-2.1-or-later `apb_uart`):** redistributes the LGPL-2.1 `source/apb_uart/` corresponding source (`Bender.yml`, `COPYING.LESSER`, `src/apb_uart.sv`, `src/apb_uart_wrap.sv`, `src/reg_uart_wrap.sv`, `src/slib_*.sv`, and `src/uart_*.sv`) alongside full `LGPL-2.1.txt` and `LICENSE-SHL-0.51.txt`.
- **`streaming-gzip-compressor` (GPL-3.0):** redistributes upstream RTL under `source/RTL/` together with the GPL-3.0 synthesis/memory-mapping scripts named in `source/REBUILD.md` (`source/infer.ys`, `source/map_memories.py`, `source/memory.sv`, `source/synth.ys`, `source/cells.ys`, `source/fakeram.cfg`) and full GPL-3.0 text (`licenses/gzip.txt` and `licenses/upstream-notice`).
- **`opencores-ethmac` (LGPL-2.1-or-later):** redistributes upstream RTL under `rtl/` alongside `licenses/ethmac.txt` and full `licenses/LGPL-2.1.txt`.
- **`opencores-vga-lcd` (LGPL-2.1 / BSD-3-Clause):** redistributes upstream RTL under `chipbench/flow/designs/nangate45/vga_lcd/rtl/` alongside full `LGPL-2.1.txt`.
- **`zipcpu-fft2048` (LGPL-3.0-or-later):** redistributes upstream RTL under `rtl/` alongside `LGPL-3.0.tex`, `LGPL-3.0.pdf`, and full `licenses/GPL-3.0.txt` (required alongside LGPL-3.0 per LGPL-3.0 §3(b)/§4(b)).
- **`microwatt-fp64` (Apache-2.0 with LGPL-2.1-or-later peripherals):** packages `reference/microwatt/LICENSE` (Apache-2.0, `antonblanchard/microwatt-mpw5` [`b207c1338364`](https://github.com/antonblanchard/microwatt-mpw5/blob/b207c13383642fce3e79ac8df7f65bca35f90574/LICENSE)) alongside `reference/orfs/LICENSE_BUILD_RUN_SCRIPTS` ([BSD-3-Clause for build and run scripts only](https://github.com/The-OpenROAD-Project/OpenROAD-flow-scripts/blob/bc334a4aa4093a61080a56f4eb50087bd185dd23/LICENSE_BUILD_RUN_SCRIPTS)) for the [OpenROAD-flow-scripts configuration](https://github.com/The-OpenROAD-Project/OpenROAD-flow-scripts/tree/bc334a4aa4093a61080a56f4eb50087bd185dd23/flow/designs/sky130hd/microwatt), redistributes the LGPL-2.1-or-later UART, RAM utility, and JTAG sources under `reference/` with full `licenses/LGPL-2.1.txt`, and retains SKY130 Apache-2.0 notices.
- **`cva6-core` (SHL-0.51):** packages full `licenses/SHL-0.51.txt` and `licenses/Apache-2.0.txt` matching its declared SHL-0.51 license alongside component notices under `licenses/`.

## PDKs

| PDK | Node | Upstream | License |
|---|---|---|---|
| `gf180mcuD` | 180 nm | [Google / GlobalFoundries GF180MCU PDK](https://github.com/google/gf180mcu-pdk) | Apache-2.0 |
| `sky130hd` | 130 nm | [Google / SkyWater SKY130 PDK](https://github.com/google/skywater-pdk) | Apache-2.0 |
| `ihp-sg13g2` | 130 nm BiCMOS | [IHP Open PDK](https://github.com/IHP-GmbH/IHP-Open-PDK) | Apache-2.0 |
| `nangate45` | 45 nm | [Silvaco Si2 FreePDK45 Nangate Open Cell Library](https://foss-eda-tools.googlesource.com/third_party/freepdk45/+/954b16e2fcd52994e9d3c8b5af35b5f91d261889) via [OpenROAD-flow-scripts](https://github.com/The-OpenROAD-Project/OpenROAD-flow-scripts/tree/bc334a4aa4093a61080a56f4eb50087bd185dd23/flow/platforms/nangate45) | Apache-2.0 (contributed code), CC BY 4.0 (contributed docs), original Nangate copyright/license markings on tech LEF and Liberty views, BSD-3-Clause (build/run scripts only) |
| `asap7` | 7 nm FinFET | [ASU ASAP7 PDK](https://github.com/The-OpenROAD-Project/asap7) | BSD-3-Clause |

All 76 `nangate45` workspaces include [`Nangate-SOURCES.txt`](pd/tasks/caliptra-p384-area/environment/workspace/licenses/Nangate-SOURCES.txt), `Nangate-LICENSE`, `Nangate-NOTICE`, `Nangate-ORFS-README`, and `OpenROAD-flow-scripts-LICENSE` (under `technology/licenses/` for `floo-axi-mesh`, `data/scripts/routed/nangate45/notices/` for `swerv-eh1` and `opencores-vga-lcd`, and `licenses/` elsewhere).

## EDA Tools

The pinned agent container image ([pd/index.json](pd/index.json)) bundles open-source EDA tools under their upstream licenses.

| Tool | Upstream | License | Role |
|---|---|---|---|
| OpenROAD | `The-OpenROAD-Project/OpenROAD` | BSD-3-Clause | Floorplanning, placement, CTS, routing, OpenRCX, OpenSTA |
| OpenROAD-flow-scripts | `The-OpenROAD-Project/OpenROAD-flow-scripts` | BSD-3-Clause (build/run scripts only) | Flow scripts |
| Yosys / ABC | `YosysHQ/yosys`, `berkeley-abc/abc` | ISC / MIT | Netlist inspection and equivalence checking |
| KLayout | `KLayout/klayout` | GPL-3.0 | Layout inspection |
