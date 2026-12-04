ENTRY(Reset_Handler)

MEMORY
{
    ROM (rx)  : ORIGIN = 0x00000000, LENGTH = 64K
    RAM (rwx) : ORIGIN = 0x20000010, LENGTH = 64K - 16
}

_stack_top = ORIGIN(RAM) + LENGTH(RAM);

SECTIONS
{
    .vectors : ALIGN(128)
    {
        KEEP(*(.vectors))
    } > ROM

    .text : ALIGN(4)
    {
        *(.text*)
        *(.rodata*)
    } > ROM

    .data : ALIGN(4)
    {
        _data_start = .;
        *(.data*)
        . = ALIGN(4);
        _data_end = .;
    } > RAM AT > ROM
    _data_load = LOADADDR(.data);

    .bss (NOLOAD) : ALIGN(4)
    {
        _bss_start = .;
        *(.bss*)
        *(COMMON)
        . = ALIGN(4);
        _bss_end = .;
    } > RAM

    /DISCARD/ : { *(.comment) *(.note*) *(.ARM.exidx*) *(.ARM.extab*) }
}

ASSERT(_bss_end <= _stack_top - 1024, "Reserve at least 1 KiB for the stack")
