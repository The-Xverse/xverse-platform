# Separate review pass (T050) — capability 026 X-COM vehicle network protocols

- **Date:** 2026-12-12
- **Reviewer:** separate review pass (Claude subagent, not the implementer). The subagent could not
  write files; its record is saved here verbatim by the implementer, before any repair.
- **Status of this record:** findings recorded **before** repair (ADR-0020). Nothing here is an
  acceptance or a repair. All findings `open`.
- **Candidate:** worktree `platform-026`, branch `feat/026-xcom-vehicle-network-protocols`, base
  `01f265e3b`, uncommitted change set (`M CMakeLists.txt`; untracked ADR-0022, spec 026,
  `src/xverse/xcom_vehicle/`, `src/xverse_xdl/xcom_vehicle_{dbc,plan,schema}.py`,
  `xdl/profiles/xcom-vehicle-v0.1.schema.json`, `tools/xcom_vehicle/`, `tests/test_xcom_vehicle_plan.py`,
  `tests/fixtures/xcom_vehicle/`). No candidate commit exists, so paths/lines refer to the working tree
  as read on 2026-12-12 (file mtimes ≈17:25–18:30).
- **Severity scale:** BLOCKER / MAJOR / MINOR / NIT (NIT = ADVISORY of the constitution's review scale).

## Scope

Capability only (not the consumer twin):
- C++20 `src/xverse/xcom_vehicle/**`: codec (CRC, E2E P05/P11, AES-128, CMAC, SecOC P1, SOME/IP,
  SOME/IP-SD, CAN FD/DBC), stack (ports, SD session tables, SD server/client, protected PDU), POSIX
  adapters, providers, C ABI (`src/capi/xcv_capi.cpp`), tests.
- Python: `src/xverse_xdl/xcom_vehicle_plan.py` (+ `_dbc`, `_schema` as used), the schema,
  `tools/xcom_vehicle/xcom_vehicle_vnet.py` and their tests.
- Governance: ADR-0020, ADR-0022, spec/plan/tasks/contracts, evidence, SADS dispositions.
- IF-001..IF-006 not re-reported; IF-003 and IF-006 repairs reviewed (RF-002, RF-003, RF-004).

## Method

Read:
- Worktree `AGENTS.md`; constitution v2.1.0 read from `/home/jefferson/xverse-platform/.specify/memory/constitution.md`
  (not present in this worktree: `.specify/` untracked by commit 251e7ba38).
- ADR-0020, ADR-0022; spec, plan, tasks, both contracts, `integration-findings.md`, slice-a `vectors.md`,
  slice-c `README.md`, slice-b `00-summary.json` and selected logs, slice-c `30-hashes.txt`.
- All codec, stack, POSIX, provider, C-ABI sources (AES-128 internals: interfaces only; correctness rests
  on the FIPS-197 vectors).
- Compiler layout/E2E validation, canonical form and C++ emitter; vnet tool in full.
- Local AUTOSAR R24-11 PRS texts (E2E, SecOC, SOME/IP, SOME/IP-SD) under
  `.x-verse-build/aeb-twin/standards/` (outside the repository); clauses cited by identifier only.
- Consumer, read-only, to judge IF-006/C-ABI exposure: `autoverse/ee_twin/common/twin_bus.py` (CAN only),
  `vc_hpc/src/vc_hpc_main.cpp:222-238` (drains each client fully).

Run (all outside the worktree):

| Command | Result |
|---|---|
| `cmake -S <wt>/src/xverse/xcom_vehicle -B <scratch>/xcv-build -G Ninja -DCMAKE_BUILD_TYPE=Debug && ninja && ctest --output-on-failure` | 16/16 passed, `posix_socketcan_test` skipped (no vcan); `stack.someip_sd` 157 checks 0 failures |
| `ctest --test-dir .x-verse-build/aeb-twin/build/xcom-vehicle-026-slice-c` (no reconfigure; `ninja -n`: no work) | 16 pass, same skip |
| `env -u PYTHONPATH -u AMENT_PREFIX_PATH PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 PYTHONDONTWRITEBYTECODE=1 uv run --offline --with pytest python -m pytest -q -p no:cacheprovider tests/test_xcom_vehicle_plan.py tools/xcom_vehicle/test_xcom_vehicle_vnet.py tests/test_xcom_plan.py` | 105 passed |
| `sha256sum` provider.hpp/.cpp vs `git show HEAD:…`; `git diff --stat HEAD -- src/xverse/xcom tests/xcom` | equal (`d9232993…`, `8451521c…`); no diff; no untracked |
| `sha256sum -c` over the 27 entries of `30-hashes.txt` | all OK |
| `probes/probe_sd.cpp` (ASan+UBSan, worktree headers) | reproduces RF-002, RF-003 |
| `stack_sd_test.cpp` vs headers whose `receive_event` is replaced by a reconstructed single-message version | `bundled_datagram_messages` fails (lines 549, 554, 555): IF-006 test detects the defect class (reconstruction; original pre-repair code not available) |
| `probes/probe_secoc.cpp` | reproduces RF-001 |
| `probes/capi_probe.py` (`python3 -I`, scratch .so) | reproduces RF-004 |
| `probes/probe_compiler.py` | reproduces RF-007 |

Scratch: `/tmp/claude-1000/s/378435317529/scratchpad` (probes are review instruments, not candidate tests).
Not run: root build/CTest, provider gtest suites, vcan container runs, Zephyr, vnet namespace proof,
live vsomeip, the running twin (not touched).

## Findings

### RF-001 — SecOC freshness never resynchronizes after a gap > 255 PDUs or a one-sided restart (MAJOR)
- **Location:** `src/xverse/xcom_vehicle/src/codec/secoc.cpp:92-113`; `include/.../codec/secoc.hpp:51`
  (`verify_attempts = 0`); `src/capi/xcv_capi.cpp:192` (fixed 0). `verify_attempts` is not in the
  schema, compiler or provider bindings, so every runtime uses 0.
- **Statement:** The receiver reconstructs the full FV only from its last accepted FV and 8 transmitted
  bits, trying `verify_attempts + 1` candidates. After > 255 consecutive lost PDUs (2.56 s at 100 Hz),
  or after a receiver restart while the sender keeps its counter (or the reverse), every later PDU fails
  MAC verification and `last_accepted_` never advances. Only "not persisted across re-preparation" is
  documented; no resync path exists.
- **Evidence:** `probe_secoc.cpp`: `gap 300: ok=0 fail=1000 … last_accepted=10 tx_next=1311`;
  `receiver restart vs sender FV 5000: ok=0 of 1000`. Not a PRS deviation (PRS_SecOc_00306/00309 only
  bound attempts; freshness management is outside the PRS), but it defeats the twin's fault-injection
  use (a cable cut or ECU restart permanently and silently rejects a protected signal).
- **Suggested repair:** decide a recovery mechanism in ADR/spec (acceptance window / exposed
  `verifyAttempts` / FV sync or restart epoch); at minimum declare the limitation, add a desync
  counter/status, and a test with a gap > 255.
- **Status:** open

### RF-002 — IF-003 repair incomplete: two instances of one service on a multi-entity node NACK each other's subscriptions (MAJOR)
- **Location:** `include/.../stack/someip_sd_server.hpp:458-459` (sibling filter on service ID only),
  `:477-481` (instance mismatch → Nack); `src/providers/someip_provider.cpp:13-15` (entities keyed by
  service and instance).
- **Statement:** A shared-table `SdServer` still processes Subscribe entries with its own service ID but
  another instance ID and NACKs them as unknown. With instances 1 and 2 on one node, the instance-1
  client receives Ack and Nack. The compiler (unique service/instance) and the provider admit this
  configuration.
- **Evidence:** `probe_multi_instance_node`: `client: acks=5 nacks=5 state=3 (nacked); server b nacked=5`.
  The `shared_node_session_table` test uses different service IDs, so it cannot catch this.
- **Suggested repair:** in shared mode leave every Subscribe/StopSubscribe entry that does not match this
  entity's (service, instance, major) to the sibling; add a two-instance regression test.
- **Status:** open

### RF-003 — IF-006 repair: pending cursor trusted after another consumer overwrote a shared buffer (MINOR)
- **Location:** `include/.../stack/someip_sd_client.hpp:259` (resume condition), `:285-291` (source filter
  only when the datagram is read), contract at `:248-253`.
- **Statement:** The cursor resumes whenever the buffer address matches; it cannot detect changed bytes.
  If one buffer is shared between clients before a client drained its datagram, it decodes foreign bytes
  that never passed the PRS_SOMEIPSD_00480 source check (the per-message filter checks only service ID,
  type and interface version). Today's consumers (provider `pump()` `someip_provider.cpp:342`, `vc_hpc`)
  drain to `nullopt`, so they are unaffected.
- **Evidence:** `probe_shared_buffer` (two instances of 0x1234, two clients, one buffer):
  `a2 tag=b2 (instance-1 client)`. The IF-006 regression test itself is valid (see Method).
- **Suggested repair:** copy the datagram into a client-owned buffer, or bind the cursor to a token, or
  re-check the source per message; document the buffer rule; add the probe as a test.
- **Status:** open

### RF-004 — C ABI `xcv_someip_decode_header` silently ignores further messages of a datagram (MINOR)
- **Location:** `src/capi/xcv_capi.cpp:304-326`; `xcv_capi.h:26-27`; `contracts/capi.md`.
- **Statement:** Returns `XCV_OK` for a complete first message followed by any bytes and reports no
  consumed length; a ctypes consumer handing it a UDP datagram would lose bundled messages (IF-006 class;
  PRS_SOMEIP_00140, 00535). No current consumer uses it for SOME/IP. The header wording suggests "exactly
  one message".
- **Evidence:** `capi_probe.py`: two-message datagram → `rc 0 method 0x8001 payload_length 2`; trailing
  garbage byte → still `rc 0`.
- **Suggested repair:** add a `consumed` output or an iterator; document multi-message semantics; extend
  the C/ctypes tests.
- **Status:** open

### RF-005 — Evidence no longer binds the current stack code; tasks claim completion on stale evidence (MAJOR)
- **Location:** `tasks.md:22-24` (T010, T011 `[x]`); `evidence/slice-a/host-ctest.log:84` (121 checks);
  `slice-a/zephyr-run.log` (16:33); `slice-c/11-standalone-ctest.log:123` (145 checks, 17:02);
  `slice-c/30-hashes.txt` (17:03, no codec/stack/Python/vnet entries).
- **Statement:** `someip_sd_server.hpp` changed at 16:43 (IF-001..003), after the Zephyr run (SC-004);
  `someip_sd_client.hpp` and `stack_sd_test.cpp` changed at 17:20–17:21 (IF-006), after every slice-C log
  (including the root CTest and the container run). The current suite has 157 checks. No manifest hashes
  codec/stack/compiler/vnet sources. IF-001 still notes "Pending: full CTest re-run". ADR-0020: stale or
  mismatched evidence cannot support acceptance.
- **Evidence:** `stat` times vs log write times; check counts 121 → 145 → 157; manifest content.
- **Suggested repair:** freeze the candidate and regenerate slice-A (host, sanitizer, Zephyr) and slice-C
  (root, container) evidence with one hash manifest over the whole change set; re-mark T010/T011 after.
- **Status:** open

### RF-006 — T022 marked done although its own evidence shows gPTP never synchronized (MINOR)
- **Location:** `tasks.md:31`; `evidence/slice-b/00-summary.json` (`gptp.synchronizedState: false`,
  `worked: false`); `spec.md:77`.
- **Statement:** The slave stayed UNCALIBRATED (no `CAP_SYS_TIME`); only monitor-only offsets were shown.
  T022 cites no evidence and overstates maturity (constitution IX).
- **Suggested repair:** mark partial with the evidence path, or amend US4 to monitor-only, or rerun with a
  capability/time namespace that allows synchronization.
- **Status:** open

### RF-007 — Compiler accepts Profile 11 with DataLength > 256 bits, which the codec rejects (MINOR)
- **Location:** `src/xverse_xdl/xcom_vehicle_plan.py:434-515`, `:857-862`; `codec/e2e_p11.cpp:15,68`.
- **Statement:** PRS_E2E_00893 limits DataLength ≤ 256 bits and the codec enforces it, but the compiler
  emits such tables, which then fail at prepare/`create`. FR-012 requires parameter validation.
- **Evidence:** `probe_compiler.py`: `ACCEPTED: P11 dataLengthBits = 352`. CAN FD frames > 32 bytes with
  P11 are affected likewise (by inspection).
- **Suggested repair:** a P11 (and P05) length bound with a stable error code and negative cases.
- **Status:** open

### RF-008 — The PRS-scope (header-inclusive) SOME/IP E2E default has no runtime implementation (MINOR)
- **Location:** `contracts/binding-table.md`; `xcom_vehicle_plan.py:62,517-519,857,1173-1182`;
  `someip_provider.hpp` header comment; `provider_common.hpp:193-205`.
- **Statement:** The contract's default scope and US2 scenario 4 ("P05 at offset 64") cannot be executed
  by `SomeIpProvider`, which protects the payload only. A PRS-scope entry fails prepare (its
  `dataLengthBits` includes the 64 header bits); a consumer dropping the header bits would place the E2E
  header 8 bytes wrong. The generated C++ `E2EParams` has no scope marker.
- **Evidence:** inspection.
- **Suggested repair:** implement the header-inclusive path, or declare payload-only for the v0.1
  runtimes, emit the scope in the C++ tables, and reword US2-4.
- **Status:** open

### RF-009 — ADR-0022 states conformance evidence that does not exist yet (MINOR)
- **Location:** `docs/adr/ADR-0022-…md:63-67` ("Conformance is established … live interoperability with
  vsomeip").
- **Statement:** T040/T041 are open; no interoperability evidence is in the bundle. The twin run mentioned
  in IF-006 is consumer evidence that is neither referenced nor bound.
- **Suggested repair:** reword to "to be established by …" until T040/T041 evidence is bound.
- **Status:** open

### RF-010 — SADS disposition XVE-SYS-0153 "Partial" overstates (MINOR)
- **Location:** `spec.md:183`; ADR-0022 §5 (`:74-79`).
- **Statement:** The capability declares demonstration keys, simulation-grade cryptography and no key
  management, and its MACsec runs without replay protection (RF-013). ADR §5 itself assigns production
  security to XVE-SYS-0153. The X-COM baseline disposition is "Deferred". (Judgement finding.)
- **Suggested repair:** keep "Deferred (unchanged)" with a note, or narrow "Partial" to a testable
  sub-scope.
- **Status:** open

### RF-011 — An unexpected protocol version discards the rest of the datagram (NIT)
- **Location:** `someip_sd_server.hpp:157`, `someip_sd_client.hpp:181,265`.
- **Statement:** `wrong_protocol_version` still provides a valid `consumed`, but the handlers drop all
  following messages; only the offending message needs skipping (PRS_SOMEIP_00140).
- **Evidence:** inspection.
- **Suggested repair:** skip that message, count it, continue.
- **Status:** open

### RF-012 — SOME/IP submit with zero subscribers is counted as transmitted (NIT)
- **Location:** `someip_provider.cpp:309-316`; `provider_common.hpp:630`.
- **Statement:** `transmitted` ("PDUs handed to the network") is incremented and E2E/SecOC state advances
  when nothing was sent.
- **Evidence:** inspection.
- **Suggested repair:** a separate no-subscriber counter or outcome.
- **Status:** open

### RF-013 — MACsec without replay protection; key material echoed into transcripts (NIT)
- **Location:** `xcom_vehicle_vnet.py:334-345`, `:512`; `evidence/slice-b/60-gptp.txt:77,139`
  (`replay off`, keys printed).
- **Statement:** "No replay protection" is not in the ADR §5 limitation list. The keys are demonstration
  keys, but printing argv would leak real keys if the tool were reused with them.
- **Suggested repair:** enable `replay on` with a window or list the limitation; redact keys in transcripts.
- **Status:** open

### RF-014 — C ABI handle tag does not protect against stale handles (NIT)
- **Location:** `xcv_capi.cpp:62-74`.
- **Statement:** Checking the tag of a destroyed handle reads freed memory (UB); the tag only rejects a
  live handle of the wrong kind.
- **Suggested repair:** state in `xcv_capi.h`/`capi.md` that use after `*_destroy` is undefined.
- **Status:** open

## Checked and found OK

- Hash-pinned X-COM: `provider.hpp`/`provider.cpp` equal HEAD; `src/xverse/xcom` and `tests/xcom`
  untouched; root CMake change is the single guarded `add_subdirectory`.
- CRC-8 SAE J1850, CRC-16 CCITT-FALSE: chaining semantics right, vectors pass.
- E2E P05: layout, CRC order, wrap, protect-side initial 0, delta/status logic, state update
  (PRS_E2E_00878/00879/00880, official examples). Receiver initial value 0xFF is an implementation choice
  (the PRS defines none).
- E2E P11: BOTH/NIBBLE inclusion (PRS_E2E_00583), counter 0..0x0E (0x0F never sent, PRS_E2E_00504),
  nibble placement consistent with the examples, delta modulo 15; codec configuration checks incl.
  DataLength ≤ 256 (PRS_E2E_00893).
- SecOC P1: truncation per PRS_SecOc_00610 (FV length "Not Specified" there), DataToAuthenticator order
  and big-endian encoding (00208, 00222, 00101, 00316), secured-PDU order (00125, 00211), authenticate
  before increment (00200), verify steps/attempts (00300, 00306, 00309); constant-time compare; wrap and
  exhaustion guards.
- AES-CMAC: SP 800-38B subkeys and last block, incl. the streaming path.
- SOME/IP header: PRS_SOMEIP_00042, 00910, 00521; overflow-safe encode.
- SD codec: entry/option bounds, entries length, header fields, flag masking.
- SD session tables: PRS_SOMEIPSD_00258 (exact), 00255, 00256, 00631; LRU victim.
- SD server/client: 00472 unicast-only entries; 00463/00577 resubscribe rules; 00449 reboot handled as
  StopOffer; 00480 source filter; the IF-002 repair matches service/instance/major.
- IF-006 core logic: bounds-safe cursor; the test detects the defect; the provider drains fully.
- CAN FD: DLC table, Intel/Motorola traversal and bounds, signed/unsigned ranges, 64-bit rounding;
  SocketCAN port behaviour.
- POSIX UDP: `MSG_TRUNC` drop, `IP_PKTINFO`, `IP_MULTICAST_ALL` off.
- Provider base: validation before any socket; partial-open cleanup; queue/in-flight accounting;
  rejected PDUs never delivered; E2E bytes cleared.
- vnet tool: every command is a fixed argv with `subprocess.run(list)`, no shell; every argv value is
  validated (interface-name regex without a leading `-`, integer ranges, CIDR, MAC, hex); a missing
  prerequisite exits 3 before any side effect; unlabelled devices are never adopted. No command-injection
  path found.
- Compiler: IF-004 and IF-005 repairs tested (105 pass); conformant digests unchanged by `dataScope`.
- Governance: ADR-0022 written before the code (16:04 vs 16:10) but still "Proposed"; the spec carries the
  SADS table, maturity label (exploratory), failure semantics, observables and compatibility impact; the
  constitution VII deviation is recorded.

## Not checked / not verified

- AES internals beyond FIPS-197; side channels.
- Root build, provider gtests, container/vcan runs, Zephyr: not re-run.
- T040/T041 live interop and fault runs; the running twin (not touched).
- SD timing clauses (PRS_SOMEIPSD_00395..00413, 00417/00419), option/SD-header layout clauses (00307, 00326,
  00552, 00273, 00276, 00251, 00152, 00154, 00158/00159), and 00842 vs 00386/00391: not verified clause by
  clause.
- DBC parser robustness (not fuzzed); generated C++ tables (not compiled/compared).
- AUTOSAR licensing (ADR §6).
- Observations (tracked open tasks, not findings): missing `docs/xcom/vehicle-network-profile.md`,
  `research.md` (cited by `plan.md`), the T043 traceability matrix, and the IF-002 regression test (T051).
