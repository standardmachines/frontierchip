/* Scalar RV32F kernels for the public 8 KiB ITCM / 32 KiB DTCM system. */
.section .text
.globl _start
_start:
    li      s0, 0x10000
    addi    t0, s0, 0
    addi    t1, s0, 256
    li      t2, 21
    fmv.w.x ft0, zero
dot:
    flw     ft1, 0(t0)
    flw     ft2, 0(t1)
    fmul.s  ft3, ft1, ft2, rne
    fadd.s  ft0, ft0, ft3, rne
    addi    t0, t0, 12
    addi    t1, t1, 4
    addi    t2, t2, -1
    bnez    t2, dot
    fsw     ft0, 768(s0)

    addi    t0, s0, 0
    addi    t1, s0, 256
    addi    t3, s0, 512
    li      t2, 21
stride:
    flw     ft1, 0(t0)
    flw     ft2, 0(t1)
    fsub.s  ft3, ft1, ft2, rne
    fsw     ft3, 0(t3)
    addi    t0, t0, 12
    addi    t1, t1, 4
    addi    t3, t3, 8
    addi    t2, t2, -1
    bnez    t2, stride

    /* These exercise different byte lanes in the result's final beat. */
    li      t0, 0x57
    sb      t0, 773(s0)
    li      t0, 0x3b61
    sh      t0, 778(s0)
    /* Coral's machine-pause instruction retires with halted high and fault low. */
    .word   0x08000073
