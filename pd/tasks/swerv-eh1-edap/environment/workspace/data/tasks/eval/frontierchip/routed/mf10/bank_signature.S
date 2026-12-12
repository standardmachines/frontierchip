# Write 64 distinct data words into DCCM, then expose their values over AXI in reverse order.
.option norvc
.section .text
.global _start
_start:
    li t0, 0x59555555
    csrw 0x7c0, t0
    li s0, 0xf0040000
    li s1, 0xd0580000
    li t0, 0x81c64057
    li t1, 0x10203041
    li t2, 64
fill:
    sw t0, 0(s0)
    add t0, t0, t1
    addi s0, s0, 4
    addi t2, t2, -1
    bnez t2, fill
    fence rw,rw
    li t2, 64
readback:
    addi s0, s0, -4
    lw t3, 0(s0)
    sw t3, 0(s1)
    addi t2, t2, -1
    bnez t2, readback
    li t0, 0x53575256
    sw t0, 4(s1)
halt:
    j halt
