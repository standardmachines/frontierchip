ENTRY(_start)
SECTIONS {
    . = 0xf0000000;
    .text : { *(.text.start) *(.text*) }
    /DISCARD/ : { *(.comment) *(.eh_frame*) *(.note*) }
}
