# RISCBoy-180 graphics replay

From the public project root, run the following command with Python 3.12, cocotb 2.0.1, PyYAML, Icarus Verilog, Make and the RISC-V GNU bare-metal toolchain on PATH. The upstream firmware Makefile invokes `riscv32-unknown-elf-gcc`, `objcopy` and `objdump` with the same prefix. Its startup assembler requires Zilsd and Zclsd, and the firmware uses a C23-compatible compiler.

```sh
python3 workload/check.py
```

The runner compiles and loads three programs into external SRAM, starts the CPU through the 20 MHz debug link and clocks the console at 24 MHz. It checks the debug-UART completion and every LCD tag and data byte during full-width scanlines, palette rewrite and two-axis pixel doubling. After all three cases pass, the final line is

```text
PASS 3 graphics programs, 2304 pixels, 4608 tagged LCD transfers
```
