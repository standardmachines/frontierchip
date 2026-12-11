# CoralNPU scalar software replay

Run `python3 replay.py` with RISC-V-capable Clang, LLD, LLVM objcopy, Verilator and a C++ compiler on the path. The test assembles the supplied RV32F source, verifies the machine-code digest and loads code and data through the 128-bit AXI slave port. It sets the boot PC and releases the clock gate and reset through the Coral control registers. The program runs a 21-element binary32 dot product using separate rounded multiply and add instructions. A second loop reads input words 12 bytes apart, subtracts an operand and writes every other output word. Two narrow integer stores exercise individual byte lanes. The bench requires the core to assert halt with the fault output low and compares all 800 data bytes against the host result, including inputs and untouched guard lanes. [Google CoralNPU interface](https://github.com/google-coral/coralnpu/blob/f33009468522a4d6f9845884a8c4c694e25c2997/coralnpu_test_utils/core_mini_axi_interface.py)

A physical package can supply the exact firmware assembled by the source builder. Use `--firmware path/to/kernels.bin` to verify its digest and run with Verilator and a C++ compiler. Pass `--seed 29` to exercise another operand set. To test another implementation of the same port interface, pass `--netlist path/to/implementation.v` and repeat `--model path/to/cell-model.v` for each required library. The default simulation uses the source core and its generic TCM behavior. The source directory contains the upstream notices and component licenses. [Source notices](source/NOTICE.txt)

To retain the rebuilt 132-byte firmware and its input and output memory images, run `python3 workload.py --out /path/to/new-directory` with a RISC-V-capable Clang, LLD and LLVM objcopy. Use `--clang`, `--linker` and `--objcopy` to select the tools. The architecture is RV32IMF with the ILP32F ABI. The code starts at PC zero, uses the DTCM window at 0x10000 and terminates with the Coral machine-pause instruction used by Google's startup code. [Upstream startup](https://github.com/google-coral/coralnpu/blob/f33009468522a4d6f9845884a8c4c694e25c2997/toolchain/crt/coralnpu_start.S)

The instruction loader writes 13 AXI beats. The first 132 bytes contain the assembled program. RISC-V NOPs fill the rest of the final program beat and four following beats that the instruction port can fetch while the pause instruction retires. The workload record contains separate digests for the executable and the bytes sent over AXI.

## Rebuilding the scalar RTL

Google's generator emits the scalar, floating-point-enabled AXI configuration. The build uses Scala 2.13.11, Chisel 7.0.0-RC1, firtool 1.114.0 and OpenJDK 17. The input declaration pins each source file, the 34 SystemVerilog resources, the three upstream floating-point patches and the compiler packages. The build selects PULP's complete licensed leading-zero counter before Chisel elaborates the design. [Google scalar target](https://github.com/google-coral/coralnpu/blob/f33009468522a4d6f9845884a8c4c694e25c2997/hdl/chisel/src/coralnpu/BUILD) · [Pinned inputs](generator/inputs.json)

From this directory, run the following command with a fresh output path and an OpenJDK 17 executable. The pinned compiler archive contains macOS and x86-64 Linux executables. On Apple Silicon, install the x86-64 runtime for the macOS executable. Exact reproduction has been tested on macOS.

```sh
python3 generator/rebuild.py --java /path/to/jdk/bin/java --cache /path/to/coral-cache --out /path/to/new-build
```

On first use the builder downloads the pinned archives into the cache. Add `--offline` to require every archive locally. The compiler writes `rtl/CoreMiniAxi.sv`. The builder checks the issued source digest before writing `emission.json`. The supplied source was emitted on macOS with Temurin 17.0.13+11. Run `python3 replay.py --netlist /path/to/new-build/rtl/CoreMiniAxi.sv` to execute the checked software on a fresh emission.
