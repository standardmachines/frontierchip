// Execute on Basilisk's actual CVA6. Use the cached SPM for CPU conflict loads and
// temporarily disable CVA6 L1D during independent memory initialization and verification.
#include <stdint.h>
#define WORD(address) (*(volatile uint32_t *)(uintptr_t)(address))
#define DMA(offset) (*(volatile uint64_t *)(uintptr_t)(0x01000000u + (offset)))
#define SCRATCH(index) WORD(0x03000000u + 4u * (index))
enum { rounds = 3, words = 384, samples = 96 };
static inline void fence(void) { __asm__ volatile("fence iorw,iorw" ::: "memory"); }

static inline uint32_t pattern(uint32_t index, uint32_t job, uint32_t salt) {
    return (index * 0x9e3779b9u + job * 0x1234567u) ^ (salt + 0x45788321u);
}
static inline unsigned external_base(unsigned bank) {
    return bank == 0 ? 0x80000080u : bank == 1 ? 0x80000140u : 0x80002080u;
}
static inline unsigned external_value(unsigned bank, unsigned column, unsigned seed) {
    return (0x6be90281u * (column + 1u) + 0x7184de35u * (bank + 1u)) ^ seed;
}
#define HALF(address) (*(volatile uint16_t *)(uintptr_t)(address))
static inline unsigned fold(unsigned state, unsigned word) {
    return (state ^ word) * 16777619u;
}
static void emit_word(unsigned word) {
    for (unsigned i = 0; i < 4; i++) {
        unsigned pins = (1u << 10) | ((word >> (i * 8)) & 255u);
        WORD(0x03005014) = pins;
        WORD(0x03005014) = pins | (1u << 11);
        WORD(0x03005014) = pins;
    }
}
__attribute__((noreturn, section(".text.entry"))) void program(void) {
    unsigned control = SCRATCH(3), salt = SCRATCH(8);
    unsigned count = (control & 2u) ? 2u : 3u;
    unsigned sum = 0, mismatch = 0, launches = 0, last = 0;
    unsigned source_hash = 2166136261u, dest_hash = 2166136261u;
    unsigned external[3];
    __asm__ volatile("csrwi 0x7c1,0" ::: "memory");
    WORD(0x40000018) = 13;
    fence();
    WORD(0x4000001c) = 1;
    fence();
    for (unsigned cs = 0; cs < 2; cs++) {
        unsigned reg_addr = 0x80001000u + cs * 0x2000u;
        HALF(reg_addr) = 0x8f17;
        fence();
        if (HALF(reg_addr) != 0x8f17) {
            SCRATCH(2) = 5;
            for (;;)
                __asm__ volatile("wfi");
        }
    }
    WORD(0x4000001c) = 0;
    fence();
    for (unsigned bank = 0; bank < 3; bank++) {
        for (unsigned col = 0; col < 16; col++) {
            WORD(external_base(bank) + 4u * col) = external_value(bank, col, salt);
        }
    }
    fence();
    for (unsigned j = 0; j < 3; j++)
        WORD(0x10001020u + j * 0x2000u) = 0x11111111u * (j + 1u) + salt;
    for (unsigned k = 0; k < rounds; k++) {
        unsigned source = 0x10008040u + 0x800u * k;
        unsigned dest = 0x1000c040u + 0x800u * k;
        WORD(dest - 4) = 0xcafe0010u + k;
        WORD(dest + words * 4) = 0xd00d0020u + k;
        for (unsigned n = 0; n < words; n++) {
            WORD(source + n * 4) = pattern(n, k, salt);
            WORD(dest + n * 4) = ~pattern(n, k, salt);
        }
    }
    fence();
    __asm__ volatile("csrwi 0x7c1,1" ::: "memory");
    fence();
    WORD(0x03005020) = (3u << 10) | 255u;
    WORD(0x03005014) = 1u << 10;
    /* CVA6 performance selector 2 counts actual L1D misses. */
    __asm__ volatile("csrwi 0x323,2; csrw 0xb03,zero" ::: "memory");
    SCRATCH(9) = 0xcaac0001u;
    for (unsigned k = 0; k < rounds; k++) {
        unsigned source = 0x10008040u + 0x800u * k;
        unsigned dest = 0x1000c040u + 0x800u * k;
        DMA(0x00) = source;
        DMA(0x08) = dest + ((control & 1u) && k == 0 ? 8u : 0u);
        DMA(0x10) = 4 * words;
        /* The instantiated ND midend treats zero repetitions as a completed, empty job. */
        DMA(0x48) = 1;
        DMA(0x18) = 2; /* DEBURST: real single-beat AXI transactions */
        fence();
        uint32_t id = DMA(0x28);
        launches++;
        unsigned col = 3u + k;
        unsigned received = WORD(external_base(k) + 4u * col);
        mismatch += received != external_value(k, col, salt);
        external[k] = received;
        for (unsigned pass = 0; pass < samples; pass++) {
            for (unsigned way = 0; way < count; way++)
                sum += WORD(0x10001020u + way * 0x2000u);
        }
        while ((uint32_t)DMA(0x30) != id) {
        }
        last = id;
    }
    fence();
    __asm__ volatile("csrwi 0x7c1,0" ::: "memory");
    fence();
    for (unsigned k = 0; k < rounds; k++) {
        unsigned source = 0x10008040u + 0x800u * k;
        unsigned dest = 0x1000c040u + 0x800u * k;
        for (unsigned n = 0; n < words; n++) {
            unsigned want = pattern(n, k, salt);
            unsigned observed_dst = WORD(dest + n * 4);
            unsigned observed_src = WORD(source + n * 4);
            mismatch += observed_dst != want;
            mismatch += observed_src != want;
            source_hash = fold(source_hash, observed_src);
            dest_hash = fold(dest_hash, observed_dst);
        }
        mismatch += WORD(dest - 4) != 0xcafe0010u + k;
        mismatch += WORD(dest + words * 4) != 0xd00d0020u + k;
    }
    unsigned long hardware_misses;
    __asm__ volatile("csrr %0,0xb03" : "=r"(hardware_misses));
    SCRATCH(10) = (unsigned)hardware_misses;
    emit_word(sum);
    emit_word(source_hash);
    emit_word(dest_hash);
    emit_word(launches);
    for (unsigned k = 0; k < rounds; k++)
        emit_word(external[k]);
    emit_word(mismatch);
    fence();
    WORD(0x03005014) = 0;
    SCRATCH(4) = sum;
    SCRATCH(5) = mismatch;
    SCRATCH(6) = launches;
    SCRATCH(7) = last;
    SCRATCH(9) = 0xcaac0002u;
    fence();
    SCRATCH(2) = (mismatch != 0 ? 3u : 1u);
    for (;;)
        __asm__ volatile("wfi");
}
