/*
 * X-Verse reference APB3 IP register map (virtual HDK m55-apb3-reference-hdk).
 *
 * Reference platform only: this is not a user SoC memory or interrupt map.
 * Definitions only; this header contains no code.
 */
#ifndef XVERSE_REF_IP_H
#define XVERSE_REF_IP_H

#include <stdint.h>

/* IP register aperture 0x40000000-0x400000ff (aligned 32-bit APB3 accesses). */
#define XVERSE_REF_IP_BASE 0x40000000u

/* Register offsets. */
#define REG_ID 0x00u
#define REG_A 0x04u
#define REG_B 0x08u
#define REG_CONTROL 0x0cu
#define REG_STATUS 0x10u
#define REG_RESULT 0x14u
#define REG_PENDING 0x18u

/* CONTROL bits. */
#define IP_START 1u
#define IP_IRQ_ENABLE 2u

/* STATUS bits. */
#define IP_DONE 2u

/* Value of REG_ID. */
#define XVERSE_REF_IP_ID 0x58565254u

/* NVIC external interrupt line of the IP. */
#define XVERSE_REF_IP_IRQ 0

/* Verdict mailbox at the start of RAM (first 16 bytes). */
#define XVERSE_MAILBOX_BASE 0x20000000u

typedef struct {
    volatile uint32_t verdict, irq_count, result, stage;
} xverse_mailbox_t;

#endif /* XVERSE_REF_IP_H */
