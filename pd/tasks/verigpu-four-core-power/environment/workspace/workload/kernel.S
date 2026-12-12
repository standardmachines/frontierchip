.section .text
.global _start
_start:
  lw t0,-16(zero)
  slli t0,t0,7
  lw t1,32(t0)
  lw t2,544(t0)
  add t3,t1,t2
  slli t1,t1,2
  xor t3,t3,t1
  sw t3,1056(t0)
  addi t3,t3,21
  sw t3,1060(t0)
  li t4,1000000
  sw t3,0(t4)
  sw zero,4(t4)
