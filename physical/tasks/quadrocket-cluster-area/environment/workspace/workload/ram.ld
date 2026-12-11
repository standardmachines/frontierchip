OUTPUT_ARCH(riscv)
ENTRY(_start)
SECTIONS {
    . = 0x80000000;
    .text : { *(.text .text.*) }
    .rodata ALIGN(4096) : { *(.rodata .rodata.*) }
    .data ALIGN(64) : { *(.data .data.*) }
    .bss ALIGN(64) : { *(.bss .bss.* COMMON) }
}
