# Check the OTBN arithmetic workload

Run the checked workload from the task workspace.

```sh
python3 workload/check.py
```

The checker compiles the supplied gate netlist, standard cells and ten SRAM models with Icarus Verilog. It reads the primary, EDN and OTP periods from `constraints.sdc`. The TileLink host installs the program, starts OTBN and checks its return to idle, error bits, instruction count and 48 data words, including the 512-bit product and modular sum.

A passing run prints `OTBN arithmetic passed (1 job, 31 instructions, 48 checked words)`. To check your own gate netlist exported from OpenROAD, pass it with `--netlist path/to/routed.v`.
