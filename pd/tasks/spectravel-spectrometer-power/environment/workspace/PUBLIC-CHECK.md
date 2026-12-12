# Spectravel spectrum replay

Run `python3 workload/replay.py` from the public input directory with Icarus Verilog and VVP installed. The command runs the reference RTL and the supplied `mapped/netlist.v` against the same Wishbone writes and sample stream. To run one implementation, pass `rtl` or `mapped`.

The testbench sets up the four-frame accumulator through the original 22 register writes, repeats the 512-byte source frame at the streaming pins, and checks every byte accepted at the output. It rejects unknown handshake signals, unknown output bytes and mismatched words and aborts after 30,000 clock edges. The driver requires a successful simulator exit, all 128 output words in order matching the published values, and a final completion marker. The two success lines are `SPECTRAVEL rtl PASS 128` and `SPECTRAVEL mapped PASS 128`.
