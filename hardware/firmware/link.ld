SECTIONS {
  . = 0x00100000;
  .text : { KEEP(*(.vectors)) *(.text*) *(.rodata*) }
  .data : { *(.data*) *(.sdata*) }
  .bss : { *(.bss*) *(.sbss*) }
  _stack_top = 0x00107F00;
}
