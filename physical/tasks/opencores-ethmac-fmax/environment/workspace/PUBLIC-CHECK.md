# Exercise the ASAP7 Ethernet MAC

Run `sh check.sh` from the directory containing the assignment. The command uses the supplied Ethernet RTL, Icarus Verilog and VVP. It writes temporary build products under the system temporary directory.

The checker submits a 60-byte frame through Wishbone, applies DMA wait states, checks every MII transmit nibble and FCS byte, feeds the observed nibbles into the independently clocked receive PHY while transmission is active, and verifies both descriptors and the received bytes in host memory. Completion requires a host DMA acknowledgement while both PHY interfaces are active. The example uses a 2 ns Wishbone clock and independent 40 ns transmit and receive clocks.

The 60 bytes include the Ethernet header and exclude the four FCS bytes. The destination is broadcast, the source is locally administered unicast, and the experimental EtherType is `0x88b5`.
