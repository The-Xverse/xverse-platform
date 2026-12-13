/*
 * xcv_capi.h - C ABI of the X-COM vehicle network protocol codec (capability 026, contract
 * contracts/capi.md v0.2, task T033; v0.2 adds xcv_secoc_p1_rx_freshness, amendment A-01).
 *
 * Thin, allocation-owning wrapper over the freestanding codec for consumers that cannot use C++
 * (for example Python models through ctypes). It adds no protocol semantics. Handles are opaque;
 * every *_create has a *_destroy (destroy accepts NULL). Functions never throw. A NULL handle,
 * a NULL required pointer or an out-of-range argument returns XCV_E_INPUT (or NULL from create).
 * Handles must not be used concurrently from several threads.
 * Using a handle after its *_destroy (including a second *_destroy) is undefined behaviour: the
 * handle tag only rejects a live handle of the wrong kind; it cannot detect a destroyed handle,
 * whose memory has been freed (review finding RF-014).
 *
 * Interpretations of contract v0.1 points that the contract leaves open (documented in
 * specs/026-xcom-vehicle-network-protocols/evidence/slice-c/README.md):
 *  - xcv_e2e_*_check returns the E2E status (XCV_E2E_*) or XCV_E_INPUT when the length does not
 *    equal data_length or the handle is NULL.
 *  - xcv_secoc_p1_create: initial_freshness is the freshness value considered already used. The
 *    transmit direction of the handle uses initial_freshness + 1 for its first PDU, the receive
 *    direction accepts values greater than initial_freshness. The handle holds both directions;
 *    use one handle per direction as the contract states. Full freshness length is 64 bits;
 *    initial_freshness = UINT64_MAX is rejected. The receive direction uses the codec defaults:
 *    no extra verification attempt and 16 resynchronization windows (codec/secoc.hpp, RF-001),
 *    so the receiver accepts exactly the values in (L, L + 4352], L its last accepted value: up
 *    to 4351 consecutive lost PDUs are recovered, larger gaps keep failing with
 *    XCV_SECOC_MAC_FAILED (RC-03). For restarts see the v0.2 addition below (RC-02).
 *  - xcv_secoc_p1_protect returns XCV_OK or XCV_E_INPUT (invalid input, too small capacity, or
 *    exhausted freshness counter).
 *  - xcv_secoc_p1_verify returns XCV_SECOC_* for a valid call (XCV_SECOC_INPUT for a PDU shorter
 *    than the 4-byte trailer) and XCV_E_INPUT for a NULL handle or pointer.
 *  - xcv_someip_encode_header: `length` is the payload length; the header Length field written is
 *    length + 8 (symmetric with payload_length of xcv_someip_decode_header).
 *  - xcv_someip_decode_header returns XCV_OK only when `data` starts with a complete message
 *    (header and payload) with protocol version 1; output pointers may be NULL when not needed.
 *    It decodes only the first message and ignores any bytes after it (further messages of a
 *    UDP datagram, [PRS_SOMEIP_00140], or trailing garbage) and reports no consumed length
 *    (RF-004). To walk a datagram use xcv_someip_decode_next.
 *  - xcv_someip_decode_next decodes the message starting at `offset` in `data` (a whole UDP
 *    datagram) and stores its size (16 + Length - 8) in *consumed, so the next message starts
 *    at offset + *consumed; its payload starts at offset + 16. Returns XCV_OK for a complete
 *    message with protocol version 1, XCV_SOMEIP_WRONG_PROTOCOL_VERSION when the header and
 *    length are consistent but the protocol version is not 1 (the header outputs and *consumed
 *    are set, so the caller can skip that message), and XCV_E_INPUT for a NULL pointer,
 *    offset >= length, or a size error (fewer than 16 bytes left, Length < 8, Length beyond the
 *    datagram; *consumed = 0: the rest of the datagram must be dropped, [PRS_SOMEIP_00910]).
 *  - xcv_signal_unpack stores unsigned signals of 64 bits as their two's complement int64 image.
 *
 * Contract v0.2 addition (amendment A-01, specified in contracts/capi.md):
 *  - xcv_secoc_p1_rx_freshness stores in *last_accepted the full freshness value of the receive
 *    direction: initial_freshness until the first XCV_SECOC_OK, then the value accepted by the
 *    latest XCV_SECOC_OK, including a value accepted through resynchronization. Failed
 *    verifications do not change it. It returns XCV_OK, or XCV_E_INPUT (and leaves *last_accepted
 *    unchanged) for a NULL or wrong-kind handle or a NULL pointer.
 *  - Restart (the normative text is contracts/capi.md): a receiver created with initial_freshness
 *    equal to its last accepted value behaves as if it had not restarted; the downtime gap has the
 *    reach of a loss. A lower value re-opens every freshness value in (lower, last accepted],
 *    accepted before or not: captured PDUs spaced at most 4352 apart walk the receiver through the
 *    whole range wherever the sender is (replay, RC-01). A higher value rejects valid PDUs until the
 *    sender passes it. UINT64_MAX cannot be passed back (create rejects it).
 *  - Transmit side: a failed xcv_secoc_p1_protect consumes no freshness value, so the last value
 *    used is initial_freshness + the number of XCV_OK protects.
 */
#ifndef XVERSE_XCOM_VEHICLE_CAPI_XCV_CAPI_H
#define XVERSE_XCOM_VEHICLE_CAPI_XCV_CAPI_H

#include <stddef.h>
#include <stdint.h>

#if defined(__GNUC__)
#define XCV_API __attribute__((visibility("default")))
#else
#define XCV_API
#endif

#ifdef __cplusplus
extern "C" {
#endif

/* E2E status values (equal to the codec's E2EStatus order) */
enum { XCV_E2E_OK = 0, XCV_E2E_NO_NEW_DATA = 1, XCV_E2E_ERROR = 2, XCV_E2E_REPEATED = 3,
       XCV_E2E_OK_SOME_LOST = 4, XCV_E2E_WRONG_SEQUENCE = 5 };
/* SecOC verification values */
enum { XCV_SECOC_OK = 0, XCV_SECOC_MAC_FAILED = 1, XCV_SECOC_FRESHNESS_FAILED = 2, XCV_SECOC_INPUT = 3 };
#define XCV_OK 0
#define XCV_E_INPUT (-1)
/* xcv_someip_decode_next: header decoded, protocol version is not 1 (skip *consumed bytes) */
#define XCV_SOMEIP_WRONG_PROTOCOL_VERSION 1

/* E2E Profile 11; nibble_mode 1 = E2E_P11_DATAID_NIBBLE, 0 = BOTH; offsets in bits;
   data_length = protected data length in bytes. */
XCV_API void* xcv_e2e_p11_create(uint16_t data_id, int nibble_mode, uint16_t crc_offset_bits,
                                 uint16_t counter_offset_bits, uint16_t nibble_offset_bits,
                                 uint8_t max_delta_counter, uint16_t data_length);
XCV_API int xcv_e2e_p11_protect(void* h, uint8_t* data, size_t length);
XCV_API int xcv_e2e_p11_check(void* h, uint8_t* data, size_t length, int new_data);
XCV_API void xcv_e2e_p11_destroy(void* h);

/* E2E Profile 5; offset in bits (multiple of 8). */
XCV_API void* xcv_e2e_p05_create(uint16_t data_id, uint16_t offset_bits, uint8_t max_delta_counter,
                                 uint16_t data_length);
XCV_API int xcv_e2e_p05_protect(void* h, uint8_t* data, size_t length);
XCV_API int xcv_e2e_p05_check(void* h, uint8_t* data, size_t length, int new_data);
XCV_API void xcv_e2e_p05_destroy(void* h);

/* SecOC Profile 1 (AES-128 CMAC, 8-bit truncated freshness, 24-bit truncated MAC, no header). */
XCV_API void* xcv_secoc_p1_create(uint16_t data_id, const uint8_t key[16], uint64_t initial_freshness);
XCV_API int xcv_secoc_p1_protect(void* h, const uint8_t* authentic, size_t length, uint8_t* secured,
                                 size_t capacity, size_t* secured_length);
XCV_API int xcv_secoc_p1_verify(void* h, const uint8_t* secured, size_t length, size_t* authentic_length);
XCV_API void xcv_secoc_p1_destroy(void* h);
/* Contract v0.2 (symbol version XCV_CAPI_0.2): last accepted full freshness value. */
XCV_API int xcv_secoc_p1_rx_freshness(void* h, uint64_t* last_accepted);

/* DBC signal raw value packing; motorola 1 = big endian (DBC @0), signed 1 = two's complement. */
XCV_API int xcv_signal_pack(uint8_t* data, size_t length, uint16_t start_bit, uint8_t bit_length,
                            int motorola, int is_signed, int64_t raw);
XCV_API int xcv_signal_unpack(const uint8_t* data, size_t length, uint16_t start_bit, uint8_t bit_length,
                              int motorola, int is_signed, int64_t* raw);

/* CAN FD length helpers */
XCV_API int xcv_canfd_length_to_dlc(size_t length);  /* DLC or XCV_E_INPUT */
XCV_API size_t xcv_canfd_dlc_to_length(uint8_t dlc); /* 0 for an invalid DLC > 15 */

/* SOME/IP helpers for scripting consumers */
XCV_API int xcv_someip_encode_header(uint8_t out[16], uint16_t service, uint16_t method, uint32_t length,
                                     uint16_t client, uint16_t session, uint8_t interface_version,
                                     uint8_t message_type, uint8_t return_code);
XCV_API int xcv_someip_decode_header(const uint8_t* data, size_t length, uint16_t* service,
                                     uint16_t* method, uint32_t* payload_length, uint16_t* client,
                                     uint16_t* session, uint8_t* interface_version,
                                     uint8_t* message_type, uint8_t* return_code);
XCV_API int xcv_someip_decode_next(const uint8_t* data, size_t length, size_t offset, size_t* consumed,
                                   uint16_t* service, uint16_t* method, uint32_t* payload_length,
                                   uint16_t* client, uint16_t* session, uint8_t* interface_version,
                                   uint8_t* message_type, uint8_t* return_code);
XCV_API const char* xcv_version(void); /* profile version and source revision text */

#ifdef __cplusplus
}
#endif

#endif /* XVERSE_XCOM_VEHICLE_CAPI_XCV_CAPI_H */
