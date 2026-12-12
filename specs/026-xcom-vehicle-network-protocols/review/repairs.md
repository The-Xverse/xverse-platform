# Repair pass (T051) — capability 026 X-COM vehicle network protocols

- **Date:** 2026-12-12
- **Input:** `review/findings.md` (RF-001..RF-014, recorded before repair by the separate review pass,
  T050). That record and `review/integration-findings.md` are unchanged by this pass.
- **Performed by:** a Claude subagent under the implementer's standing delegation. Each disposition below
  is the implementer's decision under that delegation. None of them is author acceptance (T052).
- **Candidate:** worktree `platform-026`, branch `feat/026-xcom-vehicle-network-protocols`, base
  `01f265e3b`, uncommitted change set. Hashes of the change set after this pass are in
  `evidence/t051/10-hashes.txt`.
- **Boundaries kept:** `src/xverse/xcom/**` was not modified. `provider.hpp` and `provider.cpp` keep the
  hashes recorded in slice C. No sudo was used. No container or running process was touched. Nothing
  was written to `.x-verse-build/aeb-twin/build/**` or to the consumer repository. Builds ran in
  `<scratch>` = `/tmp/claude-1000/s/378435317529/scratchpad/t051-build`.
- **Regression-test method:** every new regression test was run once without its repair, and the
  failing output is in `evidence/t051/05-regression-checks.log`. Two methods were used:
  - *baseline*: the new test against a copy of `src/xverse/xcom_vehicle` taken before any T051 edit;
  - *mutant*: the repaired code with only the repair under test removed, marked `MUTANT`.
  The two provider mutants were applied to the worktree file for one scratch build and then restored.
  The restored file's sha256 was compared and matched the repaired file.

## Summary

| ID | Severity | Disposition | Regression test |
|---|---|---|---|
| RF-001 | MAJOR | repaired (bounded resynchronization) + documented limitation (one-sided restart, forgery margin) | `codec.secoc` `resynchronization_after_gap`; `stack.protected_pdu` `secoc_resynchronization_counters` |
| RF-002 | MAJOR | repaired | `stack.someip_sd` `two_instances_on_one_node` |
| RF-003 | MINOR | repaired (fingerprint guard) + documented buffer rule | `stack.someip_sd` `shared_receive_buffer_is_detected` |
| RF-004 | MINOR | repaired (new `xcv_someip_decode_next`) + documented `decode_header` scope | `capi.c` `someip_datagram_walk`; `capi.python` decode_next check; `capi_exports` |
| RF-005 | MAJOR | partially repaired: host evidence regenerated with a whole-change-set hash manifest; Zephyr and vcan-container re-runs remain with the implementer | evidence `evidence/t051/01`–`05`, `10-hashes.txt` |
| RF-006 | MINOR | repaired (task status corrected to partial) | n/a (documentation) |
| RF-007 | MINOR | repaired (`XCV-E078`, `XCV-E079`) | `cases.json` E078 ×2; `test_p05_codec_bound_is_enforced`; `test_p11_bound_matches_prs_and_accepts_256_bits` |
| RF-008 | MINOR | documented limitation (payload-only runtimes) + scope emitted in the generated C++ | `test_header_emits_the_e2e_data_scope`; header compile test; provider `HeaderInclusiveE2EScopeIsRejected` |
| RF-009 | MINOR | repaired (ADR wording) | n/a (documentation) |
| RF-010 | MINOR | repaired (SADS XVE-SYS-0153 → Deferred (unchanged)) | n/a (documentation) |
| RF-011 | NIT | repaired | `stack.someip_sd` `wrong_protocol_version_skips_one_message` |
| RF-012 | NIT | repaired (`TxStatus::no_subscribers`, `RouteCounters::tx_no_subscribers`) | provider `ItemPayloadMustMatchAuthenticLength` (extended) |
| RF-013 | NIT | repaired (key redaction) + documented limitation (MACsec without replay protection) | `test_macsec_key_material_is_redacted_in_output` |
| RF-014 | NIT | documented (use after destroy is undefined behaviour) | n/a (documentation) |

## Per finding

### RF-001 — SecOC freshness resynchronization (MAJOR)
- **Disposition:** repaired, with a declared limitation.
- **Change:** after every reconstruction candidate fails MAC verification (`1 + verify_attempts`), the
  receiver tries `resync_windows` further candidates. Each candidate keeps the received 8 freshness bits
  and advances the upper part by one more 256-value window. The new field
  `SecOcProfile1Config::resync_windows` defaults to `kSecOcDefaultResyncWindows = 16`, and 0 disables
  the windows. A loss of up to 16 × 256 consecutive PDUs is therefore recovered by the next authentic
  PDU. Every candidate must still be greater than the last accepted value and within the freshness
  length, so a replay stays rejected. `SecOcRxResult` gains `resynchronized` (accepted through a
  window) and `resync_exhausted` (verification failure after all windows). `ProtectedPduCounters`
  gains, appended at the end, `rx_secoc_resynchronized` and `rx_secoc_resync_exhausted`. The C ABI
  signatures are unchanged; its receive direction uses the codec default of 16 windows (documented in
  `xcv_capi.h` and `contracts/capi.md`). The binding table and generator are unchanged, so every
  runtime uses the default.
- **Declared limitation:** this text is in `secoc.hpp`, ADR-0022 §5 and `spec.md` Edge Cases.
  - A forger can always reach the resynchronization candidates. A random forged PDU is therefore
    accepted with probability up to (1 + verify_attempts + resync_windows) × 2^-24 on *every*
    reception, not only during an actual desynchronization. The 24-bit truncated MAC thus loses
    log2(1 + verify_attempts + resync_windows) bits of forgery margin: about 4.1 bits with the
    defaults (0, 16), leaving about 19.9 effective bits.
  - A PDU that fails verification costs up to 17 CMAC computations with the defaults.
  - Gaps beyond the windows and one-sided restarts are not recovered. For example, a receiver
    restarted at 0 while the sender continues at 5000 is 19 windows away. Recovering these cases needs
    freshness-value synchronization, which is not implemented. Such PDUs keep failing and are counted
    in `rx_secoc_resync_exhausted`.
- **Files:** `include/xverse/xcom_vehicle/codec/secoc.hpp`, `src/codec/secoc.cpp`,
  `include/xverse/xcom_vehicle/stack/protected_pdu.hpp`, `src/stack/protected_pdu.cpp`, `xcv_capi.h`
  (comment), `tests/codec_secoc_test.cpp`, `tests/stack_protected_pdu_test.cpp`, ADR-0022 §5,
  `spec.md`, `contracts/capi.md`. The existing `loss_and_verify_attempts` test now sets
  `resync_windows = 0` so that it still exercises `verify_attempts` alone.
- **Regression tests:**
  - `codec.secoc` `resynchronization_after_gap` checks the following cases:
    - a gap of 300 recovers (flagged `resynchronized`), and the next PDU is ordinary;
    - three replays after the resynchronization are rejected (`resync_exhausted`): an old accepted PDU,
      a PDU captured during the gap, and the last accepted PDU;
    - a loss of exactly 16 × 256 is recovered, and a loss of 17 × 256 is rejected with the state
      unchanged;
    - the one-sided restart case 0 against 5000 is rejected (the declared limitation);
    - `resync_windows = 0` does not recover a gap of 300.
  - `stack.protected_pdu` `secoc_resynchronization_counters` checks the counters and that E2E P05 then
    reports `wrong_sequence` for the gap.
- **Fails without repair:** with the mutant `total = reconstruction` (windows removed), `codec.secoc`
  has 11 failures and `stack.protected_pdu` has 6 failures (`05-regression-checks.log`).
- **Result:** pass (852 and 352 checks, including the ASan/UBSan build).

### RF-002 — two instances of one service on one multi-entity node (MAJOR)
- **Disposition:** repaired.
- **Change:** in shared mode, `SdServer::handle_subscribe` leaves every Subscribe and StopSubscribe entry
  that does not match its own (service, instance, major version) to the sibling entity, with no Nack and
  no counting. Previously it compared the service ID only. Non-shared mode is unchanged: non-matching
  entries still get a Nack. The declared deviation in the header comment now covers instance and major
  version.
- **Files:** `include/xverse/xcom_vehicle/stack/someip_sd_server.hpp`, `tests/stack_sd_test.cpp`.
- **Regression test:** `stack.someip_sd` `two_instances_on_one_node` runs instances 1 and 2 of 0x1234
  on one node with a shared session table, and two clients. Both clients end subscribed to their own
  instance; Nacks are 0 at both clients and both servers; each server has 1 subscriber.
- **Fails without repair:** against the pre-repair headers, lines 603–610 fail: 5 Nacks at each client
  and server, and client 1 is not subscribed.
- **Result:** pass.

### RF-003 — SdClient pending cursor with a shared buffer (MINOR)
- **Disposition:** repaired (detection guard) and documented.
- **Change:** when `receive_event` reads a datagram, it stores an FNV-1a 64 fingerprint over the
  datagram bytes and the length. Before it resumes a pending datagram, it recomputes the fingerprint
  over the same range. If the bytes changed, it drops the unreturned remainder and counts it once in
  `events_rejected`. The `receive_event` comment now states that the buffer belongs to the client until
  a call returns `std::nullopt` and must not be shared with another client before then. It also states
  that the guard detects a foreign overwrite but cannot undo it. Today's consumers (provider `pump()`
  and `vc_hpc`) drain to `nullopt` and are unaffected.
- **Files:** `include/xverse/xcom_vehicle/stack/someip_sd_client.hpp`, `tests/stack_sd_test.cpp`.
- **Regression test:** `stack.someip_sd` `shared_receive_buffer_is_detected` reproduces the review probe
  `probe_shared_buffer`: two instances, two clients and one shared buffer, with equal-length datagrams
  so that only the byte fingerprint can distinguish them. Client A no longer returns client B's bytes:
  `a2` is empty and `events_rejected` is +1. B's own cursor is intact, and A works again with a fresh
  datagram.
- **Fails without repair:** against the pre-repair headers, lines 697–699 fail. `a2` returns
  instance-2 data and `events_received` is 2.
- **Result:** pass.

### RF-004 — C ABI decode of multi-message datagrams (MINOR)
- **Disposition:** repaired (additive C ABI function) and documented.
- **Change:** the new export
  `int xcv_someip_decode_next(data, length, offset, size_t* consumed, service, method, payload_length, client, session, interface_version, message_type, return_code)`
  decodes the message at `offset` and returns its size in `*consumed`. Its return values:
  - `XCV_OK`;
  - `XCV_SOMEIP_WRONG_PROTOCOL_VERSION` (new constant 1), with the header and `*consumed` set so that
    the caller can skip the message;
  - `XCV_E_INPUT` for NULL, `offset >= length`, or a size error, with `*consumed = 0`.

  `xcv_someip_decode_header` is unchanged; `xcv_capi.h` and `contracts/capi.md` now say that it decodes
  only the first message and ignores trailing bytes. The export check now expects 20 symbols. The
  version script (`xcv_*`) is unchanged.
- **Files:** `include/xverse/xcom_vehicle/capi/xcv_capi.h`, `src/capi/xcv_capi.cpp` (shared
  `store_header` helper), `cmake/check_capi_exports.cmake`, `tests/capi/capi_test.c`,
  `tests/capi/capi_smoke.py`, `contracts/capi.md`.
- **Regression tests:**
  - `capi.c` `someip_datagram_walk` uses two messages and a truncated trailing header. It checks that
    `decode_header` sees only the first message, that `decode_next` walks both and then reports the
    size error, the version-2 skip, and NULL handling.
  - `capi.python` walks a three-message datagram in which the middle message has protocol version 2,
    plus a trailing byte, through ctypes.
  - `capi_exports` checks the symbol set.
- **Fails without repair:** the new smoke test against the pre-repair `.so` fails with
  `undefined symbol: xcv_someip_decode_next`, and the C test does not link.
- **Result:** pass (capi.c 114 checks, capi.python 41 checks, exports match).

### RF-005 — evidence binding (MAJOR)
- **Disposition:** partially repaired. Within this pass's scope, the host evidence was regenerated
  after all edits, and a hash manifest covers the whole change set. Not done here, by instruction: the
  Zephyr `native_sim` run (SC-004), the vcan-container runs (POSIX SocketCAN and CAN provider tests,
  which skip on this host), the twin evidence, and the re-marking of T010/T011. The implementer
  performs those over the code hashed in `evidence/t051/10-hashes.txt`.
- **Files:** `evidence/t051/00-environment.txt`, `01-standalone-ctest.log`,
  `02-asan-ubsan-ctest.log`, `03-python.log`, `04-providers-host-ctest.log`,
  `05-regression-checks.log`, `10-hashes.txt`.
- **Result:** see Verification.

### RF-006 — T022 marked done although gPTP never synchronized (MINOR)
- **Disposition:** repaired.
- **Change:** `tasks.md` T022 is now `[ ]` with the note "partial: VLAN, MACsec, PRP, taprio realized;
  gPTP monitor-only, UNCALIBRATED without CAP_SYS_TIME — evidence: evidence/slice-b/00-summary.json".
- **Regression test:** not applicable (task status).

### RF-007 — compiler length bounds for E2E P11 and P05 (MINOR)
- **Disposition:** repaired.
- **Change:** `_check_layout` now checks the E2E DataLength, which is the protected-data bits including
  the 64 SOME/IP header bits in the header-inclusive scope.
  - P11 above 256 bits gives `XCV-E078` "E2E Profile 11 protected data exceeds 256 bits"
    (PRS_E2E_00893).
  - P05 above the codec maximum gives `XCV-E079` "E2E Profile 5 protected data exceeds the codec
    maximum". The maximum is `kMaxDataLengthBits = 4096 * 8` in `e2e_p05.cpp`.

  The pointer is `…/e2e/profile`. E078 and E079 were the free codes after E077; E080 was already in
  use. The bounds are module constants `E2E_P11_MAX_DATA_LENGTH_BITS` and
  `E2E_P05_MAX_DATA_LENGTH_BITS`. `contracts/binding-table.md` lists both rules.
- **Files:** `src/xverse_xdl/xcom_vehicle_plan.py`, `tests/fixtures/xcom_vehicle/failures/cases.json`
  (two E078 cases, one line each), `tests/test_xcom_vehicle_plan.py`, `contracts/binding-table.md`.
- **Regression tests:**
  - The `cases.json` E078 cases cover P11 on the fixture event in the header-inclusive scope
    (352 bits) and in the payload scope (288 bits).
  - `test_p11_bound_matches_prs_and_accepts_256_bits` checks that exactly 256 bits is accepted.
  - `test_p05_codec_bound_is_enforced` covers XCV-E079. That bound sits above the schema's 1400-byte
    SOME/IP payload limit, so it cannot be reached through a fixture; the test lowers the module
    constant, as `test_signal_bound_is_enforced` does for E080, and checks that the value exactly at
    the bound is accepted.
  - `test_every_error_code_has_a_negative_test` now lists E079 as monkeypatch-covered.
- **Fails without repair:** with the mutant check removed, both E078 fixture cases and the E079 test
  fail.
- **Result:** pass.

### RF-008 — header-inclusive SOME/IP E2E scope (MINOR)
- **Disposition:** documented limitation. The v0.1 runtimes are payload-only, and the scope is emitted
  in the generated C++ tables.
- **Change:**
  - `contracts/binding-table.md` and `spec.md` US2 scenario 4 now say that the header-inclusive scope
    is table-level (PRS) only. The v0.1 `SomeIpProvider` and the consumers execute
    `dataScope: payload` only.
  - `SomeIpProvider` already rejected a header-inclusive entry at prepare with `invalid_descriptor`,
    because its DataLength includes the 64 header bits. This is now stated in `someip_provider.hpp`
    and on `protection_matches` (`provider_common.hpp`), and pinned by a test. No rejection logic was
    added in `src/xverse/xcom`.
  - The generator emits `enum class E2EDataScope { kWholePdu, kHeaderInclusive, kPayload }` and a
    trailing `E2EParams::data_scope` member: `kWholePdu` for CAN frames, and `kHeaderInclusive` or
    `kPayload` for SOME/IP.
  - The canonical JSON, and therefore the digests, is unchanged.
  - The consumer `vc_hpc` builds its own `ProtectedPduConfig` and does not read `E2EParams`
    (read-only check).
  - The comment in the SOME/IP live test now says that its offset 64 is payload-relative.
- **Files:** `src/xverse_xdl/xcom_vehicle_plan.py`, `tests/test_xcom_vehicle_plan.py`,
  `include/xverse/xcom_vehicle/providers/someip_provider.hpp`, `provider_common.hpp` (comment),
  `tests/providers/providers_binding_tests.cpp`, `tests/providers/providers_someip_live_tests.cpp`
  (comment), `contracts/binding-table.md`, `spec.md`.
- **Regression tests:**
  - `test_header_emits_the_e2e_data_scope` checks the scope in the header literals.
  - `test_header_compiles_when_a_cxx_compiler_is_available` gains two `static_assert`s on
    `data_scope`.
  - The provider test `XcvProviderBinding.HeaderInclusiveE2EScopeIsRejected` checks that a
    header-inclusive entry is rejected with `invalid_descriptor` before any socket opens, and that
    the payload-scope equivalent prepares.
- **Fails without repair:**
  - With the generator mutant (scope always `kWholePdu`), the scope test and the header compile test
    fail.
  - The provider rejection existed before this pass, so a "without repair" failure does not apply.
    Instead, a mutant that removes the P05 DataLength check in `protection_matches` makes the provider
    test fail, which shows that the test pins the behaviour.
- **Result:** pass.

### RF-009 — ADR-0022 conformance wording (MINOR)
- **Disposition:** repaired.
- **Change:** ADR-0022 §3 now says that conformance is established by the E2E examples, the FIPS-197
  and RFC 4493 vectors and the CRC check values (slice A). For SOME/IP and SOME/IP-SD, it "is to be
  established … by live interoperability with vsomeip … (tasks T040/T041; no interoperability
  evidence is bound yet)".
- **Regression test:** not applicable (documentation).

### RF-010 — SADS disposition XVE-SYS-0153 (MINOR)
- **Disposition:** repaired.
- **Change:** in the `spec.md` SADS table, XVE-SYS-0153 is now "Deferred (unchanged)". The note says
  that the capability provides demonstration-grade SecOC and MACsec only: simulation-grade AES-CMAC,
  fixed demonstration keys, no key management, and MACsec without replay protection (ADR-0022 §5).
  The Security baseline keeps transport security.
- **Regression test:** not applicable (documentation).

### RF-011 — an unexpected protocol version discards the rest of the datagram (NIT)
- **Disposition:** repaired.
- **Change:**
  - In `SdServer::handle_datagram` and `SdClient::handle_datagram`, a `wrong_protocol_version` message
    is counted in `malformed_dropped` and skipped. `MessageReader` has already advanced past it, so the
    loop continues with the rest of the datagram. Size errors still discard the rest.
  - In `SdClient::receive_event`, a `wrong_protocol_version` message with `consumed > 0` advances the
    cursor and is counted in `events_rejected`.
  - Both behaviours are documented in the headers.
- **Files:** `someip_sd_server.hpp`, `someip_sd_client.hpp`, `tests/stack_sd_test.cpp`.
- **Regression test:** `stack.someip_sd` `wrong_protocol_version_skips_one_message` sends a
  [version 2 | valid] pair each time:
  - Subscribe pair to the server: one Ack, one subscriber, `malformed_dropped` 1;
  - Offer pair to a client: the service becomes available;
  - notification pair to a subscribed client: the valid event is delivered and 1 message is rejected.
- **Fails without repair:** against the pre-repair headers, lines 740–741, 765 and 780–782 fail.
- **Result:** pass.

### RF-012 — submit with zero subscribers counted as transmitted (NIT)
- **Disposition:** repaired. The change lies entirely in `src/xverse/xcom_vehicle/**`, so
  `src/xverse/xcom` is not involved and the finding is not deferred.
- **Change:**
  - The new `detail::TxStatus::no_subscribers` is returned by `SomeIpProvider::transmit` when
    `send_event` reached nobody without a send failure.
  - `submit()` then returns `accepted`: SOME/IP events are fire-and-forget, so this is unchanged for
    callers. It increments `submitted` and the new `RouteCounters::tx_no_subscribers`, appended at the
    end, and no longer increments `transmitted`.
  - The E2E counter and the SecOC freshness are still consumed, as on a real sender. This is
    documented in `provider_common.hpp`.
- **Files:** `include/xverse/xcom_vehicle/providers/provider_common.hpp`,
  `src/providers/someip_provider.cpp`, `tests/providers/providers_binding_tests.cpp`.
- **Regression test:** `XcvProviderBinding.ItemPayloadMustMatchAuthenticLength` was extended. After an
  accepted submit with no subscriber, it checks `submitted` 1, `tx_no_subscribers` 1, `transmitted` 0
  and `tx_failures` 0.
- **Fails without repair:** with the mutant `no_subscribers` branch removed, lines 184–185 fail
  (`tx_no_subscribers` is 0 and `transmitted` is 1).
- **Result:** pass (scratch platform-root build).

### RF-013 — MACsec key material in transcripts; no replay protection (NIT)
- **Disposition:** repaired (redaction) and documented limitation (replay protection off). Enabling
  `replay on window N` was not chosen because it would change the realized links and needs a new
  slice-B namespace run; the review prefers listing the limitation.
- **Change:**
  - `redact(argv)` replaces the key material that follows `key <key-id>` in `ip macsec … key` argv
    with `<redacted>`.
  - It is used for the runner's command echo, for its failure message, and for the `plan` text and
    JSON output.
  - The executed argv is unchanged.
  - The tool docstring and ADR-0022 §5 list "MACsec without replay protection (`replay off`, kernel
    default) and without MKA".
  - Existing slice-B transcripts (for example `evidence/slice-b/60-gptp.txt`) still contain the
    demonstration keys; they were not rewritten, because they are recorded evidence.
- **Files:** `tools/xcom_vehicle/xcom_vehicle_vnet.py`, `tools/xcom_vehicle/test_xcom_vehicle_vnet.py`,
  ADR-0022 §5.
- **Regression test:** `test_macsec_key_material_is_redacted_in_output` checks four things:
  - the realized argv keeps the keys;
  - `plan` in both text and JSON contains `<redacted>` and no key hex;
  - the runner echo and the `VnetError` message are redacted;
  - `subprocess.run` (monkeypatched) receives the real argv.
- **Fails without repair:** with the mutant `redact()` returning the argv unchanged, the test fails.
- **Result:** pass (13 vnet tests).

### RF-014 — C ABI handle tag versus stale handles (NIT)
- **Disposition:** documented.
- **Change:** `xcv_capi.h` and `contracts/capi.md` state that using a handle after its `*_destroy`,
  including a second `*_destroy`, is undefined behaviour. The tag only rejects a live handle of the
  wrong kind.
- **Regression test:** not applicable. The behaviour is undefined by contract, and a test would itself
  be undefined behaviour.

## Verification

All commands ran after the last code edit. Each log carries its exact commands. `<scratch>` stands
for `/tmp/claude-1000/s/378435317529/scratchpad/t051-build`.

| Log | Command (summary) | Result |
|---|---|---|
| `evidence/t051/01-standalone-ctest.log` | `cmake -S src/xverse/xcom_vehicle -B <scratch>/ev-debug -G Ninja -DCMAKE_BUILD_TYPE=Debug && cmake --build … && ctest -V` | build exit 0, 0 warnings; 16/16 passed, of which `posix_socketcan_test` was skipped (exit 77, no vcan on the host); `freestanding_symbols` passed |
| `evidence/t051/02-asan-ubsan-ctest.log` | same subtree with `-fsanitize=address,undefined -fno-sanitize-recover=all`; ctest without `freestanding_symbols` and `capi_python_smoke`; then the ctypes smoke with the sanitizer runtimes preloaded | build exit 0; 14/14 passed (socketcan skipped); python smoke 41 checks, 0 failures; no sanitizer report |
| `evidence/t051/03-python.log` | `env -u PYTHONPATH -u AMENT_PREFIX_PATH PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 uv run --offline --with pytest python -m pytest -v -p no:cacheprovider tests/test_xcom_vehicle_plan.py tools/xcom_vehicle/test_xcom_vehicle_vnet.py tests/test_xcom_plan.py` | 111 passed (105 before T051 + 6 new) |
| `evidence/t051/04-providers-host-ctest.log` | scratch platform-root build (`-DBUILD_TESTING=ON`, X-COM prefix `toolchains/xcom-prefix-026`, T025 GTest), provider test targets only; `ctest -L xcom-vehicle-providers` | 15/15 passed, of which the 5 CAN tests were skipped (no vcan on the host) |
| `evidence/t051/05-regression-checks.log` | baseline and mutant runs described above | each new regression test fails without its repair |
| `evidence/t051/10-hashes.txt` | `sha256sum` over the change set (generated last) | — |

Check counts per suite (Debug and ASan/UBSan are identical):

| Suite | Checks | Before T051 |
|---|---|---|
| codec.crc | 20 | 20 |
| codec.e2e_p05 | 42 | 42 |
| codec.e2e_p11 | 171 | 171 |
| codec.crypto | 13 | 13 |
| codec.secoc | 852 | 810 |
| codec.someip | 40 | 40 |
| codec.someip_sd | 73 | 73 |
| codec.canfd | 69 | 69 |
| stack.someip_sd | 197 | 157 |
| stack.protected_pdu | 352 (the 300-PDU gap test checks every send) | 41 |
| posix.udp | 50 | 50 |
| capi.c | 114 | 95 |
| capi.python | 41 | 37 |

The "Before T051" column was measured on the pre-repair copy (`<scratch>/baseline`, Debug).

Not run in this pass, and left to the implementer: the Zephyr `native_sim/native/64` build and run, the
vcan container runs (POSIX SocketCAN, CAN provider tests, contract suite on SocketCAN), the full
platform-root CTest, the vnet namespace proof, live vsomeip, and the running twin.

The X-COM core is untouched:
- `git diff --stat HEAD -- src/xverse/xcom tests/xcom` and `git status --short` on those paths are empty;
- `sha256` of the working-tree `provider.hpp` and `provider.cpp` equals `git show HEAD:` (`d9232993…`
  and `8451521c…`, as recorded by the review).

`evidence/t051/10-hashes.txt` is plain `sha256sum` output, checkable with `sha256sum -c` from the
worktree root. It covers every regular file of `src/xverse/xcom_vehicle/**`,
`src/xverse_xdl/xcom_vehicle_*.py`, `xdl/profiles/xcom-vehicle-v0.1.schema.json`,
`tools/xcom_vehicle/*` (the pre-existing `__pycache__/` bytecode excluded),
`tests/test_xcom_vehicle_plan.py`, `tests/fixtures/xcom_vehicle/**`, `docs/adr/ADR-0022*` and the root
`CMakeLists.txt`. It was generated after all other edits of this pass.

## RF-005 completion (implementer, 2026-12-12)

The remaining re-runs were made over the frozen change set (`evidence/t051/10-hashes.txt` verified
first): Zephyr `native_sim/native/64` build and run, POSIX and provider tests in the vcan container, and
the full root build and CTest. Index: `evidence/rf005/README.md`. The first root CTest (`31-root-ctest.log`)
was run without the X-COM dependency prefix on the loader path and 12 gRPC client tests could not load
`libgrpc.so.10`; the rerun with the documented `LD_LIBRARY_PATH` (`31b-root-ctest-with-prefix.log`) passed
557/557. Both logs are kept. Disposition: RF-005 repaired.
