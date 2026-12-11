# MemPool public workload

Run the check from the root of the handoff with Verilator, Python 3 and a C++ compiler installed.

```sh
python3 workload/check.py
```

Four Snitch harts execute the supplied RV32 program. Each hart computes two rows of an 8×8 signed matrix product in the shared scratchpad. Hart zero reads all 64 results, sends their checksum to the AXI console and checks all four byte-write lanes in a stripe of 16 scratchpad words before reporting its exit status. The check compares the console output with the independently computed checksum in `workload/compiled/expected.json`.

The block-closure check also drives two simultaneous remote requesters through the north and east TCDM ports. Each writes 32 words to one bank and reads the other requester’s words. The check compares the returned values and transaction metadata under response backpressure and requires at least one arbitration stall.
