# Streaming gzip round-trip check

Run the public diagnostic from the handoff root.

```sh
python3 workload/check.py
```

Icarus runs the reference RTL with input gaps and sink backpressure. The check captures every accepted output byte, separates members at their AXI-stream packet boundaries and decompresses them with Python’s gzip and zlib libraries. It compares the recovered periodic, sparse and pseudorandom inputs byte by byte and checks their CRC32, ISIZE, Huffman mode and active simulation interval.

The separate gate-replay bench in `members/tb.sv` checks the same encoded bytes and records the full DUT waveform. Compile the mapped netlist with `cells.v` and `fakeram45_2048x39.v` to run it.
