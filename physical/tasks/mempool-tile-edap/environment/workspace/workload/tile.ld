/* SPDX-License-Identifier: Apache-2.0 */
ENTRY(_start)
SECTIONS {
  . = 0x1000;
  .text : { *(.text.entry) *(.text .text.*) }
  /* Instruction fetch uses AXI at the boot address. Data above the TCDM
     aperture uses AXI, including these explicitly initialized mailboxes. */
  . = 0x10000;
  .data : { *(.mailbox) *(.rodata .rodata.*) *(.data .data.*) }
}
