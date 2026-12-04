/* Minimal driver for the X-Verse reference APB3 IP (sample developer workspace). */
#ifndef IP_DRIVER_H
#define IP_DRIVER_H

#include <stdint.h>

/* Read the 32-bit IP register at byte offset `offset`. */
uint32_t ip_read(uint32_t offset);

/* Write `value` to the 32-bit IP register at byte offset `offset`. */
void ip_write(uint32_t offset, uint32_t value);

/*
 * Poll STATUS until IP_DONE is set, reading it at most IP_DRIVER_POLL_LIMIT times.
 * Stores the number of STATUS reads performed in *polls. Returns 0 when DONE was
 * observed within the limit, -1 otherwise.
 */
int ip_wait_done(uint32_t *polls);

#endif /* IP_DRIVER_H */
