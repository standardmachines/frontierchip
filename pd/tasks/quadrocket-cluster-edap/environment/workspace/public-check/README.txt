Run the mapped QuadRocket coherence program from the workspace root with Icarus Verilog and vvp on PATH.

python3 public-check/check.py

The four harts exchange a shared cache line 128 times. The board reads back the shared line and four per-hart signatures over serial TileLink, and scans IDCODE and DTMCS on the JTAG pins. The final two lines report the checked hardware observations.
