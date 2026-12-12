# Fabric Firmware Check

Run `python3 workload/check.py` from the handoff root with Python Unicorn (RV32), Icarus Verilog and vvp installed. For the reference Icarus 13.0 configuration, set `GREYHOUND_IVL_BASE` to a copy of its installed `lib/ivl` directory with the `functor:nodangle` line removed from `vvp.conf`. The checker compiles the supplied gate hierarchy, programs the public SRAM peripheral and executes Greyhound's RV32 program with the fabric servicing its memory-mapped requests.

The seven SRAM banks connect through fourteen vendor SRAM models outside the routed block. The checker writes a distinct word to each bank, performs one warm-up read per bank and verifies the next read before running firmware. A passing run checks all 224 writes, 224 reads and the final UART line. Use `--netlist PATH` to replay another gate representation of the same interface. This is a functional test. The block SDC supplies the physical timing contract.
