# Contract: C ABI for non-C++ consumers (v0.2)

`libxverse_xcom_vehicle_capi.so` (Linux) exposes the `codec` layer to consumers that cannot use
C++ (for example Python models via `ctypes`). It is a thin, allocation-owning wrapper over the
freestanding codec; it adds no protocol semantics. Header: `include/xverse/xcom_vehicle/capi/xcv_capi.h`,
`extern "C"`, C99-compatible types only. Handles are opaque; every `*_create` has a `*_destroy`.
Functions never throw; a null handle or out-of-range argument returns `XCV_E_INPUT` (or `NULL`).
Using a handle after its `*_destroy` (including a second `*_destroy`) is undefined behaviour: the
handle tag rejects only a live handle of the wrong kind and cannot detect a destroyed one (RF-014).

```c
/* E2E status values (equal to the codec's E2EStatus order) */
enum { XCV_E2E_OK = 0, XCV_E2E_NO_NEW_DATA = 1, XCV_E2E_ERROR = 2, XCV_E2E_REPEATED = 3,
       XCV_E2E_OK_SOME_LOST = 4, XCV_E2E_WRONG_SEQUENCE = 5 };
/* SecOC verification values */
enum { XCV_SECOC_OK = 0, XCV_SECOC_MAC_FAILED = 1, XCV_SECOC_FRESHNESS_FAILED = 2, XCV_SECOC_INPUT = 3 };
#define XCV_OK 0
#define XCV_E_INPUT (-1)
#define XCV_SOMEIP_WRONG_PROTOCOL_VERSION 1   /* xcv_someip_decode_next only */

/* E2E Profile 11; nibble_mode 1 = E2E_P11_DATAID_NIBBLE, 0 = BOTH; offsets in bits;
   data_length = protected data length in bytes. */
void* xcv_e2e_p11_create(uint16_t data_id, int nibble_mode, uint16_t crc_offset_bits,
                         uint16_t counter_offset_bits, uint16_t nibble_offset_bits,
                         uint8_t max_delta_counter, uint16_t data_length);
int   xcv_e2e_p11_protect(void* h, uint8_t* data, size_t length);           /* XCV_OK or XCV_E_INPUT */
int   xcv_e2e_p11_check(void* h, uint8_t* data, size_t length, int new_data); /* E2E status */
void  xcv_e2e_p11_destroy(void* h);

/* E2E Profile 5; offset in bits (multiple of 8). */
void* xcv_e2e_p05_create(uint16_t data_id, uint16_t offset_bits, uint8_t max_delta_counter,
                         uint16_t data_length);
int   xcv_e2e_p05_protect(void* h, uint8_t* data, size_t length);
int   xcv_e2e_p05_check(void* h, uint8_t* data, size_t length, int new_data);
void  xcv_e2e_p05_destroy(void* h);

/* SecOC Profile 1 (AES-128 CMAC, 8-bit truncated freshness, 24-bit truncated MAC, no header).
   One handle per direction and data ID: the transmit side owns the freshness counter, the
   receive side owns the last accepted freshness value. The receive side uses the codec
   defaults: no extra verification attempt and 16 resynchronization windows (RF-001). With L its
   last accepted value, the receiver accepts an authentic PDU exactly when the PDU's freshness
   value lies in (L, L + 4352] (the primary candidate covers the next 256 values, each of the 16
   windows 256 more), so up to 4351 consecutive lost PDUs are recovered and larger gaps keep
   failing with XCV_SECOC_MAC_FAILED (no freshness synchronization; RC-03). The reach moves with
   L. A receiver restarted alone from a lower initial_freshness (for example 0) therefore can
   accept again any value above it, replays of PDUs it had accepted included, wherever the
   sender is (each acceptance closes that value and the values below it; RE-N1): captured PDUs spaced at most 4352
   apart walk it up to the sender. Only the sender's own live PDUs keep failing, while they are
   more than 4352 above L (A-01, RB-04, RC-01, RD-N1).
   Restart (v0.2): the receive state is the last accepted value, read with
   xcv_secoc_p1_rx_freshness. A receiver created with initial_freshness equal to that value
   behaves as if it had not restarted; the PDUs sent while it was down are a gap with the same
   reach as a loss (RB-03). A lower value re-opens every freshness value in (lower, last
   accepted]: replays of accepted PDUs and withheld or lost PDUs alike (RB-01, RC-01).
   A caller that persists less often than every accepted PDU accepts that window. A higher value
   rejects valid PDUs until the sender's freshness passes it (RB-02). A failed protect consumes
   no freshness value, so the transmit side's last value is initial_freshness plus the number of
   XCV_OK protects. UINT64_MAX cannot be passed back (create rejects it). Persistence and its
   timing are the caller's responsibility. */
void* xcv_secoc_p1_create(uint16_t data_id, const uint8_t key[16], uint64_t initial_freshness);
int   xcv_secoc_p1_protect(void* h, const uint8_t* authentic, size_t length,
                           uint8_t* secured, size_t capacity, size_t* secured_length);
int   xcv_secoc_p1_verify(void* h, const uint8_t* secured, size_t length, size_t* authentic_length);
void  xcv_secoc_p1_destroy(void* h);
/* v0.2 (amendment A-01, symbol version XCV_CAPI_0.2, additive). Stores the last accepted full
   freshness value of the receive direction: initial_freshness until the first XCV_SECOC_OK, then
   the value of the latest XCV_SECOC_OK, including one accepted through resynchronization.
   Failed verifications leave it unchanged. XCV_OK, or XCV_E_INPUT for a NULL or wrong-kind
   handle or a NULL pointer (*last_accepted unchanged). */
int   xcv_secoc_p1_rx_freshness(void* h, uint64_t* last_accepted);

/* DBC signal raw value packing; motorola 1 = big endian (DBC @0), signed 1 = two's complement. */
int   xcv_signal_pack(uint8_t* data, size_t length, uint16_t start_bit, uint8_t bit_length,
                      int motorola, int is_signed, int64_t raw);
int   xcv_signal_unpack(const uint8_t* data, size_t length, uint16_t start_bit, uint8_t bit_length,
                        int motorola, int is_signed, int64_t* raw);

/* CAN FD length helpers */
int    xcv_canfd_length_to_dlc(size_t length);   /* DLC or XCV_E_INPUT */
size_t xcv_canfd_dlc_to_length(uint8_t dlc);     /* 0 for an invalid DLC > 15 */

/* SOME/IP helpers for scripting consumers */
int xcv_someip_encode_header(uint8_t out[16], uint16_t service, uint16_t method, uint32_t length,
                             uint16_t client, uint16_t session, uint8_t interface_version,
                             uint8_t message_type, uint8_t return_code);
/* Decodes only the FIRST message of `data` and ignores any bytes after it (further messages of a
   UDP datagram or trailing garbage); reports no consumed length (RF-004). */
int xcv_someip_decode_header(const uint8_t* data, size_t length, uint16_t* service, uint16_t* method,
                             uint32_t* payload_length, uint16_t* client, uint16_t* session,
                             uint8_t* interface_version, uint8_t* message_type, uint8_t* return_code);
/* Decodes the message at `offset` of a UDP datagram and stores its size in *consumed (next message
   at offset + *consumed, payload at offset + 16). XCV_OK; XCV_SOMEIP_WRONG_PROTOCOL_VERSION with
   header outputs and *consumed set (skip it); XCV_E_INPUT for NULL pointers, offset >= length or a
   size error (*consumed = 0, drop the rest). Added by RF-004 (contract v0.1, additive). */
int xcv_someip_decode_next(const uint8_t* data, size_t length, size_t offset, size_t* consumed,
                           uint16_t* service, uint16_t* method, uint32_t* payload_length,
                           uint16_t* client, uint16_t* session, uint8_t* interface_version,
                           uint8_t* message_type, uint8_t* return_code);
const char* xcv_version(void);   /* profile version and source revision text */
```

Tests: a C test and a Python `ctypes` smoke test reproduce the official E2E examples and an
SecOC round trip through the ABI, and walk a multi-message SOME/IP datagram with
`xcv_someip_decode_next`; an export check requires exactly the 21 `xcv_*` symbols above, the
20 of v0.1 with version `XCV_CAPI_0.1` and `xcv_secoc_p1_rx_freshness` with `XCV_CAPI_0.2`.
