// SPDX-License-Identifier: Apache-2.0
// Four harts multiply an 8 by 8 integer matrix in the local scratchpad.
// Each hart initializes and computes two rows. Core zero checks all 64 words.
#include <stdint.h>

enum { N = 8, HARTS = 4 };
static volatile int32_t *const a = (volatile int32_t *)0x100;
static volatile int32_t *const b = (volatile int32_t *)0x300;
static volatile int32_t *const c = (volatile int32_t *)0x500;
static volatile uint32_t arrived[2][HARTS] __attribute__((section(".mailbox"))) = {{0}};
static volatile uint32_t *const console = (volatile uint32_t *)0x10000000;
static volatile uint32_t *const exit_code = (volatile uint32_t *)0x10000008;

static void barrier(unsigned phase, unsigned hart) {
  __asm__ volatile("fence rw,rw" ::: "memory");
  arrived[phase][hart] = 1;
  for (unsigned other = 0; other < HARTS; ++other) {
    while (arrived[phase][other] == 0) {}
  }
  __asm__ volatile("fence rw,rw" ::: "memory");
}

void tile_main(unsigned hart) {
  for (int row = (int)hart; row < N; row += HARTS) {
    for (int col = 0; col < N; ++col) {
      a[N * row + col] = 3 * row - 2 * col + 1;
      b[N * row + col] = 2 * row + col - 5 + (row ^ col);
    }
  }
  barrier(0, hart);
  for (int row = (int)hart; row < N; row += HARTS) {
    for (int col = 0; col < N; ++col) {
      int32_t sum = 0;
      for (int k = 0; k < N; ++k) sum += a[N * row + k] * b[N * k + col];
      c[N * row + col] = sum;
    }
  }
  barrier(1, hart);
  if (hart == 0) {
    uint32_t checksum = 0x811c9dc5u;
    for (int i = 0; i < N * N; ++i) checksum = (checksum ^ (uint32_t)c[i]) * 0x01000193u;
    for (int shift = 28; shift >= 0; shift -= 4) {
      unsigned digit = (checksum >> shift) & 15u;
      *console = digit < 10 ? '0' + digit : 'a' + digit - 10;
    }
    *console = '\n';
    // The aligned 16-word stripe visits every TCDM bank. A byte store must
    // preserve the other 24 bits even when neighboring lanes initially differ.
    int invalid = checksum != EXPECTED_CHECKSUM;
    volatile uint32_t *const stripe = (volatile uint32_t *)0x700;
    for (unsigned bank = 0; bank < 16; ++bank) {
      volatile uint8_t *bytes = (volatile uint8_t *)&stripe[bank];
      uint32_t expected = 0xa5193cf0u ^ (bank * 0x01010101u);
      stripe[bank] = expected;
      for (unsigned lane = 0; lane < 4; ++lane) {
        uint8_t value = (uint8_t)(bank * 5 + lane);
        bytes[lane] = value;
        unsigned shift = 8 * lane;
        expected = (expected & ~(0xffu << shift)) | ((uint32_t)value << shift);
        if (stripe[bank] != expected) invalid = 1;
      }
    }
    *exit_code = (uint32_t)invalid;
  }
}
