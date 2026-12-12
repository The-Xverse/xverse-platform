# Slice A evidence: codec and stack (T001–T011)

Status: CANDIDATE EVIDENCE for review (T050). Recorded 2026-12-12 on the uncommitted worktree of
branch `feat/026-xcom-vehicle-network-protocols` (HEAD `01f265e3b`). Nothing here is an acceptance.

## Files

| File | Content |
|---|---|
| `tool-versions.txt` | Host and container tool versions, image IDs, Zephyr revision |
| `host-build.log` | Clean standalone configure + build (`/dev/shm/xcv-build`, gcc 11.4, `-Werror`) |
| `host-ctest.log` | `ctest -V`: 11/11 tests passed, per-suite check counts |
| `host-variants.log` | ASan+UBSan (10/10, symbol test excluded), Release (11/11), clang 12 (11/11) |
| `freestanding-check.log` | Archive symbol check (passes) and a negative control (malloc/`new` rejected) |
| `zephyr-build.log` | `west build -b native_sim/native/64` in `aeb-twin-toolchain:v2`, exit 0, flags |
| `zephyr-run.log` | `zephyr.exe`: 10/10 suites, 1400 checks, 0 failures, exit 0 |
| `zephyr-build-v1-failure.log` | `aeb-twin-toolchain:v1` cannot build Zephyr (no `pyelftools`) |
| `reference/`, `reference-output.log` | Independent bitwise Python and OpenSSL CLI confirmations |

## Check counts (host and Zephyr identical)

crc 20, e2e_p05 42, e2e_p11 171, crypto 13, secoc 810, someip 40, someip_sd 73, canfd 69,
stack.someip_sd 121, stack.protected_pdu 41 — total 1400 checks, 0 failures.

## Vector confirmation (SC-001)

The expected values in the C++ tests were confirmed with implementations that share no code with
the C++ sources (`reference-output.log`):

| Vector | Source | Expected | Independent result |
|---|---|---|---|
| CRC-16 CCITT-FALSE check `123456789` | catalogue | 0x29B1 | 0x29b1 (Python) |
| CRC-8 SAE J1850 check `123456789` | catalogue | 0x4B | 0x4b (Python) |
| CRC example inputs (7) | PRS E2E CRC example tables | see test | identical (Python) |
| P05 Table 6.27 (DataID 0x1234, len 8, offset 0) | PRS E2E | `1c ca 00 …` | identical |
| P05 Table 6.28 (len 16, offset 64) | PRS E2E | bytes 8..9 `28 91` | identical |
| P11 BOTH counter 0 / 1 (Tables 6.48/6.49) | PRS E2E | `cc 00` / `91 01` | identical |
| P11 NIBBLE counter 0 / 1 (Tables 6.50/6.51) | PRS E2E | `2a 10` / `77 11` | identical |
| P11 NIBBLE offset 64 (Table 6.52) | PRS E2E | bytes 8..9 `7d 10` | identical |
| AES-128 FIPS-197 C.1 and Appendix B | FIPS-197 | `69c4e0d8…` / `3925841d…` | identical (OpenSSL) |
| AES-CMAC RFC 4493 examples 1–4 | RFC 4493 | `bb1d6929…` … `51f0bebf…` | identical (OpenSSL) |
| SecOC P1 DataID 0x0102, `deadbeef`, FV 1 (64 bit) | derived | PDU `deadbeef 01 bcc79e` | CMAC `bcc79ed2…` (OpenSSL) |
| SecOC P1 8-bit FV 1 / FV 0x102 | derived | `e05378` / `d1bab0` | identical (OpenSSL) |

The SecOC rows are derived known answers (no official SecOC Profile 1 vector is published in the
PRS); they confirm the DataToAuthenticator layout used by the code, not conformance to another stack.

## Specification observations (no PRS prose reproduced)

1. P05 Table 6.27 prints the first CRC byte as `0x01c`; it is `0x1c` (confirmed by computation).
2. SC-001 counts 6 E2E vectors; the PRS contains 7 example tables (6.27, 6.28, 6.48–6.52, the last
   being P11 NIBBLE at offset 64). All 7 are tested.
3. P11 parameters `MaxNoNewOrRepeatedData` / `SyncCounterInit` appear only in example Table 6.46, not
   in PRS_E2E_00893 nor in the 6.12.3 check algorithm; they are not implemented.
4. P11 check: the received counter value 0x0F (outside 0..14) is not covered by the check flow; the
   code returns ERROR. The initial receiver counter and the point where the stored counter is updated
   are not stated normatively; the code updates it for every non-ERROR outcome.
5. SecOC PRS_SecOc_00105 bit-position wording is ambiguous for non-byte freshness lengths; the code
   accepts only whole-byte freshness lengths (8..64 bits). Freshness reconstruction from the 8
   transmitted bits follows the usual FvM rule; it is not normative PRS text (PRS_SecOc_00306/00309
   only bound the number of verification attempts).
6. PRS_SOMEIPSD_00842 (table of entry types) shows types that conflict with 0x06/0x07 in
   PRS_SOMEIPSD_00386/00391 in the extracted text; the code follows 00386/00391.

## Reproduce

```sh
cmake -S src/xverse/xcom_vehicle -B /dev/shm/xcv-build -G Ninja && ninja -C /dev/shm/xcv-build \
  && ctest --test-dir /dev/shm/xcv-build --output-on-failure
# Zephyr (see zephyr-build.log for the full docker command; image v2, not v1)
```
