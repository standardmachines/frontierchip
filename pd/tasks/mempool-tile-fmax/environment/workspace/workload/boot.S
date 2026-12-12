// SPDX-License-Identifier: Apache-2.0
// Give each of the tile's four harts a distinct local stack.
.section .text.entry,"ax",@progbits
.globl _start
_start:
  csrr a0, mhartid
  andi a0, a0, 3
  li sp, 0xc00
  slli t0, a0, 8
  sub sp, sp, t0
  call tile_main
1: j 1b
