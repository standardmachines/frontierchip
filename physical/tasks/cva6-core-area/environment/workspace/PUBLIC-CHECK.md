# Run the CVA6 boot check

From the assignment directory, boot the supplied RV32 program on the reference RTL with Verilator.

```sh
python3 workload/replay.py --work /tmp/cva6-boot --jobs 2
```

The program checks multiply, signed and unsigned loads, byte and halfword stores, console output and exit status. The testbench prints `CVA6_BOOT_PASS` with cycle and memory-transaction counts after successful termination. For a gate-level check, append `--netlist design/mapped.v` and use a fresh work directory.
