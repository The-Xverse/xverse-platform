/* Minimal driver for the X-Verse reference APB3 IP (sample developer workspace). */
#include "ip_driver.h"

#include "xverse_ref_ip.h"

/* The poll limit is the only difference between the v1 and v2 firmware builds. */
#if XVERSE_DX_VARIANT == 1
#define IP_DRIVER_POLL_LIMIT 10000u
#elif XVERSE_DX_VARIANT == 2
#define IP_DRIVER_POLL_LIMIT 20000u
#else
#error "XVERSE_DX_VARIANT must be 1 or 2"
#endif

uint32_t ip_read(uint32_t offset)
{
    return *(volatile uint32_t *)(XVERSE_REF_IP_BASE + offset);
}

void ip_write(uint32_t offset, uint32_t value)
{
    *(volatile uint32_t *)(XVERSE_REF_IP_BASE + offset) = value;
}

int ip_wait_done(uint32_t *polls)
{
    uint32_t reads = 0u;
    while (reads < IP_DRIVER_POLL_LIMIT) {
        ++reads;
        if ((ip_read(REG_STATUS) & IP_DONE) != 0u) {
            *polls = reads;
            return 0;
        }
    }
    *polls = reads;
    return -1;
}
