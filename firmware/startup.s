.section .init

.global _start
.global Reset_Handler

_start:
Reset_Handler:

    la sp, _stack_top

    call main

1:
    j 1b
