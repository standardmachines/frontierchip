# CV32A65X public boot check: instruction fetches use cached ROM and data uses uncached RAM.
.option norvc
.section .text
.globl _start
_start:
    lui s0, 0x40000
    lui s1, 0x10000
    li t0, 0x11223344
    sw t0, 0(s0)
    li t0, 0x55667788
    sw t0, 4(s0)
    li t0, 0xe5
    sb t0, 1(s0)
    li t0, 0xfeed
    sh t0, 6(s0)
    fence rw,rw
    lw t0, 0(s0)
    li t1, 0x1122e544
    bne t0, t1, failed
    lw t0, 4(s0)
    li t1, 0xfeed7788
    bne t0, t1, failed
    lb t0, 1(s0)
    li t1, -27
    bne t0, t1, failed
    lhu t0, 6(s0)
    li t1, 0xfeed
    bne t0, t1, failed
    li t0, 17
    li t1, 13
    mul t2, t0, t1
    li t1, 221
    bne t2, t1, failed
    li t0, 'o'
    sw t0, 0(s1)
    li t0, 'k'
    sw t0, 0(s1)
    li t0, 10
    sw t0, 0(s1)
    sw zero, 8(s1)
    j stopped
failed:
    li t0, 1
    sw t0, 8(s1)
stopped:
    j stopped
