#include <stdint.h>

enum {
    REG_ID = 0x00u,
    REG_A = 0x04u,
    REG_B = 0x08u,
    REG_CONTROL = 0x0cu,
    REG_STATUS = 0x10u,
    REG_RESULT = 0x14u,
    REG_PENDING = 0x18u,
    START = 1u,
    IRQ_ENABLE = 2u,
    DONE = 2u,
    MMIO_POLL_LIMIT = 10000u,
    IRQ_POLL_LIMIT = 100000u
};

typedef struct {
    volatile uint32_t verdict;
    volatile uint32_t irq_count;
    volatile uint32_t result;
    volatile uint32_t stage;
} Mailbox;

static Mailbox *const mailbox = (Mailbox *)0x20000000u;

// This is the reference IP's HAL boundary, not the user's production HAL.
static uint32_t ip_read(uint32_t offset)
{
    return *(volatile uint32_t *)(0x40000000u + offset);
}

static void ip_write(uint32_t offset, uint32_t value)
{
    *(volatile uint32_t *)(0x40000000u + offset) = value;
}

__attribute__((noreturn))
static void halt_with_verdict(uint32_t verdict)
{
    __asm volatile("cpsid i" ::: "memory");
    mailbox->verdict = verdict;
    __asm volatile("dsb" ::: "memory");
    if (verdict == 0x600d600du) {
        // Leave IRQ handling live on success so a stuck/repeated interrupt can
        // still invalidate the verdict during the host's observation interval.
        __asm volatile("cpsie i" ::: "memory");
    }
    for (;;) {
        __asm volatile("wfi");
    }
}

__attribute__((noreturn))
static void fail(uint32_t code)
{
    halt_with_verdict(0xbad00000u | code);
}

void IP_IRQHandler(void)
{
    if ((ip_read(REG_PENDING) & 1u) == 0u) {
        fail(0x0cu); // Unexpected/spurious interrupt.
    }
    ip_write(REG_PENDING, 1u);
    __asm volatile("dsb" ::: "memory");
    mailbox->irq_count += 1u;
}

int main(void)
{
    mailbox->verdict = 0x52554e21u;
    mailbox->irq_count = 0u;
    mailbox->result = 0u;
    mailbox->stage = 1u;

    if (ip_read(REG_ID) != 0x58565254u) {
        fail(1u);
    }
    if (ip_read(REG_STATUS) != 0u || ip_read(REG_RESULT) != 0u
        || ip_read(REG_PENDING) != 0u || ip_read(REG_CONTROL) != 0u
        || ip_read(REG_A) != 0u || ip_read(REG_B) != 0u) {
        fail(2u);
    }
    mailbox->stage = 2u;

    ip_write(REG_A, 0xffffffffu);
    ip_write(REG_B, 2u);
    ip_write(REG_CONTROL, START);
    mailbox->stage = 3u;
    uint32_t polls;
    for (polls = 0u; polls < MMIO_POLL_LIMIT; ++polls) {
        if ((ip_read(REG_STATUS) & DONE) != 0u) {
            break;
        }
    }
    if (polls == MMIO_POLL_LIMIT) {
        fail(3u);
    }
    mailbox->result = ip_read(REG_RESULT);
    if (mailbox->result != 1u) {
        fail(4u);
    }
    if (ip_read(REG_PENDING) != 1u) {
        fail(5u);
    }
    if (mailbox->irq_count != 0u) {
        fail(6u);
    }
    ip_write(REG_PENDING, 1u);
    if (ip_read(REG_PENDING) != 0u) {
        fail(7u);
    }
    mailbox->stage = 4u;

    // IRQ0 is vector-table slot 16. Clear stale pending before enabling it.
    *(volatile uint32_t *)0xe000e280u = 1u; // NVIC_ICPR0
    *(volatile uint32_t *)0xe000e100u = 1u; // NVIC_ISER0
    __asm volatile("dsb\n\tisb\n\tcpsie i" ::: "memory");
    ip_write(REG_A, 0x12345678u);
    ip_write(REG_B, 0x11111111u);
    mailbox->stage = 5u;
    ip_write(REG_CONTROL, START | IRQ_ENABLE);
    mailbox->stage = 6u;
    for (polls = 0u; polls < IRQ_POLL_LIMIT; ++polls) {
        if (mailbox->irq_count != 0u) {
            break;
        }
    }
    if (polls == IRQ_POLL_LIMIT) {
        fail(8u); // Deliberately disconnected IRQ test must reach this failure.
    }

    __asm volatile("cpsid i" ::: "memory");
    mailbox->stage = 7u;
    if (mailbox->irq_count != 1u) {
        fail(9u);
    }
    mailbox->result = ip_read(REG_RESULT);
    if (mailbox->result != 0x23456789u || ip_read(REG_STATUS) != DONE) {
        fail(0x0au);
    }
    if (ip_read(REG_PENDING) != 0u) {
        fail(0x0bu);
    }
    mailbox->stage = 8u;
    halt_with_verdict(0x600d600du);
}
