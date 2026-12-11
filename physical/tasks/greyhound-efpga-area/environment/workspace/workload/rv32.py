"""Execute the RV32I, compressed integer and mtvec instructions used by Greyhound's firmware."""

from collections.abc import Callable
from functools import lru_cache

MASK = (1 << 32) - 1


def signed(value: int, width: int) -> int:
    sign = 1 << (width - 1)
    return (value ^ sign) - sign


def gather(word: int, positions: tuple[int, ...]) -> int:
    """Read the scattered immediate bits in their architectural MSB-to-LSB order."""
    value = 0
    for bit in positions:
        value = (value << 1) | (word >> bit & 1)
    return value


# Decoded operands are operation, destination, first source, second source and immediate.
@lru_cache(maxsize=8192)
def decode(w: int) -> tuple[str, int, int, int, int]:
    if w & 3 != 3:
        return compressed(w)
    op, rd, kind = w & 127, w >> 7 & 31, w >> 12 & 7
    a, b, upper = w >> 15 & 31, w >> 20 & 31, w >> 25
    imm = signed(w >> 20, 12)
    if op == 0x37:
        return "lui", rd, 0, 0, w & 0xFFFFF000
    if op == 0x17:
        return "auipc", rd, 0, 0, w & 0xFFFFF000
    if op == 0x6F:
        offset = (
            ((w >> 31) << 20) | (w & 0xFF000) | (w >> 9 & 0x800) | (w >> 20 & 0x7FE)
        )
        return "jal", rd, 0, 0, signed(offset, 21)
    if op == 0x67 and kind == 0:
        return "jalr", rd, a, 0, imm
    if op == 0x63 and kind in (0, 1, 4, 5, 6, 7):
        offset = ((w >> 31) << 12) | ((w >> 7 & 1) << 11) | (upper & 63) << 5 | rd & 30
        return (
            ("beq", "bne", "", "", "blt", "bge", "bltu", "bgeu")[kind],
            0,
            a,
            b,
            signed(offset, 13),
        )
    if op == 3 and kind in (0, 1, 2, 4, 5):
        return ("lb", "lh", "lw", "", "lbu", "lhu")[kind], rd, a, 0, imm
    if op == 0x23 and kind < 3:
        return ("sb", "sh", "sw")[kind], 0, a, b, signed((upper << 5) | rd, 12)
    operations = ("add", "sll", "slt", "sltu", "xor", "srl", "or", "and")
    if op == 0x13:
        if kind not in (1, 5):
            return operations[kind] + "i", rd, a, 0, imm
        if upper == 0 or (upper == 32 and kind == 5):
            return ("sra" if upper else operations[kind]) + "i", rd, a, 0, b
    if op == 0x33:
        if upper == 0:
            return operations[kind], rd, a, b, 0
        if upper == 32 and kind in (0, 5):
            return ("sub" if kind == 0 else "sra"), rd, a, b, 0
    if op == 0x73 and kind == 1 and w >> 20 == 0x305:
        return "mtvec", rd, a, 0, 0
    raise ValueError(f"unsupported firmware instruction {w:#010x}")


def compressed(w: int) -> tuple[str, int, int, int, int]:
    """Decode the RV32C integer formats defined in the RISC-V unprivileged ISA."""
    quad, kind = w & 3, w >> 13
    rd, rs = w >> 7 & 31, w >> 2 & 31
    a, b = 8 + (rd & 7), 8 + (rs & 7)
    immediate = signed(((w >> 12 & 1) << 5) | rs, 6)
    if quad == 0:
        if kind == 0:
            offset = gather(w, (10, 9, 8, 7, 12, 11, 5, 6)) << 2
            if offset:
                return "addi", b, 2, 0, offset
        if kind in (2, 6):
            offset = gather(w, (5, 12, 11, 10, 6)) << 2
            return ("lw", b, a, 0, offset) if kind == 2 else ("sw", 0, a, b, offset)
    if quad == 1:
        if kind == 0:
            return "addi", rd, rd, 0, immediate
        if kind == 2:
            return "addi", rd, 0, 0, immediate
        if kind == 3 and immediate:
            if rd == 2:
                offset = signed(gather(w, (12, 4, 3, 5, 2, 6)) << 4, 10)
                return "addi", 2, 2, 0, offset
            if rd:
                return "lui", rd, 0, 0, immediate << 12
        if kind in (1, 5):
            offset = signed(gather(w, (12, 8, 10, 9, 6, 7, 2, 11, 5, 4, 3)) << 1, 12)
            return "jal", int(kind == 1), 0, 0, offset
        if kind in (6, 7):
            offset = signed(gather(w, (12, 6, 5, 2, 11, 10, 4, 3)) << 1, 9)
            return ("beq" if kind == 6 else "bne"), 0, a, 0, offset
        if kind == 4:
            mode = w >> 10 & 3
            if mode < 2 and not w & 0x1000:
                return ("srli" if mode == 0 else "srai"), a, a, 0, rs
            if mode == 2:
                return "andi", a, a, 0, immediate
            if mode == 3 and not w & 0x1000:
                return ("sub", "xor", "or", "and")[w >> 5 & 3], a, a, b, 0
    if quad == 2:
        if kind == 0 and not w & 0x1000:
            return "slli", rd, rd, 0, rs
        if kind == 2 and rd:
            return "lw", rd, 2, 0, gather(w, (3, 2, 12, 6, 5, 4)) << 2
        if kind == 6:
            return "sw", 0, 2, rs, gather(w, (8, 7, 12, 11, 10, 9)) << 2
        if kind == 4:
            link = w >> 12 & 1
            if not rs and rd:
                return "jalr", link, rd, 0, 0
            if rs:
                return "add", rd, (rd if link else 0), rs, 0
    raise ValueError(f"unsupported compressed firmware instruction {w:#06x}")


class Cpu:
    def __init__(
        self, read: Callable[[int, int], int], write: Callable[[int, int, int], None]
    ) -> None:
        self.read = read
        self.write = write
        self.reg = [0] * 32
        self.pc = 0x80
        self.mtvec = 0

    def step(self) -> None:
        pc = self.pc
        word = self.read(pc, 2)
        length = 4 if word & 3 == 3 else 2
        if length == 4:
            word |= self.read(pc + 2, 2) << 16
        op, rd, rs1, rs2, immediate = decode(word)
        a, b = self.reg[rs1], self.reg[rs2]
        next_pc = pc + length
        value = 0
        if op in {"jal", "jalr"}:
            value = next_pc
            next_pc = pc + immediate if op == "jal" else (a + immediate) & ~1
        elif op.startswith("b"):
            taken = {
                "beq": a == b,
                "bne": a != b,
                "blt": signed(a, 32) < signed(b, 32),
                "bge": signed(a, 32) >= signed(b, 32),
                "bltu": a < b,
                "bgeu": a >= b,
            }[op]
            if taken:
                next_pc = pc + immediate
        elif op in {"sb", "sh", "sw"}:
            size = {"sb": 1, "sh": 2, "sw": 4}[op]
            self.write((a + immediate) & MASK, size, b & ((1 << (8 * size)) - 1))
        elif op in {"lb", "lh", "lw", "lbu", "lhu"}:
            size = {"lb": 1, "lh": 2, "lw": 4, "lbu": 1, "lhu": 2}[op]
            value = self.read((a + immediate) & MASK, size)
            if op in {"lb", "lh"}:
                value = signed(value, 8 * size)
        elif op == "mtvec":
            value, self.mtvec = self.mtvec, a
        elif op == "lui":
            value = immediate
        elif op == "auipc":
            value = pc + immediate
        else:
            if op.endswith("i"):
                op, b = op[:-1], immediate & MASK
            match op:
                case "add":
                    value = a + b
                case "sub":
                    value = a - b
                case "and":
                    value = a & b
                case "or":
                    value = a | b
                case "xor":
                    value = a ^ b
                case "sll":
                    value = a << (b & 31)
                case "srl":
                    value = a >> (b & 31)
                case "sra":
                    value = signed(a, 32) >> (b & 31)
                case "slt":
                    value = int(signed(a, 32) < signed(b, 32))
                case "sltu":
                    value = int(a < b)
                case _:
                    raise ValueError(f"unsupported firmware operation {op}")
        if rd:
            self.reg[rd] = value & MASK
        self.pc = next_pc & MASK
