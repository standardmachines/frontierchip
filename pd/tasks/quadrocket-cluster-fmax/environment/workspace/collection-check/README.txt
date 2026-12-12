Run `make check` in the issued workspace, or `python3 collection-check/rtl.py`.
Icarus Verilog boots the original RV64 program on the four emitted Rocket harts
with the issued SRAM adapters and models. The uncore, serial TileLink and JTAG
clocks have periods of 2, 10 and 80 ns. The board reads back the counter,
payload and four per-hart sums after 128 coherent handoffs, then checks the
observed JTAG IDCODE and DTMCS. Progress is measured in uncore cycles.

To exercise the mapped standard cells and SRAMs on the same test board, run
`python3 collection-check/check.py`. Gate compilation and simulation take longer.
