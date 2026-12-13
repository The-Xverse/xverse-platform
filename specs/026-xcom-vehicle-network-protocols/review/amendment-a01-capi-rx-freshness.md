# Amendment A-01 — C ABI v0.2: last accepted SecOC freshness value

- **Date:** 2026-12-13
- **Status:** CANDIDATE, pending the author's acceptance. Nothing here is an acceptance.
- **Authorization:** on 2026-12-13 the author asked for an X-COM C ABI getter for the accepted SecOC
  freshness value ("go with x-com c abi getter").
- **Candidate:** branch `feat/xcom-secoc-accepted-freshness`, commit `00c191e8d`, base `origin/main`
  `e20015f11`. Capability 026 was merged into main as `a91ebdabd`.
- **Maturity:** unchanged (partial). **SADS:** XVE-SYS-0153 stays Deferred. The SecOC profile stays
  demonstration-grade: no key management and no freshness value manager.

## Problem

The C ABI v0.1 returned only the status and the authentic length from `xcv_secoc_p1_verify`. The codec
also knows the full freshness value it accepted (`SecOcRxResult::freshness_value`,
`SecOcProfile1Rx::last_accepted()`), but the ABI did not expose it. As a result, a non-C++ receiver
that persists its freshness value across a restart had two options:
- Store a value mirrored from the 8 received bits. This value lags by 256 for each resynchronization
  window. Restored from it, the receiver resynchronizes again, and the lag grows with every restart.
- Recover the value by probing candidates with temporary handles.

A consumer, the brake/ESC model of the AEB E/E digital twin in `The-Xverse/autoverse`, took the first
option. After repeated restarts it rejected every brake request (consumer finding F-11).

## Change (contract v0.2, additive)

- `int xcv_secoc_p1_rx_freshness(void* h, uint64_t* last_accepted)` stores the receive direction's
  last accepted full freshness value:
  - `initial_freshness` until the first `XCV_SECOC_OK`;
  - after that, the value of the latest `XCV_SECOC_OK`, including a value accepted through
    resynchronization.

  Failed verifications do not change it. The function returns `XCV_OK`. It returns `XCV_E_INPUT`
  for a NULL or wrong-kind handle or a NULL pointer, and leaves `*last_accepted` unchanged.
- **Symbol version.** The symbol has its own node, `XCV_CAPI_0.2`, which depends on `XCV_CAPI_0.1`.
  The 20 v0.1 symbols keep `XCV_CAPI_0.1`.
- **Compatibility.**
  - Consumers built against v0.1 are unaffected.
  - A consumer that needs v0.2 fails at symbol lookup on a v0.1 library, so it can detect the
    version.
  - `xcv_version` reports `capi 0.2`.
- **Export check.** `check_capi_exports.cmake` now also checks each symbol's version node.
- **Persistence.** Persisting the value is the caller's responsibility; the contract states this.

## Verification (evidence/a01, bound to `00c191e8d`, built from `git archive` of the commit)

| Record | Result |
| --- | --- |
| `01-standalone-ctest.log` (Debug) | 16/16 passed, 0 build warnings |
| `02-asan-ubsan-ctest.log` | 14/14 passed (same exclusions as T051) |
| `03-exports.log` | 21 symbols; `xcv_secoc_p1_rx_freshness@@XCV_CAPI_0.2`, the rest `@@XCV_CAPI_0.1` |
| `04-mutations.log` | getter returning 0: C test and ctypes smoke fail; symbol in `XCV_CAPI_0.1`: export check fails |

The C test covers:
- the initial value;
- the value after successful verifications;
- an unchanged value after a replay failure;
- a value accepted through resynchronization (700);
- a receiver created from the reported value, which accepts the next PDU without resynchronizing;
- NULL and wrong-kind handles, and a NULL pointer.

The ctypes smoke test covers the value before and after resynchronization and a NULL handle.

`posix_socketcan_test` is skipped in this environment; it does not use the C ABI.

**Consumer check.** This is outside the platform and is not acceptance evidence for it. The autoverse
twin uses the getter when the library is v0.2 and falls back to probing on v0.1. Its tests pass on
both libraries.

## Separate review

Findings are recorded below before any repair (ADR-0020).

## Open

- The author's acceptance, then the merge into `main` and verification of the assembled platform.
