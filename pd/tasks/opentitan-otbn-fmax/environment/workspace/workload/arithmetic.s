# Copyright lowRISC contributors (OpenTitan project) and Standard Machines contributors.
# SPDX-License-Identifier: Apache-2.0
#
# DMEM is little endian. Read A, B and MOD at 0, 32 and 64 bytes.
# Store the low/high halves of the 512-bit product and (A+B) mod MOD at 96..191.
.text
addi x2, x0, 2
addi x3, x0, 3
addi x4, x0, 4
bn.lid x2, 0(x0)
bn.lid x3, 32(x0)
bn.lid x4, 64(x0)

bn.mulqacc.z       w2.0, w3.0, 0
bn.mulqacc         w2.1, w3.0, 64
bn.mulqacc.so w5.L, w2.0, w3.1, 64
bn.mulqacc         w2.2, w3.0, 0
bn.mulqacc         w2.1, w3.1, 0
bn.mulqacc         w2.0, w3.2, 0
bn.mulqacc         w2.3, w3.0, 64
bn.mulqacc         w2.2, w3.1, 64
bn.mulqacc         w2.1, w3.2, 64
bn.mulqacc.so w5.U, w2.0, w3.3, 64
bn.mulqacc         w2.3, w3.1, 0
bn.mulqacc         w2.2, w3.2, 0
bn.mulqacc         w2.1, w3.3, 0
bn.mulqacc         w2.3, w3.2, 64
bn.mulqacc.so w6.L, w2.2, w3.3, 64
bn.mulqacc.so w6.U, w2.3, w3.3, 0

bn.wsrw MOD, w4
bn.addm w7, w2, w3
addi x5, x0, 5
addi x6, x0, 6
addi x7, x0, 7
bn.sid x5, 96(x0)
bn.sid x6, 128(x0)
bn.sid x7, 160(x0)
ecall
