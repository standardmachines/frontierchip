// Four harts take turns updating one shared cache line and read disjoint streams.
// The pinned Chipyard boot ROM supplies the hart ID in a0 at the program entry.
.section .text
.globl _start
_start:
    li t0, 4
    bgeu a0, t0, parked
    la s0, shared_line
    la s1, streams
    slli t0, a0, 14
    add s1, s1, t0
    la s2, hart_sums
    slli t0, a0, 6
    add s2, s2, t0
    mv s3, a0                    // Sequence number for this hart's next turn.
    li s4, 0                     // Running streamed sum.
    li s5, 0                     // Round number.

turn:
    ld t0, 0(s0)
    bne t0, s3, turn
    fence r, rw
    li t0, 8
stream:
    ld t1, 0(s1)
    add s4, s4, t1
    addi s1, s1, 64
    addi t0, t0, -1
    bnez t0, stream
    ld t1, 8(s0)
    slli t2, t1, 1
    add t1, t1, t2
    add t1, t1, a0
    add t1, t1, s5
    sd t1, 8(s0)
    sd s4, 0(s2)
    fence rw, w
    addi t0, s3, 1
    sd t0, 0(s0)
    addi s5, s5, 1
    addi s3, s3, 4
    li t0, 32
    bltu s5, t0, turn
    li t0, 3
    bne a0, t0, parked
    // The last owner observes every hart's published result before releasing HTIF.
    fence rw, r
    li t3, 3
    ld t1, 8(s0)
    li t2, 6306323320912633793
    bne t1, t2, complete
    la t0, hart_sums
    la t1, expected_sums
    li t2, 4
compare_hart:
    ld t4, 0(t0)
    ld t5, 0(t1)
    bne t4, t5, complete
    addi t0, t0, 64
    addi t1, t1, 8
    addi t2, t2, -1
    bnez t2, compare_hart
    li t3, 1
complete:
    la t0, tohost
    fence rw, w
    sd t3, 0(t0)
.globl parked
parked:
    j parked

.section .data
.balign 64
.globl shared_line, begin_signature, end_signature
begin_signature:
shared_line:
    .dword 0, 1                  // Next sequence number and initial payload.
    .zero 48
.globl hart_sums
hart_sums:
    .zero 256
end_signature:

.balign 64
.globl tohost
tohost: .dword 0
.balign 64
.globl fromhost
fromhost: .dword 0

.section .rodata
.balign 64
.globl streams
streams:
    .set index, 0
    .rept 1024
    .dword (index * 37 + 19) ^ (index << 7)
    .zero 56
    .set index, index + 1
    .endr

.balign 8
expected_sums:
    .dword 3958400, 11888256, 20774528, 26769024
