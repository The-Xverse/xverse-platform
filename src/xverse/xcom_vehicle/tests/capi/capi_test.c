/* T033: C99 test of libxverse_xcom_vehicle_capi.so (contracts/capi.md v0.2, A-01).
 * Reproduces the AUTOSAR R24-11 PRS E2E examples (Tables 6.27, 6.28, 6.48-6.52; see
 * evidence/slice-a/vectors.md) and a SecOC Profile 1 round trip with the derived known answer
 * (Data ID 0x0102, RFC 4493 key, deadbeef, FV 1 -> deadbeef 01 bcc79e) through the C ABI. */
#include "xverse/xcom_vehicle/capi/xcv_capi.h"

#include <stdio.h>
#include <string.h>

static unsigned long checks = 0;
static unsigned long failures = 0;

#define CHECK(cond)                                                     \
  do {                                                                  \
    ++checks;                                                           \
    if (!(cond)) {                                                      \
      ++failures;                                                       \
      printf("FAIL %s:%d: %s\n", __FILE__, __LINE__, #cond);            \
    }                                                                   \
  } while (0)

static int bytes_equal(const uint8_t* a, const uint8_t* b, size_t n) { return memcmp(a, b, n) == 0; }

static void e2e_p05(void) {
  /* Table 6.27: Data ID 0x1234, length 8, offset 0. */
  uint8_t d8[8] = {0};
  const uint8_t e8[8] = {0x1c, 0xca, 0, 0, 0, 0, 0, 0};
  void* tx = xcv_e2e_p05_create(0x1234, 0, 1, 8);
  void* rx = xcv_e2e_p05_create(0x1234, 0, 1, 8);
  uint8_t copy[8];
  CHECK(tx != NULL && rx != NULL);
  CHECK(xcv_e2e_p05_protect(tx, d8, sizeof d8) == XCV_OK);
  CHECK(bytes_equal(d8, e8, 8));
  CHECK(xcv_e2e_p05_check(rx, d8, sizeof d8, 1) == XCV_E2E_OK);
  CHECK(xcv_e2e_p05_check(rx, d8, sizeof d8, 1) == XCV_E2E_REPEATED);
  CHECK(xcv_e2e_p05_check(rx, NULL, 0, 0) == XCV_E2E_NO_NEW_DATA);
  memset(d8, 0, sizeof d8);
  CHECK(xcv_e2e_p05_protect(tx, d8, sizeof d8) == XCV_OK); /* counter 1 */
  memcpy(copy, d8, sizeof copy);
  copy[5] ^= 0x01;
  CHECK(xcv_e2e_p05_check(rx, copy, sizeof copy, 1) == XCV_E2E_ERROR);
  CHECK(xcv_e2e_p05_check(rx, d8, sizeof d8, 1) == XCV_E2E_OK);
  memset(d8, 0, sizeof d8);
  CHECK(xcv_e2e_p05_protect(tx, d8, sizeof d8) == XCV_OK); /* counter 2, dropped */
  memset(d8, 0, sizeof d8);
  CHECK(xcv_e2e_p05_protect(tx, d8, sizeof d8) == XCV_OK); /* counter 3 */
  CHECK(xcv_e2e_p05_check(rx, d8, sizeof d8, 1) == XCV_E2E_WRONG_SEQUENCE); /* max delta 1 */
  CHECK(xcv_e2e_p05_check(rx, d8, 7, 1) == XCV_E_INPUT);
  CHECK(xcv_e2e_p05_protect(tx, d8, 7) == XCV_E_INPUT);
  xcv_e2e_p05_destroy(tx);
  xcv_e2e_p05_destroy(rx);

  /* Table 6.28: length 16, offset 64. */
  {
    uint8_t d16[16] = {0};
    const uint8_t e16[16] = {0, 0, 0, 0, 0, 0, 0, 0, 0x28, 0x91, 0, 0, 0, 0, 0, 0};
    void* h = xcv_e2e_p05_create(0x1234, 64, 1, 16);
    CHECK(h != NULL);
    CHECK(xcv_e2e_p05_protect(h, d16, sizeof d16) == XCV_OK);
    CHECK(bytes_equal(d16, e16, 16));
    xcv_e2e_p05_destroy(h);
  }
  CHECK(xcv_e2e_p05_create(0x1234, 4, 1, 8) == NULL);  /* offset not a multiple of 8 */
  CHECK(xcv_e2e_p05_create(0x1234, 64, 1, 8) == NULL); /* header outside data */
}

static void p11_expect(int nibble, uint16_t crc_off, uint16_t ctr_off, uint16_t nib_off, uint16_t length,
                       int counter, const uint8_t* expected) {
  uint8_t data[16] = {0};
  void* h = xcv_e2e_p11_create(0x123, nibble, crc_off, ctr_off, nib_off, 1, length);
  int i;
  CHECK(h != NULL);
  for (i = 0; i <= counter; ++i) {
    memset(data, 0, sizeof data);
    CHECK(xcv_e2e_p11_protect(h, data, length) == XCV_OK);
  }
  CHECK(bytes_equal(data, expected, length));
  xcv_e2e_p11_destroy(h);
}

static void e2e_p11(void) {
  const uint8_t both0[8] = {0xcc, 0x00, 0, 0, 0, 0, 0, 0};   /* Table 6.48 */
  const uint8_t both1[8] = {0x91, 0x01, 0, 0, 0, 0, 0, 0};   /* Table 6.49 */
  const uint8_t nib0[8] = {0x2a, 0x10, 0, 0, 0, 0, 0, 0};    /* Table 6.50 */
  const uint8_t nib1[8] = {0x77, 0x11, 0, 0, 0, 0, 0, 0};    /* Table 6.51 */
  const uint8_t nib64[16] = {0, 0, 0, 0, 0, 0, 0, 0, 0x7d, 0x10, 0, 0, 0, 0, 0, 0}; /* Table 6.52 */
  p11_expect(0, 0, 8, 12, 8, 0, both0);
  p11_expect(0, 0, 8, 12, 8, 1, both1);
  p11_expect(1, 0, 8, 12, 8, 0, nib0);
  p11_expect(1, 0, 8, 12, 8, 1, nib1);
  p11_expect(1, 64, 72, 76, 16, 0, nib64);

  {
    void* tx = xcv_e2e_p11_create(0x123, 1, 0, 8, 12, 2, 8);
    void* rx = xcv_e2e_p11_create(0x123, 1, 0, 8, 12, 2, 8);
    void* other = xcv_e2e_p11_create(0x124, 1, 0, 8, 12, 2, 8);
    uint8_t d[8] = {0};
    CHECK(tx != NULL && rx != NULL && other != NULL);
    CHECK(xcv_e2e_p11_protect(tx, d, 8) == XCV_OK);
    CHECK(xcv_e2e_p11_check(other, d, 8, 1) == XCV_E2E_ERROR); /* masquerade: wrong Data ID */
    CHECK(xcv_e2e_p11_check(rx, d, 8, 1) == XCV_E2E_OK);
    memset(d, 0, 8);
    CHECK(xcv_e2e_p11_protect(tx, d, 8) == XCV_OK); /* 1 lost */
    memset(d, 0, 8);
    CHECK(xcv_e2e_p11_protect(tx, d, 8) == XCV_OK); /* 2 */
    CHECK(xcv_e2e_p11_check(rx, d, 8, 1) == XCV_E2E_OK_SOME_LOST);
    xcv_e2e_p11_destroy(tx);
    xcv_e2e_p11_destroy(rx);
    xcv_e2e_p11_destroy(other);
  }
  CHECK(xcv_e2e_p11_create(0x123, 2, 0, 8, 12, 1, 8) == NULL);    /* bad mode */
  CHECK(xcv_e2e_p11_create(0x1123, 1, 0, 8, 12, 1, 8) == NULL);   /* >12-bit Data ID in nibble mode */
}

static void secoc(void) {
  const uint8_t key[16] = {0x2b, 0x7e, 0x15, 0x16, 0x28, 0xae, 0xd2, 0xa6,
                           0xab, 0xf7, 0x15, 0x88, 0x09, 0xcf, 0x4f, 0x3c};
  const uint8_t authentic[4] = {0xde, 0xad, 0xbe, 0xef};
  const uint8_t expected[8] = {0xde, 0xad, 0xbe, 0xef, 0x01, 0xbc, 0xc7, 0x9e};
  uint8_t secured[16];
  uint8_t first[8];
  uint8_t tampered[8];
  size_t secured_length = 0;
  size_t authentic_length = 99;
  void* tx = xcv_secoc_p1_create(0x0102, key, 0);
  void* rx = xcv_secoc_p1_create(0x0102, key, 0);
  CHECK(tx != NULL && rx != NULL);
  CHECK(xcv_secoc_p1_protect(tx, authentic, 4, secured, sizeof secured, &secured_length) == XCV_OK);
  CHECK(secured_length == 8);
  CHECK(bytes_equal(secured, expected, 8));
  memcpy(first, secured, 8);
  CHECK(xcv_secoc_p1_verify(rx, secured, 8, &authentic_length) == XCV_SECOC_OK);
  CHECK(authentic_length == 4);
  authentic_length = 99;
  CHECK(xcv_secoc_p1_verify(rx, first, 8, &authentic_length) == XCV_SECOC_MAC_FAILED); /* replay */
  CHECK(authentic_length == 0);
  CHECK(xcv_secoc_p1_protect(tx, authentic, 4, secured, sizeof secured, &secured_length) == XCV_OK);
  memcpy(tampered, secured, 8);
  tampered[1] ^= 0x10;
  CHECK(xcv_secoc_p1_verify(rx, tampered, 8, &authentic_length) == XCV_SECOC_MAC_FAILED);
  memcpy(tampered, secured, 8);
  tampered[7] ^= 0x01;
  CHECK(xcv_secoc_p1_verify(rx, tampered, 8, &authentic_length) == XCV_SECOC_MAC_FAILED);
  CHECK(xcv_secoc_p1_verify(rx, secured, 8, &authentic_length) == XCV_SECOC_OK);
  CHECK(xcv_secoc_p1_verify(rx, secured, 3, &authentic_length) == XCV_SECOC_INPUT);
  CHECK(xcv_secoc_p1_protect(tx, authentic, 4, secured, 7, &secured_length) == XCV_E_INPUT);
  {
    /* In-place append (same start address) is allowed. */
    uint8_t inplace[8] = {0xde, 0xad, 0xbe, 0xef, 0, 0, 0, 0};
    CHECK(xcv_secoc_p1_protect(tx, inplace, 4, inplace, 8, &secured_length) == XCV_OK);
    CHECK(xcv_secoc_p1_verify(rx, inplace, 8, &authentic_length) == XCV_SECOC_OK);
  }
  {
    /* Wrong key: masquerade. */
    uint8_t other_key[16];
    void* intruder;
    memcpy(other_key, key, 16);
    other_key[0] ^= 1;
    intruder = xcv_secoc_p1_create(0x0102, other_key, 10);
    CHECK(xcv_secoc_p1_protect(intruder, authentic, 4, secured, sizeof secured, &secured_length) == XCV_OK);
    CHECK(xcv_secoc_p1_verify(rx, secured, 8, &authentic_length) == XCV_SECOC_MAC_FAILED);
    xcv_secoc_p1_destroy(intruder);
  }
  CHECK(xcv_secoc_p1_create(0x0102, NULL, 0) == NULL);
  CHECK(xcv_secoc_p1_create(0x0102, key, UINT64_MAX) == NULL);
  {
    /* A-01: last accepted freshness value of the receive direction. rx accepted 1, 2 and 3. */
    uint64_t fv = 99;
    CHECK(xcv_secoc_p1_rx_freshness(rx, &fv) == XCV_OK && fv == 3);
    CHECK(xcv_secoc_p1_verify(rx, first, 8, &authentic_length) == XCV_SECOC_MAC_FAILED);
    CHECK(xcv_secoc_p1_rx_freshness(rx, &fv) == XCV_OK && fv == 3); /* failure leaves it */
    fv = 99;
    CHECK(xcv_secoc_p1_rx_freshness(NULL, &fv) == XCV_E_INPUT && fv == 99);
    CHECK(xcv_secoc_p1_rx_freshness(rx, NULL) == XCV_E_INPUT);
  }
  {
    /* A-01: a value accepted through resynchronization is reported exactly (700, not the 444 an
       8-bit mirror would give), a receiver restarted from it rejects the replay of that PDU and
       accepts the next one. */
    void* sender = xcv_secoc_p1_create(0x0102, key, 0);
    void* receiver = xcv_secoc_p1_create(0x0102, key, 0);
    void* restarted;
    uint64_t fv = 0;
    int i;
    CHECK(xcv_secoc_p1_rx_freshness(receiver, &fv) == XCV_OK && fv == 0); /* initial value */
    for (i = 0; i < 700; ++i) {
      CHECK(xcv_secoc_p1_protect(sender, authentic, 4, secured, sizeof secured, &secured_length) == XCV_OK);
    }
    CHECK(xcv_secoc_p1_verify(receiver, secured, 8, &authentic_length) == XCV_SECOC_OK);
    CHECK(xcv_secoc_p1_rx_freshness(receiver, &fv) == XCV_OK && fv == 700);
    restarted = xcv_secoc_p1_create(0x0102, key, fv);
    CHECK(xcv_secoc_p1_verify(restarted, secured, 8, &authentic_length) == XCV_SECOC_MAC_FAILED);
    CHECK(xcv_secoc_p1_protect(sender, authentic, 4, secured, sizeof secured, &secured_length) == XCV_OK);
    CHECK(xcv_secoc_p1_verify(restarted, secured, 8, &authentic_length) == XCV_SECOC_OK);
    CHECK(xcv_secoc_p1_rx_freshness(restarted, &fv) == XCV_OK && fv == 701);
    {
      void* p11 = xcv_e2e_p11_create(0x123, 1, 0, 8, 12, 1, 8);
      fv = 42;
      CHECK(xcv_secoc_p1_rx_freshness(p11, &fv) == XCV_E_INPUT && fv == 42); /* wrong handle kind */
      xcv_e2e_p11_destroy(p11);
    }
    xcv_secoc_p1_destroy(sender);
    xcv_secoc_p1_destroy(receiver);
    xcv_secoc_p1_destroy(restarted);
  }
  xcv_secoc_p1_destroy(tx);
  xcv_secoc_p1_destroy(rx);
}

static void signals_and_helpers(void) {
  uint8_t frame[8] = {0};
  int64_t raw = 0;
  /* Intel signed 12-bit at bit 4. */
  CHECK(xcv_signal_pack(frame, 8, 4, 12, 0, 1, -100) == XCV_OK);
  CHECK(xcv_signal_unpack(frame, 8, 4, 12, 0, 1, &raw) == XCV_OK && raw == -100);
  /* Motorola unsigned 16-bit, MSB at bit 23 (bytes 2..3 big endian). */
  CHECK(xcv_signal_pack(frame, 8, 23, 16, 1, 0, 0x1234) == XCV_OK);
  CHECK(frame[2] == 0x12 && frame[3] == 0x34);
  CHECK(xcv_signal_unpack(frame, 8, 23, 16, 1, 0, &raw) == XCV_OK && raw == 0x1234);
  CHECK(xcv_signal_pack(frame, 8, 0, 8, 0, 0, 256) == XCV_E_INPUT);  /* out of range */
  CHECK(xcv_signal_pack(frame, 8, 0, 8, 0, 0, -1) == XCV_E_INPUT);   /* negative unsigned */
  CHECK(xcv_signal_pack(frame, 8, 60, 8, 0, 0, 1) == XCV_E_INPUT);   /* does not fit */
  CHECK(xcv_signal_pack(frame, 8, 0, 0, 0, 0, 0) == XCV_E_INPUT);    /* zero length */
  CHECK(xcv_signal_unpack(frame, 8, 0, 8, 0, 0, NULL) == XCV_E_INPUT);

  CHECK(xcv_canfd_length_to_dlc(64) == 15);
  CHECK(xcv_canfd_length_to_dlc(12) == 9);
  CHECK(xcv_canfd_length_to_dlc(8) == 8);
  CHECK(xcv_canfd_length_to_dlc(9) == XCV_E_INPUT);
  CHECK(xcv_canfd_dlc_to_length(13) == 32);
  CHECK(xcv_canfd_dlc_to_length(16) == 0);

  {
    uint8_t msg[20];
    uint16_t service = 0, method = 0, client = 0, session = 0;
    uint32_t payload_length = 0;
    uint8_t iv = 0, type = 0, rc = 0;
    const uint8_t expected[16] = {0x12, 0x34, 0x80, 0x01, 0, 0, 0, 12, 0, 0x10, 0, 0x02, 1, 1, 0x02, 0};
    CHECK(xcv_someip_encode_header(msg, 0x1234, 0x8001, 4, 0x0010, 0x0002, 1, 0x02, 0) == XCV_OK);
    CHECK(bytes_equal(msg, expected, 16));
    memset(msg + 16, 0xAB, 4);
    CHECK(xcv_someip_decode_header(msg, 20, &service, &method, &payload_length, &client, &session, &iv,
                                   &type, &rc) == XCV_OK);
    CHECK(service == 0x1234 && method == 0x8001 && payload_length == 4 && client == 0x10 &&
          session == 2 && iv == 1 && type == 2 && rc == 0);
    CHECK(xcv_someip_decode_header(msg, 19, NULL, NULL, NULL, NULL, NULL, NULL, NULL, NULL) == XCV_E_INPUT);
    CHECK(xcv_someip_encode_header(NULL, 0, 0, 0, 0, 0, 0, 0, 0) == XCV_E_INPUT);
  }
  CHECK(xcv_version() != NULL && strstr(xcv_version(), "xverse.xcom.vehicle 0.1") != NULL &&
        strstr(xcv_version(), "capi 0.2") != NULL);
  printf("version: %s\n", xcv_version());
}

/* RF-004: a datagram with two messages and a trailing byte. xcv_someip_decode_header sees only the
 * first message (documented); xcv_someip_decode_next walks all of them and reports the size error. */
static void someip_datagram_walk(void) {
  uint8_t datagram[64];
  size_t length = 0, offset = 0, consumed = 99;
  uint16_t service = 0, method = 0;
  uint32_t payload_length = 0;
  uint8_t version_skip[16];
  CHECK(xcv_someip_encode_header(datagram, 0x1234, 0x8001, 2, 0, 1, 1, 0x02, 0) == XCV_OK);
  datagram[16] = 0xA1;
  datagram[17] = 0xA2;
  CHECK(xcv_someip_encode_header(datagram + 18, 0x1234, 0x8002, 3, 0, 2, 1, 0x02, 0) == XCV_OK);
  datagram[34] = 0xB1;
  datagram[35] = 0xB2;
  datagram[36] = 0xB3;
  length = 37;
  datagram[length++] = 0x12; /* truncated trailing header */

  /* decode_header: first message only, trailing bytes ignored (contract v0.1 behaviour). */
  CHECK(xcv_someip_decode_header(datagram, length, NULL, &method, &payload_length, NULL, NULL, NULL, NULL,
                                 NULL) == XCV_OK);
  CHECK(method == 0x8001 && payload_length == 2);

  CHECK(xcv_someip_decode_next(datagram, length, offset, &consumed, &service, &method, &payload_length, NULL,
                               NULL, NULL, NULL, NULL) == XCV_OK);
  CHECK(service == 0x1234 && method == 0x8001 && payload_length == 2 && consumed == 18);
  CHECK(datagram[offset + 16] == 0xA1);
  offset += consumed;
  CHECK(xcv_someip_decode_next(datagram, length, offset, &consumed, NULL, &method, &payload_length, NULL, NULL,
                               NULL, NULL, NULL) == XCV_OK);
  CHECK(method == 0x8002 && payload_length == 3 && consumed == 19 && datagram[offset + 16] == 0xB1);
  offset += consumed;
  CHECK(offset == 37);
  CHECK(xcv_someip_decode_next(datagram, length, offset, &consumed, NULL, NULL, NULL, NULL, NULL, NULL, NULL,
                               NULL) == XCV_E_INPUT);
  CHECK(consumed == 0);
  CHECK(xcv_someip_decode_next(datagram, length, length, &consumed, NULL, NULL, NULL, NULL, NULL, NULL, NULL,
                               NULL) == XCV_E_INPUT);

  /* A message with protocol version 2 is reported with its size so that it can be skipped. */
  memcpy(version_skip, datagram, 16);
  datagram[12] = 0x02;
  CHECK(xcv_someip_decode_next(datagram, 37, 0, &consumed, NULL, &method, NULL, NULL, NULL, NULL, NULL,
                               NULL) == XCV_SOMEIP_WRONG_PROTOCOL_VERSION);
  CHECK(consumed == 18 && method == 0x8001);
  CHECK(xcv_someip_decode_next(datagram, 37, consumed, &consumed, NULL, &method, NULL, NULL, NULL, NULL, NULL,
                               NULL) == XCV_OK);
  CHECK(method == 0x8002);
  memcpy(datagram, version_skip, 16);
  CHECK(xcv_someip_decode_next(NULL, 37, 0, &consumed, NULL, NULL, NULL, NULL, NULL, NULL, NULL, NULL) ==
        XCV_E_INPUT);
  CHECK(xcv_someip_decode_next(datagram, 37, 0, NULL, NULL, NULL, NULL, NULL, NULL, NULL, NULL, NULL) ==
        XCV_E_INPUT);
}

static void null_and_wrong_handles(void) {
  uint8_t d[8] = {0};
  size_t n = 0;
  void* p05 = xcv_e2e_p05_create(0x1234, 0, 1, 8);
  CHECK(xcv_e2e_p11_protect(NULL, d, 8) == XCV_E_INPUT);
  CHECK(xcv_e2e_p11_check(NULL, d, 8, 1) == XCV_E_INPUT);
  CHECK(xcv_e2e_p05_protect(NULL, d, 8) == XCV_E_INPUT);
  CHECK(xcv_secoc_p1_verify(NULL, d, 8, &n) == XCV_E_INPUT);
  CHECK(xcv_e2e_p11_protect(p05, d, 8) == XCV_E_INPUT);   /* wrong handle kind */
  CHECK(xcv_secoc_p1_protect(p05, d, 4, d, 8, &n) == XCV_E_INPUT);
  xcv_e2e_p11_destroy(p05);                               /* ignored: wrong kind */
  CHECK(xcv_e2e_p05_protect(p05, d, 8) == XCV_OK);       /* still alive */
  xcv_e2e_p05_destroy(p05);
  xcv_e2e_p05_destroy(NULL);
  xcv_e2e_p11_destroy(NULL);
  xcv_secoc_p1_destroy(NULL);
}

int main(void) {
  printf("[ RUN      ] capi.c\n");
  e2e_p05();
  e2e_p11();
  secoc();
  signals_and_helpers();
  someip_datagram_walk();
  null_and_wrong_handles();
  printf("[ %s ] capi.c: %lu checks, %lu failures\n", failures == 0 ? "      OK" : "  FAILED", checks, failures);
  return failures == 0 ? 0 : 1;
}
