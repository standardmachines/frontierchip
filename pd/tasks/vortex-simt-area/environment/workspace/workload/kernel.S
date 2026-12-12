/* One 16-thread CTA runs on four physical warps. Addresses refer to the test memory map. */
    .section .text
    .option norvc
    .globl _start
_start:
    csrr    s0, 0xcc0              /* VX_CSR_THREAD_ID */
    csrr    s1, 0xcc1              /* VX_CSR_WARP_ID */
    slli    s2, s1, 2
    add     s2, s2, s0             /* global lane */
    slli    s3, s2, 2
    lui     a0, 0x18               /* cached input banks at 0x18000 */
    add     a1, a0, s3
    lw      t0, 0(a1)
    lw      t1, 64(a1)
    add     s4, t0, t1
    lui     a3, 0xe                /* uncached output window at 0xe000 */
    add     a4, a3, s3
    sw      s4, 0(a4)

    /* Split on a lane-varying predicate. Each arm gathers a different index. */
    andi    t0, s2, 1
    .insn r 0x0b, 2, 0, s5, t0, x0
    beqz    t0, .Leven
    slli    t1, s2, 1
    add     t1, t1, s2
    addi    t1, t1, 1
    andi    t1, t1, 15
    slli    t1, t1, 2
    add     t1, t1, a0
    lw      s6, 64(t1)
    xor     s6, s6, s4
    j       .Lreconverge
.Leven:
    li      t1, 15
    sub     t1, t1, s2
    slli    t1, t1, 2
    add     t1, t1, a0
    lw      s6, 0(t1)
    add     s6, s6, s4
.Lreconverge:
    .insn r 0x0b, 3, 0, x0, s5, x0
    sw      s6, 64(a4)
    /* All four warps rendezvous after banking their distinct gathered values. */
    csrr    s7, 0xfc3              /* VX_CSR_LOCAL_MEM_BASE */
    add     t0, s7, s3
    sw      s6, 0(t0)
    .insn r 0x0b, 7, 0, x0, x0, x0
    li      t0, 4
    .insn r 0x0b, 4, 0, x0, x0, t0
    li      t0, 0
    li      t1, 0
.Lreduce:
    add     t2, t0, s2
    andi    t2, t2, 15
    slli    t2, t2, 2
    add     t2, t2, s7
    lw      t3, 0(t2)
    add     t1, t1, t3
    addi    t0, t0, 1
    li      t2, 16
    bltu    t0, t2, .Lreduce
    sw      t1, 128(a4)
    /* Return shape and hardware identity separately for every lane. */
    csrr    t0, 0xfc0              /* VX_CSR_NUM_THREADS */
    csrr    t1, 0xfc1              /* VX_CSR_NUM_WARPS */
    csrr    t2, 0xfc2              /* VX_CSR_NUM_CORES */
    slli    t0, t0, 20
    slli    t1, t1, 16
    slli    t2, t2, 12
    or      t0, t0, t1
    or      t0, t0, t2
    slli    t1, s1, 4
    or      t0, t0, t1
    or      t0, t0, s0
    sw      t0, 192(a4)
    .insn r 0x0b, 7, 0, x0, x0, x0
    .insn r 0x0b, 0, 0, x0, x0, x0
