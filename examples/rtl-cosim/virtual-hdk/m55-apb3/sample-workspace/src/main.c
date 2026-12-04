/*
 * Sample developer firmware for the X-Verse virtual HDK m55-apb3-reference-hdk.
 *
 * The sequence, mailbox protocol and failure codes follow the reference firmware
 * (examples/rtl-cosim/m55-apb3/firmware/main.c), with register access through the
 * sample driver (ip_driver.c). Build variants (CMakeLists.txt):
 *   XVERSE_DX_VARIANT=1|2           driver poll limit only (firmware-v1, firmware-v2)
 *   XVERSE_DX_PROBE=1               probe hooks, masked IRQ phase, P stored in result
 *   XVERSE_DX_PROBE_LIVE_IRQ=1      probe with the reference (unmasked) IRQ phase
 *   XVERSE_DX_PROBE_DELAY=<n>       probe with a CPU-only delay loop before the first poll
 * Additional failure codes: 0x0d (.data marker not initialized), 0x0e (masked-phase
 * DONE poll timed out, probe builds only).
 */
#include <stdint.h>

#include "ip_driver.h"
#include "xverse_ref_ip.h"

#define IRQ_POLL_LIMIT 100000u
#define VERDICT_RUNNING 0x52554e21u
#define VERDICT_PASS 0x600d600du
#define VERDICT_FAIL 0xbad00000u
#define DX_DATA_MARKER 0x5844444du

void IP_IRQHandler(void);
int main(void);

static xverse_mailbox_t *const mailbox = (xverse_mailbox_t *)XVERSE_MAILBOX_BASE;

/* Initialized .data: placed in RAM and loaded from ROM (LMA != VMA). */
static volatile uint32_t dx_data_marker = DX_DATA_MARKER;

#if defined(XVERSE_DX_PROBE)
/* Debugger probe hooks: empty, never inlined, always emitted. */
void dx_probe_before_id_read(void);
void dx_probe_before_start(void);
void dx_probe_after_start(void);

__attribute__((noinline, used)) void dx_probe_before_id_read(void) {}
__attribute__((noinline, used)) void dx_probe_before_start(void) {}
__attribute__((noinline, used)) void dx_probe_after_start(void) {}

#if defined(XVERSE_DX_PROBE_LIVE_IRQ)
void dx_probe_irq_armed(void);
__attribute__((noinline, used)) void dx_probe_irq_armed(void) {}
#elif !defined(XVERSE_DX_PROBE_DELAY)
void dx_probe_irq_pending(void);
__attribute__((noinline, used)) void dx_probe_irq_pending(void) {}
#endif
#endif

__attribute__((noreturn))
static void halt_with_verdict(uint32_t verdict)
{
    __asm volatile("cpsid i" ::: "memory");
    mailbox->verdict = verdict;
    __asm volatile("dsb" ::: "memory");
    if (verdict == VERDICT_PASS) {
        /* Leave IRQ handling live on success so a stuck/repeated interrupt can
         * still invalidate the verdict during the host's observation interval. */
        __asm volatile("cpsie i" ::: "memory");
    }
    for (;;) {
        __asm volatile("wfi");
    }
}

__attribute__((noreturn))
static void fail(uint32_t code)
{
    halt_with_verdict(VERDICT_FAIL | code);
}

void IP_IRQHandler(void)
{
    if ((ip_read(REG_PENDING) & 1u) == 0u) {
        fail(0x0cu); /* Unexpected/spurious interrupt. */
    }
    ip_write(REG_PENDING, 1u);
    __asm volatile("dsb" ::: "memory");
    mailbox->irq_count += 1u;
}

int main(void)
{
    uint32_t polls = 0u;

    if (dx_data_marker != DX_DATA_MARKER) {
        fail(0x0du);
    }
    mailbox->verdict = VERDICT_RUNNING;
    mailbox->irq_count = 0u;
    mailbox->result = 0u;
    mailbox->stage = 1u;

#if defined(XVERSE_DX_PROBE)
    dx_probe_before_id_read();
#endif
    if (ip_read(REG_ID) != XVERSE_REF_IP_ID) {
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
#if defined(XVERSE_DX_PROBE)
    dx_probe_before_start();
#endif
    ip_write(REG_CONTROL, IP_START);
#if defined(XVERSE_DX_PROBE)
    dx_probe_after_start();
#endif
    mailbox->stage = 3u;
#if defined(XVERSE_DX_PROBE) && defined(XVERSE_DX_PROBE_DELAY)
    for (volatile uint32_t i = 0; i < XVERSE_DX_PROBE_DELAY; ++i) {}
#endif
    /* P: number of STATUS reads until DONE (probe builds store it in result). */
    if (ip_wait_done(&polls) != 0) {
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

    /* IRQ0 is vector-table slot 16. Clear stale pending before enabling it. */
    *(volatile uint32_t *)0xe000e280u = 1u << XVERSE_REF_IP_IRQ; /* NVIC_ICPR0 */
    *(volatile uint32_t *)0xe000e100u = 1u << XVERSE_REF_IP_IRQ; /* NVIC_ISER0 */
#if defined(XVERSE_DX_PROBE) && !defined(XVERSE_DX_PROBE_LIVE_IRQ)
    /* Masked IRQ phase: the IRQ becomes pending in the NVIC but is not taken. */
    __asm volatile("dsb\n\tisb\n\tcpsid i" ::: "memory");
    ip_write(REG_A, 0x12345678u);
    ip_write(REG_B, 0x11111111u);
    mailbox->stage = 5u;
    ip_write(REG_CONTROL, IP_START | IP_IRQ_ENABLE);
    mailbox->stage = 6u;
    {
        uint32_t irq_phase_polls = 0u;
        if (ip_wait_done(&irq_phase_polls) != 0) {
            fail(0x0eu);
        }
    }
#if !defined(XVERSE_DX_PROBE_DELAY)
    dx_probe_irq_pending();
#endif
    __asm volatile("cpsie i" ::: "memory");
#else
    /* Reference IRQ phase: interrupts enabled before the operation starts. */
    __asm volatile("dsb\n\tisb\n\tcpsie i" ::: "memory");
    ip_write(REG_A, 0x12345678u);
    ip_write(REG_B, 0x11111111u);
    mailbox->stage = 5u;
    ip_write(REG_CONTROL, IP_START | IP_IRQ_ENABLE);
#if defined(XVERSE_DX_PROBE_LIVE_IRQ)
    dx_probe_irq_armed();
#endif
    mailbox->stage = 6u;
#endif
    {
        uint32_t waits;
        for (waits = 0u; waits < IRQ_POLL_LIMIT; ++waits) {
            if (mailbox->irq_count != 0u) {
                break;
            }
        }
        if (waits == IRQ_POLL_LIMIT) {
            fail(8u); /* Deliberately disconnected IRQ test must reach this failure. */
        }
    }

    __asm volatile("cpsid i" ::: "memory");
    mailbox->stage = 7u;
    if (mailbox->irq_count != 1u) {
        fail(9u);
    }
    mailbox->result = ip_read(REG_RESULT);
    if (mailbox->result != 0x23456789u || ip_read(REG_STATUS) != IP_DONE) {
        fail(0x0au);
    }
    if (ip_read(REG_PENDING) != 0u) {
        fail(0x0bu);
    }
    mailbox->stage = 8u;
#if defined(XVERSE_DX_PROBE)
    mailbox->result = polls;
#endif
    halt_with_verdict(VERDICT_PASS);
}
