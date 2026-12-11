# Spectravel Spectrum Burst

Run `python3 workload/check_burst.py` from the public input directory with Icarus Verilog and VVP installed. The command tests the reference RTL and the issued SKY130 gate netlist through the same external Wishbone and streaming pins.

The testbench applies the 22 register writes from the author’s firmware, including the four-frame accumulator setting. It transmits five copies of the 512-byte input frame, counts 2,560 ready/valid input transfers, then deasserts input valid while accepting output. It requires 256 output bytes and compares all 128 little-endian words, in order, against the published spectrum. It rejects unknown handshake signals even while draining, unknown accepted output bytes, a mismatch or a timeout. Success prints `SPECTRAVEL rtl PASS 128` and `SPECTRAVEL mapped PASS 128`.

The continuous-input source replay described in `PUBLIC-CHECK.md` exercises a different condition. With Icarus 13, its gate run encounters an unknown input-ready signal after 2,606 accepted input bytes and 10 output bytes. The collection check covers one complete spectrum for the finite burst.
