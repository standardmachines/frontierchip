ENTRY(program)
SECTIONS {
    . = 0x10006000;
    .text : { KEEP(*(.text.entry)) *(.text*) }
    .rodata : { *(.rodata*) *(.srodata*) }
    .data : { *(.data*) *(.sdata*) }
    .bss : { *(.bss*) *(.sbss*) }
    ASSERT(. < 0x10008000, "program overlaps DMA source")
}
