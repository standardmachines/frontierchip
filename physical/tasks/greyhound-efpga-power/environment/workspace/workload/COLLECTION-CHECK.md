# Greyhound firmware check

Run `make check` from the workspace root. The check compiles the issued mapped fabric and fourteen vendor SRAM models with Icarus, programs the fabric with the 3,746-word SRAM bitstream, and starts the upstream RV32 firmware at address `0x80`.

The firmware writes and reads 32 words in each of seven banks. Every read comes from the running gate simulation and can change the firmware's UART result. The checker verifies all 448 application transactions, the peripheral-mode write and the UART line `Ok!`. Before starting the firmware it writes one distinct marker per bank, performs the warm-up reads and checks all seven markers.

For a different gate netlist with the same interface, run `python3 workload/collection_check.py --netlist PATH`. The checker uses the installed Icarus compiler and runtime with a temporary copy of the VVP profile that omits `functor:nodangle`. The supplied Python interpreter executes the original linked bytes in `workload/access_peripheral_sram.hex`. The firmware, bitstream and source revisions are identified in `source/sources.json`. [Upstream SRAM firmware](https://github.com/mole99/greyhound-ihp-v1/tree/3a31c932639cea8188fd75012f038e7c2a1efb8b/firmware/access_peripheral_sram)
