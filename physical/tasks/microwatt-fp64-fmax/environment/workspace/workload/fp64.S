/* Check rounded binary64 products through cacheable SRAM, then report via GPIO. */
.section .text.start,"ax"
.globl _start
_start:
    mfmsr   3
    ori     3, 3, 0x2000
    mtmsrd  3
    isync

    /* Start with the binary64 bit pattern for 1.0. */
    li      6, 1023
    sldi    6, 6, 52
    addi    7, 6, 1
    addi    8, 6, -2
    li      9, 0x100
    std     7, 0(9)
    std     8, 8(9)
    lfd     1, 0(9)
    lfd     2, 8(9)
    fmul    3, 1, 1
    fmul    4, 1, 2
    stfd    3, 16(9)
    stfd    4, 24(9)
    sync

    /* (1+2^-52)^2 rounds to 1+2^-51; (1+2^-52)(1-2^-52) rounds to 1. */
    addi    7, 6, 2
    ld      10, 16(9)
    ld      11, 24(9)
    cmpd    10, 7
    bne     failed
    cmpd    11, 6
    bne     failed

    /* The public SPI/GPIO board derives this signature from its input pins. */
    li      3, 0
    oris    3, 3, 0xc000
    ori     3, 3, 0x7000
    li      4, 4
    lwzcix  6, 3, 4
    srwi    6, 6, 16
    mulli   6, 6, 29
    addi    6, 6, 16
    andi.   6, 6, 0x3fff
    ori     6, 6, 0x4000
    b       report
failed:
    li      3, 0
    oris    3, 3, 0xc000
    ori     3, 3, 0x7000
    li      6, 0x3fff
report:
    li      4, 8
    li      5, 0x7fff
    stwcix  5, 3, 4
    stwcix  6, 0, 3
halt:
    b       halt
