#include <stdint.h>

extern uint32_t _stack_top;
extern uint32_t _data_load;
extern uint32_t _data_start;
extern uint32_t _data_end;
extern uint32_t _bss_start;
extern uint32_t _bss_end;
extern int main(void);
extern void IP_IRQHandler(void);

void Reset_Handler(void);

static void Default_Handler(void)
{
    volatile uint32_t *const mailbox = (volatile uint32_t *)0x20000000u;
    __asm volatile("cpsid i" ::: "memory");
    mailbox[0] = 0xbad0000fu;
    __asm volatile("dsb" ::: "memory");
    for (;;) {
        __asm volatile("wfi");
    }
}

// Initial MSP, reset, the fourteen remaining core exceptions, then external IRQ0.
__attribute__((used, section(".vectors")))
const uintptr_t vectors[17] = {
    (uintptr_t)&_stack_top,
    (uintptr_t)Reset_Handler,
    (uintptr_t)Default_Handler, (uintptr_t)Default_Handler,
    (uintptr_t)Default_Handler, (uintptr_t)Default_Handler,
    (uintptr_t)Default_Handler, (uintptr_t)Default_Handler,
    (uintptr_t)Default_Handler, (uintptr_t)Default_Handler,
    (uintptr_t)Default_Handler, (uintptr_t)Default_Handler,
    (uintptr_t)Default_Handler, (uintptr_t)Default_Handler,
    (uintptr_t)Default_Handler, (uintptr_t)Default_Handler,
    (uintptr_t)IP_IRQHandler
};

void Reset_Handler(void)
{
    uint32_t *destination;
    const uint32_t *source = &_data_load;
    __asm volatile("cpsid i" ::: "memory");
    for (destination = &_data_start; destination < &_data_end;) {
        *destination++ = *source++;
    }
    for (destination = &_bss_start; destination < &_bss_end;) {
        *destination++ = 0u;
    }
    (void)main();
    Default_Handler();
}
