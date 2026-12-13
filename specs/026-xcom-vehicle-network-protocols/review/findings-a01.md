# Separate review of amendment A-01 (C ABI v0.2) — findings before repair

- **Date:** 2026-12-13
- **Reviewer:** separate read-only review pass. This was a Claude subagent, not the implementer. It modified no file. Its builds and probes ran in a scratch directory outside the worktree.
- **Candidate reviewed:** `00c191e8d` (branch `feat/xcom-secoc-accepted-freshness`, base `e20015f11`). The evidence directory `evidence/a01` was uncommitted.
- **Status of this record:** the findings were recorded **before** repair (ADR-0020). All are `open` here. Repairs are recorded in `amendment-a01-capi-rx-freshness.md`.
- **Overall:** no BLOCKER, and no MAJOR code defect. The getter is correct. The symbol versioning works with GNU ld 2.38 (bfd) and gold, and v0.1 consumers keep working.

| ID | Severity | Where | Finding |
| --- | --- | --- | --- |
| RA-01 | MAJOR (process) | `contracts/capi.md`, `xcv_capi.h`, `xcv_capi.cpp`, `review/acceptance-manifest.sha256` | The contract, header and source cite amendment A-01, but spec 026 does not record it (`spec.md`, `tasks.md`, `traceability.json`, review). Seven files covered by the accepted manifest (`a91ebdabd`) no longer match it, and the manifest's status is not stated. |
| RA-02 | MINOR | `capi.md:42-45`, `xcv_capi.h:34-35` | "A restart resumes without resynchronization" overclaims: if the sender kept sending while the receiver was down, resynchronization is needed and large gaps still fail. The text also omits that the persisted value must be the latest accepted value; restarting from an older value re-opens acceptance of PDUs that were already accepted. A probe showed a replay of FV 3 accepted after a restart from 2, and rejected after a restart from 5. |
| RA-03 | MINOR/NIT | `check_capi_exports.cmake:25` | `@@?` also accepts a non-default `sym@VER`. With nm output rewritten to `@XCV_CAPI_0.2`, the check still passed. Requiring `@@` would match the comment. |
| RA-04 | NIT | `check_capi_exports.cmake:25-38` | The check needs an nm that prints version suffixes (GNU binutils 2.35 or later); otherwise it fails safely but falsely. The `^XCV_CAPI_` filter is dead code, because the version-definition lines are type `A`, which the type class already excludes. |
| RA-05 | NIT | `xcv_capi.h:14-15` | The getter bullet sits under "Interpretations of contract v0.1 points", although it is v0.2 and specified in the contract. |
| RA-06 | NIT | `capi_test.c:1`, `capi_smoke.py:1`, `capi_test.c:247`, `docs/xcom/vehicle-network-profile.md:21` | Several references are stale: the test headers still say v0.1, no test asserts `capi 0.2` in `xcv_version()`, and the profile documentation's function list omits the getter. |
| RA-07 | NIT | `capi_test.c:176-197`, `capi_smoke.py:157-158` | The comment "accepts the next PDU without resynchronizing" cannot be checked through the ABI; the exact check `fv == 700` is the real guard. The wrong-kind check does not assert that `*fv` is unchanged. The Python loop ignores the return codes of protect. |
| RA-08 | NIT | contract | UINT64_MAX can be reached by the receive direction, but `create` rejects it as `initial_freshness`, so that restart value is not supported; the text could say so. The transmit side has no getter; the caller derives the count from successful protects, because a failed protect consumes no value, but the contract does not state this. |

**Checked and found OK** (as reported by the reviewer):
- The getter's semantics against the codec: initial value; update only on success, including through resynchronization; failures leave the value unchanged.
- Handle and pointer checks happen before any write.
- The expected value 3 in the C test holds, because a protect that fails on capacity consumes no value. The expected values 602 and 700 are correct.
- The version-script precedence and the `XCV_CAPI_0.2` → `XCV_CAPI_0.1` dependency are correct.
- Backward compatibility holds in both directions: a v0.1 consumer ran 114 checks with 0 failures, and a v0.2 consumer fails to load on a v0.1 library. The SONAME is unchanged.
- The export check works with GNU nm and llvm-nm.
- Header, contract and code agree.

**Not checked:** lld and non-Linux targets; the reviewer's own ASan run; consumers outside the worktree; concurrency.

## Re-review of the repair successor `d080ebcba` (findings before repair)

- **Date:** 2026-12-13. This was a separate read-only re-review by a Claude subagent, not the implementer; it modified no file.
- **Checks the re-reviewer ran:** Debug ctest 16/16; the export check with GNU nm 2.38 and llvm-nm-14; eight altered nm outputs, all rejected; and a mutation of the wrong-kind case, which the C test catches.

| ID | Verdict |
| --- | --- |
| RA-01 | partly repaired: `tasks.md` records A-01. `spec.md` and `traceability.json` do not mention it, `review/acceptance-manifest-a01.sha256` is absent, and the status of the accepted manifest is not stated (9 files now differ from it). |
| RA-02 to RA-08 | repaired |

| ID | Severity | Where | Finding |
| --- | --- | --- | --- |
| RB-01 | MINOR | `capi.md:46-47`, `xcv_capi.h:54-55` | Restarting from an older value re-opens every freshness value in (older, latest] within the resynchronization reach, not only the PDUs that were accepted, so withheld or lost PDUs are re-opened too. A probe showed a never-accepted FV 2 accepted after a restart from 1. |
| RB-02 | NIT | `xcv_capi.h:55` | "Persisting a newer value is not possible through this ABI" is false: a caller can pass any value. Passing a value that is too high rejects valid PDUs until the sender passes it. The contract has no such sentence, so the header diverges from it. |
| RB-03 | NIT | `capi.md:46`, `xcv_capi.h:56` | "PDUs sent while it was down still need resynchronization" is loose. A short gap is recovered by normal reconstruction; the accurate statement is that the downtime gap has the same reach limit as a loss. |
| RB-04 | NIT (predates the repair) | `capi.md:42` | "One-sided restarts keep failing with XCV_SECOC_MAC_FAILED" contradicts the replay text: a receiver restarted on its own from an old value recovers through resynchronization when the sender is within reach, and then accepts replays. |

## Second re-review of `48e63d056` (findings before repair)

- **Date:** 2026-12-13. This was a separate read-only re-review by a Claude subagent, using ctypes probes against a Debug build.
- **Verdicts:** the RA-01 remainder and RB-01..RB-03 are repaired. RB-04 is repaired in `capi.md` only (see RC-02).
- **Confirmed by probe:** the transmit count (`initial + 1`, no advance on a failed protect), `UINT64_MAX` rejected by create, and a restart from the equal value being stateless.

| ID | Severity | Where | Finding |
| --- | --- | --- | --- |
| RC-01 | MINOR | `capi.md:43-46`, `49-51`; `xcv_capi.h:55-56` | Replay acceptance after a restart from a lower value does not depend on the sender's position. The reach is measured from the receiver's moving last accepted value, so captured PDUs spaced at most 4352 apart walk it through the whole (lower, last accepted] range. Only the sender's own live PDUs keep failing, and only while they are beyond the reach. Probe: receiver at 0, sender at 5000. Live FV 5000 was rejected; replays of FV 10, 4000 and 5000 were accepted; then live FV 5001 was accepted. |
| RC-02 | NIT | `xcv_capi.h:23-25` | The header still says "one-sided restarts keep failing" (the RB-04 contradiction). |
| RC-03 | NIT (wording predates A-01) | `capi.md:40-42`, `xcv_capi.h:24` | The text says up to 16 * 256 lost PDUs are recovered. The accepted range is exactly (L, L + 4352], so up to 4351 consecutive lost PDUs are recovered; `secoc.hpp:25-27` already says so. |
| RC-04 | NIT | `traceability.json` | The A-01 row is the only one with a `note` key and a directory as evidence. |

Outside the diff and not findings: `traceability.json` `state` and `spec.md` `Status` are stale after the T052 acceptance.

## Third re-review of `4903329da` (findings recorded together with their repair in `a4a528824`; see RE-01)

- **Date:** 2026-12-13. This was a separate read-only re-review by a Claude subagent, with ctypes probes.
- **Verdicts:** RC-01 to RC-04 are repaired.
- **Probe results:** the accepted values are exactly (L, L + 4352] at L = 0, 501, 1000, 0x12345FF and 2^63. FV `UINT64_MAX` can be protected and accepted, `create(UINT64_MAX)` returns NULL, and a higher restart value rejects valid PDUs until the sender passes it.

| ID | Severity | Where | Finding |
| --- | --- | --- | --- |
| RD-01 | MINOR | `traceability.json:231` | The A-01 row lists `evidence/a01/r1-d080ebcba/04-export-check-controls.log`, which is not committed. The `r1`, `r2` and `r3` evidence directories are untracked, so a clean checkout has a broken evidence link. |
| RD-N1 | NIT | `capi.md:46-47` | "accepts again every value above it" overstates: each value can be accepted, but accepting one closes the lower ones. |
| RD-N2 | NIT | `capi.md:44` | stray line break |
| RD-N3 | NIT (outside the diff) | `secoc.hpp:37-41`, `stack/protected_pdu.hpp:62`, `spec.md:94` | Older wording describes only the one-sided-restart limitation; it does not contradict the new text. Left unchanged. |

## Round 5: review of `a4a528824` (findings before repair)

- **Date:** 2026-12-13. This was a separate read-only review by a Claude subagent.
- **Verdicts:** RD-01, RD-N1 and RD-N2 are repaired.
- **Checks:**
  - `a4a528824` changes only files under `specs/`.
  - All 11 A-01 traceability paths are in HEAD.
  - `acceptance-manifest-a01.sha256` verifies 11/11, and the accepted manifest fails on exactly those 11 files.
  - Every commit id, test count, symbol count and live-run number in the record matches the committed or live evidence.

| ID | Severity | Where | Finding |
| --- | --- | --- | --- |
| RE-01 | MINOR | `amendment-a01-capi-rx-freshness.md:76`, `findings-a01.md:62` | The record says every round's findings were committed before repair. Round 4's findings (RD-*) were added in `a4a528824`, the commit that repairs them. |
| RE-N1 | NIT | `capi.md:48` | "closes the values below it": the accepted value itself is closed too. |
| RE-N2 | NIT | amendment record, `r3` sentence | "accepts exactly (L, L + 4352]" overstates the committed probe, which samples d = 1, 256, 257, 4352 and 4353. |
| RE-N3 | NIT | amendment record | "16/16 passed" counts the skipped `posix_socketcan_test`. |
| RE-N4 | NIT | amendment record, C test list | The C test does not check "without resynchronizing". It checks that the replay is rejected and that the next PDU gives fv 701 (RA-07). |
| RE-N5 | NIT | amendment record, round 4 row | "every changed claim confirmed by probe" is not stated in this file. |
| RE-N6 | NIT | amendment record, consumer check | "resuming from the exact stored value": the log shows "resumes above N"; the final stored value before each kill is not logged. |
| RE-N7 | NIT | `traceability.json` | The A-01 row does not list `r3-4903329da/` or `acceptance-manifest-a01.sha256`. |

## Round 6: review of `0723ffc54`

- **Date:** 2026-12-13. This was a separate read-only review by a Claude subagent.
- **Verdicts:** RE-01, RE-N1..N4, RE-N6 and RE-N7 are repaired; RE-N5 is partly repaired.
- **Checks:**
  - The diff touches only `specs/`.
  - `traceability.json` is valid, and all 14 A-01 paths are in HEAD.
  - The A-01 manifest verifies 11/11, and the accepted manifest fails on exactly those 11 files.
  - The record's statements match the evidence and the commit order of the findings.
- **No new MINOR-or-higher finding.**

Open NITs. They are left unrepaired, and no source change depends on them:
- RF-N1: the round 4 row's "checked against `secoc.cpp`" is not stated in this file (the rest of RE-N5).
- RF-N2: the round 5 row's repair description leaves out the `capi.md` and manifest changes.
- RF-N3: "The last commit changes no source or test file" now covers two specs-only commits, `a4a528824` and `0723ffc54`. The statement holds for both.
- RF-N4: `capi.md:47` is wrapped longer than its neighbours.
