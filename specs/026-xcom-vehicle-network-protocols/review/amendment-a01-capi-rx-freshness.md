# Amendment A-01 — C ABI v0.2: last accepted SecOC freshness value

- **Date:** 2026-12-13
- **Status:** ACCEPTED. On 2026-12-13 the author accepted candidate `b2d8ca498` (draft PR
  The-Xverse/xverse-platform#7) with "I accept the next steps". This commit only records that acceptance.
- **Authorization:** on 2026-12-13 the author asked for an X-COM C ABI getter for the accepted SecOC
  freshness value ("go with x-com c abi getter").
- **Candidate:** branch `feat/xcom-secoc-accepted-freshness`, base `origin/main` `e20015f11`. Capability 026 was merged into main as `a91ebdabd`.
  - First candidate: `00c191e8d`.
  - Repair successors: `d080ebcba` (RA-01..RA-08), `48e63d056` (RB-01..RB-04), `4903329da`
    (RC-01..RC-04) and a last commit for RD-01 and the record (this file, the evidence directories
    and `acceptance-manifest-a01.sha256`).
  - The current candidate is the head of the branch.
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

## Verification

Each candidate was built from a `git archive` of its commit (a clean tree). The first candidate's evidence is in `evidence/a01/`; each repair successor's is in `evidence/a01/r1-d080ebcba/`, `evidence/a01/r2-48e63d056/` and `evidence/a01/r3-4903329da/`. `r3` adds `05-reach-probe.log`: at L = 0, 100, 255 and 1000 the receiver accepts the offsets 1, 256, 257 and 4352 and rejects 4353, consistent with the contract's (L, L + 4352]. The round-4 reviewer's broader probe (a contiguous accepted range at five values of L) is recorded in `findings-a01.md` (RE-N2). The last commit changes no source or test file, only documentation and evidence, so `r3` stands for it. Every successor passed the same Debug (16/16 as counted by ctest, of which `posix_socketcan_test` is skipped; RE-N3) and ASan/UBSan (14/14) runs, and its exports again carry the getter at `@@XCV_CAPI_0.2`. `r1` also shows that a non-default `@XCV_CAPI_0.2` is rejected (RA-03).

First candidate (`00c191e8d`):

| Record | Result |
| --- | --- |
| `01-standalone-ctest.log` (Debug) | 16/16 as counted by ctest (15 run, `posix_socketcan_test` skipped), 0 build warnings |
| `02-asan-ubsan-ctest.log` | 14/14 passed (same exclusions as T051) |
| `03-exports.log` | 21 symbols; `xcv_secoc_p1_rx_freshness@@XCV_CAPI_0.2`, the rest `@@XCV_CAPI_0.1` |
| `04-mutations.log` | getter returning 0: C test and ctypes smoke fail; symbol in `XCV_CAPI_0.1`: export check fails |

The C test covers:
- the initial value;
- the value after successful verifications;
- an unchanged value after a replay failure;
- a value accepted through resynchronization (700);
- a receiver created from the reported value, which rejects the replay and accepts the next PDU with fv 701 (RE-N4);
- NULL and wrong-kind handles, and a NULL pointer.

The ctypes smoke test covers the value before and after resynchronization and a NULL handle.

`posix_socketcan_test` is skipped in this environment; it does not use the C ABI.

## Separate review and repairs

Each round's findings are in `review/findings-a01.md`. Rounds 1, 2, 3 and 5 were committed before their repair (ADR-0020). Round 4's findings (RD-*) were recorded in `a4a528824`, the commit that repaired them, which deviates from ADR-0020 (RE-01). Every review was a separate read-only pass by a Claude subagent, not the implementer.

| Round | Candidate | Findings | Repair |
| --- | --- | --- | --- |
| 1 | `00c191e8d` | RA-01 MAJOR (process), RA-02 MINOR, RA-03 MINOR/NIT, RA-04..RA-08 NIT. No BLOCKER and no code defect; the getter and the symbol versioning are correct (GNU ld bfd and gold) | `d080ebcba` |
| 2 | `d080ebcba` | RA-02..RA-08 repaired; RA-01 partly repaired. New: RB-01 MINOR, RB-02..RB-04 NIT (restart wording) | `48e63d056` |
| 3 | `48e63d056` | RA-01 remainder and RB-01..RB-03 repaired, RB-04 in the contract only. New: RC-01 MINOR (replay wording tied to the sender's position), RC-02..RC-04 NIT | `4903329da` |
| 4 | `4903329da` | RC-01..RC-04 repaired; the changed claims were checked against `secoc.cpp` and by probe. New: RD-01 MINOR (a referenced evidence log was not committed), RD-N1..N3 NIT | last commit: evidence committed, RD-N1/N2 wording fixed, RD-N3 left as is |
| 5 | `a4a528824` | RD-01, RD-N1, RD-N2 repaired; manifest and record numbers confirmed against the evidence. New: RE-01 MINOR (round 4 findings not committed before repair), RE-N1..N7 NIT | record-text and traceability repair (no source change) |
| 6 | `0723ffc54` | RE-01 and RE-N1..N7 repaired (RE-N5 partly). No new MINOR or higher. Four wording NITs (RF-N1..N4) | left open |

**Accepted manifest.** `review/acceptance-manifest.sha256` remains the hash record of the state the author accepted at `a91ebdabd`. A-01 deliberately changes files that it covers. `review/acceptance-manifest-a01.sha256` records the files changed by A-01, at the final candidate. For those files it supersedes the accepted manifest only once the author accepts A-01; until then the accepted manifest stays authoritative. Against the accepted manifest, exactly these 11 files differ (`sha256sum -c` reports 11 mismatches); all are in the A-01 manifest, and no other accepted file changed.

**Consumer check.** This is outside the platform and is not acceptance evidence for it. The AEB E/E digital twin (`The-Xverse/autoverse`, branch `feat/ee-twin-capi-rx-freshness`, `89f67f9`) ran with a Release build of `00c191e8d`. In live run `aeb-twin/evidence/live/a01-161842`:
- a nominal 50 km/h stop: gap 5.02 m;
- six brake/ESC restarts, each resuming above the value stored at start ("resumes above N" in the log; RE-N6), then a 50 km/h stop: gap 4.9 m. These produced 0 SecOC rejections; six single-frame E2E sequence rejections occurred, one after each restart;
- a full twin restart: 2,176 BRK_REQ accepted, 0 rejected.

The twin uses the getter when its library is v0.2 and falls back to probing on v0.1; its tests pass on both. The twin was then put back on its v0.1 library. The library changes after `00c191e8d` are comments only, so the built library behaves the same.

## After acceptance

- Merge into `main`, then verification of the assembled platform (recorded in the merge's PR).
- `review/acceptance-manifest-a01.sha256` now supersedes `review/acceptance-manifest.sha256` for its 11 files. It is regenerated here because this commit changes `spec.md`, `tasks.md` and `traceability.json`.
- Wording NITs RF-N1..N4 remain open.
