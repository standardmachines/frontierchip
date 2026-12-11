/* Bare-metal PowerISA GPIO, multiply and SRAM exercise. */
.section .text.start,"ax"
.globl _start
_start:
    li      3, 0
    oris    3, 3, 0xc000
    ori     3, 3, 0x7000
    li      4, 8
    li      5, 0x7fff
    stwcix  5, 3, 4
    li      4, 4
    lwzcix  6, 3, 4
    srwi    6, 6, 16
    li      7, 29
    mulld   8, 6, 7
    addi    8, 8, 7
    sldi    14, 8, 48
    or      8, 8, 14
    li      9, 0x100
    stdcix  8, 0, 9
    xori    10, 8, 0x4567
    li      13, 0x300
    stdcix  10, 0, 13
    sync
    ldcix   11, 0, 13
    ldcix   12, 0, 9
    cmpd    11, 10
    bne     failed
    cmpd    12, 8
    bne     failed
    addi    12, 12, 9
    andi.   12, 12, 0x3fff
    ori     12, 12, 0x4000
    stwcix  12, 0, 3
halt:
    b       halt
failed:
    li      12, 0x3fff
    stwcix  12, 0, 3
    b       halt
