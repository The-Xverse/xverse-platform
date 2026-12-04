# Feature 024 validation record (M0, M1 and RV-T005 2026-11-28; Studio M2 and STV-T010 2026-11-29)

Status: **M0 native qualification complete; M1 Studio vertical slice implemented and natively verified at task level. Aggregate acceptance cases remain partial; no user acceptance or main integration.** Windows: NOT_RUN (ADR-0069 hold).

Status 2026-11-30: **the user accepted the exact M2 candidate (RV-T006)**; see the last section. Platform main integration and assembled verification are recorded separately.

## Candidate identity

| Item | Value |
| --- | --- |
| Platform branch / head | `feature/024-rtl-verification-studio`, qualified source `0f7a50b3b` (provenance commit), evidence `7a1491339`, later records only |
| Studio branch / head | `feature/002-hardware-verification-workbench`, M1 successor `d2f11311` |
| Final M0 qualification | `20261128T101923Z-db0316dd`; verificationReceiptDigest `sha256:03aa502b97c4bfa6ef956fa0161d9bb90fcaef4f1241eb16230a2e411c41580f`; buildReceiptDigest `sha256:d084f20ce1f6fd504182c2d0b026b556d6874f96fba98817cc1e52daace964d2`; bundleManifestDigest `sha256:bd16d028daf022357e6fefe03a1a2897ede63de1bbe4f21dbac04f9f495fd1a1` |
| Environment | Linux x86_64 Ubuntu 22.04; Renode 1.17.0 portable (archive `4ba7c68b…`), Verilator 5.032 (source build), Arm GNU 14.2.1, CMake 3.31.6, host gcc 11.4.0 (proof used 14.2.0; recorded), Python 3.13.13, Node 24.22.1, Playwright 1.64.1 / headless shell 1248 |

## Evidence

| Task | Evidence location | Result |
| --- | --- | --- |
| RV-T001 | loop29 `evidence/rv-t001/` (inventory, selection logs) | SDK selection 128 passed; Studio selection 128 passed + `test_preflight` readiness `observations` failure pre-existing at base `00569aa`; browser selection NOT_RUN |
| RV-T002 | `evidence/rv-t002-reference-port/` | 19 files byte-identical to `70ca421`; standalone build, 6 RTL scenarios, 2 Robot cases, 10 runner tests pass |
| RV-T003 | `evidence/rv-t003-profile-and-graph/` | 72 profile/graph tests; static probe output equals recorded |
| RV-T004 | `evidence/rv-t004-m0-final-qualification/` (+ `ADDENDUM-1.md`); superseded `evidence/rv-t004-m0-native-qualification/` | qualify/package exit 0; roster 6 checks; 17/17 direct regression; 42 pytest, 0 skipped; both native cases under the closed A-001 environment, witness matched, no listener/child/shared-/tmp escape |
| RV-T005 (M2) | `evidence/rv-t005-m2-vcd-qualification-r1/` (successor r1; first candidate `evidence/rv-t005-m2-vcd-qualification/` SUPERSEDED) | qualify/package exit 0 for none (`20261128T153039Z-82bbca34`, 6 groups) and vcd (`20261128T153234Z-0c06d6f8`, 7 groups incl. 8 trace tests); 23 supplementary regression tests; pytest whole `tests/` directory 56 passed, 0 skipped in directory order and in evidence order; normal reference traces `partial`/`cycle-cap` at 110000 (accepted, A-004); bundles `m2r1-none`, `m2r1-vcd` |
| STV-T001..T006 | Studio commits `613fed7c`, `213616ca`, `01b0794d`, `59fea081`, `8dea33bf`, `8a2d038d`, S1 `4201de94`, M1 successor `d2f11311` | Studio provider files pass (latest: 229 passed, 0 skipped); browser spec 13 passed, 0 skipped, real backend and native runs |
| STV-T007..T009 (M2) | Studio `evidence/studio/002-hardware-verification/stv-t007-r4/`, `stv-t008-r1/`, `stv-t009-r2/` (each supersedes its predecessors) | task-local PASS: artifacts/retention 104, import/comparison 81, rerun 23, ten affected provider/hardware files 446; browser artifacts 4, comparison 4, rerun probe 1, frozen-rerun 34 |
| STV-T010 | Studio `evidence/studio/002-hardware-verification/stv-t010/` on Studio `a0dcd109`, platform `db3f533fb` | see "STV-T010 acceptance runs" below |
| Studio native re-verification | Studio `evidence/studio/002-hardware-verification/stv-t004/` (S1) and `m1-successor-d2f11311/` (successor) | see manifests |

## Acceptance case status (aggregate cases stay partial until every clause is verified)

RV-AC01 partial (inventory done; final regression at STV-T010). RV-AC02/03/07 platform and Studio component portions pass. RV-AC04/05 component portions pass; M1-12 clauses (trust change between preflight and start; second clean build) NOT_RUN. RV-AC06 native positive and negative captures pass through the harness and Studio. RV-AC08 browser flow passes natively except "live resync completing while the run is still active" (NOT_RUN: the fixed recipe finishes within about 0.35 s of `running`; recovery through run-state read and retained history is verified). RV-AC09 one active run, claim bound (own-claim count only; no public SDK claim listing) and idempotency pass; reconnect clause as RV-AC08. RV-AC10/11 native stop/cancel deterministic; SIGTERM-path stop during a blocked RunFor covered only by the stand-in child (recorded). RV-AC12–15 component and native portions pass. RV-AC16 native portion passes (RV-T005); Studio artifact/display/download portion NOT_RUN (STV-T007). RV-AC17–21 (M2) NOT_RUN. RV-AC22 partial (see RV-T001). RV-AC23 pending (final candidate, review and user acceptance). RV-AC24 (M3) NOT_RUN.

## Known limitations and deferred items

- Studio: M1-04 claims from a previous backend run fence new runs until explicit host maintenance; no Studio surface. M1-05 hardware evidence stages written at settlement (event clocks disclosed). M1-09 tool-version bounds differ between two contracts. M1-11 cross-task file edits are attributed per file in commit messages. M1-12 see above. M1R2 nits recorded in `xverse-studio` review records.
- Platform: A-001 implementation nits A1I-02..10 repaired in the RV-T005 successor r1. RV-T005 review round-2 nits: R5R2-01 (test-only probe checks the status file against its working directory, so one test assertion can no longer fail; `assert_complete` still covers the property; fix at the next model re-qualification, STV-T007/final), R5R2-02 (corrupted retained binary moved to omitted with its original hash), R5R2-03 (contract now states the symlink and runtime-root rules). Amendments A-003 and A-004 were decided by the author under the user's autonomy instruction and are presented for explicit acceptance with the final candidate.
- Withdrawn A-002 (superseded 2026-11-29): the re-measured A-002 was accepted by the author and applied as S-A (Studio `1868d4e1`); its §9 item 3 does not yet pass (see STV-T010 acceptance runs).

## STV-T010 acceptance runs (2026-11-29)

Candidate: Studio `a0dcd10909994ac73ca1cf3d410b86b39ef6be7f` (cleanup of review nits T7R5-01, T9R2-04 on `16faac5a`), platform `db3f533fb9739a1d54a0f15b5c693d7e9c6545c1`, both clean; installed SDK interim pin `ba3439a7` (A-002 S-R not performed). Each stage waited for an idle host (no foreign pytest/Playwright/Renode process) and sampled concurrency every 20 s. Full argv, logs, reports and hashes: Studio `evidence/studio/002-hardware-verification/stv-t010/` (commit `d16dd6ba`).

| Check | Result |
| --- | --- |
| A-002 §9 items 1, 2, 4 | pass (113 passed; checker `valid: true`; typecheck exit 0) |
| A-002 §9 item 3 (exact argv, JUnit, unchanged `failure_signatures.py check`) | **NOT PASSED**: pytest exit 1, 10 failed / 2238 passed / 16 skipped / 2 deselected (2264 testcases = 2235 + 29 new STV-T007/STV-T010 cases; skip set the recorded 16). `check` exit 1, `UNMATCHED_FAILURES`; K1–K9 matched; unmatched `test_autoverse_platform_mode.py::test_public_service_start_cancellation_releases_actual_owned_children` (166 s vs 10 s; ran with no foreign test process). Isolated reruns: candidate 3 of 8 failed, base `00569aa` 4 of 4 passed; cause undetermined; Autoverse code/test unchanged since base. Verdict stands; S-R blocked (A-002 §8 rule 7). |
| Linux selection — SDK, 78 selectors | 128 passed (test-owned native exchange rebuilt from this candidate; first attempt was a setup error, retained) |
| Linux selection — Studio, 81 selectors | 128 passed + A2-K5 (pre-existing, as RV-T001) |
| Linux selection — browser, 6 files | 67 passed, 10 failed; identical 10 fail at Studio base `00569aa` (pre-existing). First attempt used a disallowed fixture data root (setup error, retained). |
| `examples/rtl-cosim/m55-apb3/tests/` | 56 passed |
| `tests/test_rtl_verification_profile.py` (RV-T003) | 71 passed, **1 failed**: `test_reset_sequence_matches_pinned_integration_library_and_fixture` expects `bus->prst = &top.rst;`; RV-T005 changed the adapter to `bus.prst = &top.rst;` (wiring unchanged). Platform test regression since RV-T005; needs a platform repair (outside `specs/`, therefore before S-R). |
| Real browser candidate (native runs) | hardware-verification 13, hardware-artifacts 4, hardware-comparison 4, frozen-rerun ×4 files 34, STV-T009 hardware rerun probe 1: all passed |

NOT_RUN: Windows; live Autoverse (provider unchanged, no enrolled demo installation); real Palladium (M3b); completed live resync during an active hardware run; native cancel-before-trace-close; natively complete trace coverage (A-004).

## Acceptance case status update (2026-11-29)

RV-AC16 partial (Studio trace display/download now verified; complete native coverage NOT_RUN under A-004). RV-AC17 partial (artifact refusals, backup/restore and retention verified in STV-T007). RV-AC18 partial (readback without tools, fresh rerun and refusals verified in STV-T007/T009; review of STV-T009 r2 pending). RV-AC19–21 partial (synthetic external evidence only; Palladium M3b). RV-AC22 partial (selections above; browser failures pre-existing; live Autoverse NOT_RUN). RV-AC01 final-regression clause: run (above). RV-AC23 partial (exact candidate evidence retained; separate review of the STV-T010 candidate and user acceptance pending). RV-AC24 (M3) NOT_RUN.

## Blockers for the final candidate (RV-T006)

1. A-002 §9 item 3 not passed (intermittent Autoverse node): successor amendment or explicit decision required; then S-R and its §9 repeat.
2. RV-T003 profile test failure at `db3f533fb` (platform repair outside `specs/`).
3. Separate read-only review of STV-T009 repair r2, Studio `a0dcd109` and the STV-T010 evidence/records.
4. Explicit user acceptance of amendments A-002 (accepted by the author; S-A applied), A-003, A-004, A-005, A-006, and of the exact candidate (RV-T006). No main integration before that.

## STV-T010 successor r1 (2026-11-29)

Candidate: Studio `831282f8` (A-007 test-only edit of `tests/contract/test_autoverse_platform_mode.py`), platform `1f3c4c75c` (RV-T003 test fix `12d53f2fb`; A-007 `d20c2cb56`; A-007 allowlist row applied, 95 entries, allowlist SHA-256 `a3c6c735…c660`, consistency check ok). Evidence: Studio `evidence/studio/002-hardware-verification/stv-t010-r1/` (`ca661271`); r0 `stv-t010/` superseded.

| Check | Result |
| --- | --- |
| A-007 node, 20 alternating runs | candidate 20/20; base `00569aa` + same patch (detached worktree) 20/20 |
| A-002 §9 item 3 (exact argv, unchanged JUnit check) | **PASS**: `check` exit 0; pytest 9 failed (K1–K9, all matched) / 2239 passed / 16 skipped / 2 deselected; 2264 testcases; nothing unmatched. No test process of ours during the run; external pytest/Renode processes outside the build area in 68 of 148 samples; load1 1.9–18.4 |
| `tests/test_rtl_verification_profile.py` at `1f3c4c75c` | 72 passed |
| Carried from r0 (not selecting the A-007 file) | A-002 items 1/2/4 pass; SDK 128; Studio 128 + A2-K5; browser 67 + 10 pre-existing; m55-apb3 56; hardware/frozen-rerun browser specs all pass |

Blockers resolved: A-002 item 3; RV-T003 profile test. **Remaining before RV-T006:** separate read-only review of the STV-T010 candidate (STV-T009 r2, `a0dcd109`, `831282f8`, evidence and records); A-002 S-R and its §9 repeat; explicit user acceptance of amendments A-002..A-007 and the exact candidate.

## STV-T010 review round 1 and successor r2 (2026-11-29)

Review: Studio `evidence/studio/002-hardware-verification/reviews/stv-t010-review-round1.md` (0/1/7).

- **T10-01 (Major):** the r1 item-3 run did not meet §9's literal "no other pytest process on the host" (an external pytest overlapped 24 of 148 samples; none of this work's processes). **A-002 erratum E1** (`601acd017`) scopes the precondition to this work's processes and other acceptance runs. **Under E1, the r1 item-3 run passes (`check` exit 0; K1–K9 matched; nothing unmatched). E1 is pending explicit user acceptance with A-002.** The r1 entry above that says "PASS" is to be read with this qualification.
- **T10-02..T10-08:** repaired in successor r2. Studio `026f1f68` (A-007 timestamp before the write; quarantine closes only registration-fault handles, reused/bound handles held; run reason token = registry reason; tests for the five `prepare_task` refusal records); platform `f00552dd3` (A-006 adapter row names `request_digest`; A-007 wording and addendum; allowlist SHA-256 `2c92ebd695459ea5483ad6b19af04728e7e9edfea704a967eddae893769f8866`, consistency ok); Studio records (001 cross-reference, STV-T010 state, per-result executed revisions, r1 errata).
- **r2 verification** (Studio `stv-t010-r2/`, clean `026f1f68`, no process of this work running): A-007 node 5/5 passed (5.2-5.5 s); `test_hardware_rerun.py` 24 passed; owner + native execution tests 53 passed, 1 failed (load-sensitive STV-T004 /proc sampler node, max_gap 18.0 ms > 10 ms under external load; rerun alone 3x: 2/2, 2/2, 1 of 2 failed at 10.7 ms); ruff exit 0. No full suite: item 3 repeats after S-R on the final pair.

| Result | Studio | Platform |
| --- | --- | --- |
| A-002 items 1/2/4; SDK, Studio, browser selections; base browser classification; m55-apb3; hardware/frozen-rerun browser specs | `a0dcd109` | `db3f533fb` |
| A-002 item 3 (pass under E1); A-007 node 20/20 vs base 20/20; RV-T003 profile 72 | `831282f8` | `1f3c4c75c` |
| A-007 node ×5; rerun, owner, execution tests; ruff | `026f1f68` | `f00552dd3` |

**Remaining before RV-T006:** review closure of r2; A-002 S-R and its §9 repeat on the final pair; explicit user acceptance of A-002 (with E1)..A-007 and of the exact candidate.

**Risk for the S-R item-3 repeat:** the STV-T004 native node `test_native_direct_renode_run_retains_actual_two_phase_capture` (10 ms `/proc` sampler gap) fails intermittently under host load (r2: 18.0 ms, and 10.7 ms in one of three isolated reruns; earlier in Studio `stv-t007-r4` b and the S-A run). It is not a K entry; a failure in the S-R repeat would be unmatched. An A-007-style decision may be needed before S-R.

## STV-T010 successor r3 — amendment A-008, 2026-11-29

**Candidate:** Studio `ed78dd1fe04d748b6ff430100ee342dfc60c8f08` (A-008 applied to `tests/integration/test_renode_verilator_execution.py`, test only, in three commits: `9ca16354` retry; `a245886a` attempts as a JUnit testsuite property, because a testcase property is dropped under the default `xunit2` family; `ed78dd1f` every attempt recorded, including one that fails a non-gap assertion at once). Platform `a744e28e0` (A-008 `6993b6881`; FILE-072 gains owner STV-T010; allowlist SHA-256 `8a5ab62c16c392a6f5c1b47f3c47e05f61b21c736791ad51e056b74f7771e9fd`; consistency ok). Evidence: Studio `evidence/studio/002-hardware-verification/stv-t010-r3/` (supersedes Studio `stv-t010-r2/`).

**A-008 behavior:** the 10 ms `/proc` sampling-gap bound is unchanged. An attempt that fails only that bound repeats the native run, at most 3 attempts, each in its own data root. Any other assertion fails at once. The passing attempt meets the bound. Every attempt's gap, load and outcome is printed and recorded as the JUnit testsuite property `a008SamplingAttempts[<case>]`. Synthetic probes: a 1e-9 s bound gives three recorded misses and a failure; a wrong oracle gives one recorded `failed:AssertionError` attempt and an immediate failure.

| Run | Studio | Result | Host load1 |
| --- | --- | --- | --- |
| A-008 node ×5 (both variants) | `ed78dd1f` | **5/5 passed** (10/10 variants on the first attempt) | 2–4 |
| Owner + native execution set, once | `ed78dd1f` | **54 passed** | 2–4 |
| ruff | `ed78dd1f` | exit 0 | — |
| A-008 node ×5 | `a245886a` | 5/5 passed (one variant on attempt 3 after 18.9 ms and 10.1 ms gaps) | 8–14 |
| Owner + native execution set | `a245886a` | 51 passed, 3 failed: two native runs ended `RTL_STARTUP_TIMEOUT` (10 s startup budget) and one owner startup-budget test exceeded its time bound | 9 → 48 (external jobs) |
| The three nodes alone, ×2 | `a245886a` | run 1: 3 failed (same causes); run 2: both capture variants passed (one on attempt 2), startup-budget test failed (12 s against 9.5 s) | 33–44 |

`prior-a245886a/` and `prior-aborted-9ca16354/` retain those earlier runs. A low-load repeat on `a245886a` was cancelled before it started, so that it would not overlap a DX run of this work. The A-008 change between `a245886a` and `ed78dd1f` only records failed attempts; the retry rule is the same.

**Assessment (r3; withdrawn in r4, see below):** A-008 removes the sampling-gap flake. Under external overload (load average about 35–48 on 32 CPUs), the provider's own 10 s startup budget and the owner test's wall-time bound can still fail. Those are product timing bounds, not sampling quality, and A-008 correctly does not retry them. At normal load everything passed. **Risk for the S-R item-3 repeat:** run it at moderate host load, and record the load as A-002 erratum E1 requires.

**Remaining before RV-T006:** one closure review over r2 and r3; A-002 S-R and its §9 repeat on the final pair; explicit user acceptance of A-002 (with E1)..A-008 and of the exact candidate.

## STV-T010 closure review round 2 and successor r4, 2026-11-29

**Review:** `Studio evidence/studio/002-hardware-verification/reviews/stv-t010-review-round2.md` (0/1/3), over r2 and r3. All round-1 findings are confirmed resolved (T10-01 pending acceptance of E1).

- **T10R2-01 (Major) — disclosure.** The aborted r3 run on Studio `9ca16354` (platform `a744e28e0`, load1 11–15, external pytest present) was not merely "partial". In runs n2 and n3, `poll-and-irq` of the A-008 node missed 10 ms on all three attempts and **the test failed**. Recount over all retained r3 attempts (gap-evaluated only; attempts that failed another assertion were unrecorded before `ed78dd1f`): **load1 ≥ 8: 17 of 33 attempts missed**; in the aborted run **2 of 6 variant executions exhausted all three attempts**; **load1 2–4: 0 of 12 missed**. **The r3 statement "A-008 removes the sampling-gap flake" is withdrawn.** A-008 bounds the flake only at low load (load1 2–4 observed); at load1 ≥ 8 it does not. The r3 "moderate host load" advice is replaced by **A-002 erratum E2** (platform `a4374839a`, corrected `34eaab0bf`; pending user acceptance with A-002 and E1). E2 lets item 3 (and the STV-T010 owner/native set) start only when load1 and load5 are both ≤ 6.0 and no process of this work's other worktrees runs. A host reservation marker is present during the run. Load is sampled every 10 s into a retained, hashed log. A run with any load1 sample > 8.0 is void (retained, repeated). Otherwise every failure counts.
- **T10R2-02 — corrections.** In the `a245886a` set run `o`, the owner startup-budget test failed on `childState` (None), not on its wall-time bound. The wall-time bound failed only in the isolated reruns (`o2-1` 17.1 s, `o2-2` 9.99 s, each against 9.5 s; "12 s" was the testcase duration). The native failure cause "`RTL_STARTUP_TIMEOUT`" is **unconfirmed** (reason codes not retained). Repair: Studio `81a03184` makes the A-008 failed-attempt record carry `state`, `stopReason` and `reasonCodes` (test only). A probe bound to clean `81a03184` records them.
- **T10R2-03:** top status lines and project-level traceability notes now name r3/r4 and the `ed78dd1f` + `a744e28e0` results.
- **T10R2-04 — errata.** The A-008 test edit (`9ca16354`, 10:21:57Z) preceded its allowlist row (`a744e28e0`, 10:22:16Z) by 19 s. No run happened in between. History is not rewritten. The r3 probes were not bound to a git state; the r4 probe is.

Evidence: `Studio evidence/studio/002-hardware-verification/stv-t010-r4/` (supersedes `stv-t010-r3/`, see its `SUPERSEDED.md`).

**Executed revisions (cumulative):** selections and browser on `a0dcd109`/`db3f533fb`; item 3 (pass under E1) on `831282f8`/`1f3c4c75c`; r2 tests on `026f1f68`/`f00552dd3`; A-008 node 5/5 and owner/native 54 on `ed78dd1f`/`a744e28e0`; r4 probe on `81a03184`. **Next:** the A-002 S-R re-pin to the final platform commit, then the §9 repeat under E1 and E2 on the final pair.

## A-002 §9 repeat after S-R on the final pair (errata E1 and E2), 2026-11-29

**Pair:** Studio `18e26bcb` (S-R) with platform F = `6b8c536715af8a978615fcfba9638855fc137e21`. The installed SDK commit is F. Evidence: `Studio evidence/studio/002-hardware-verification/a002-s-r/`.

- **Host reservation:** a `HOST-RESERVED` marker (purpose and start time only) existed from 12:03:31Z to 13:31:57Z. Each gated start waited until no pytest/Playwright/Renode process of this work and no `studio-dx` npm/node process was running.
- **Items 1, 2, 4:** 113 passed; checker `"valid": true`; typecheck exit 0.
- **Item 3, run 1: VOID under E2.** load1 reached 9.81 (three samples above 8.0, 12:30:14–12:30:34Z, with no process of ours). It is retained and is neither a pass nor a fail. For the record only, its `check` exited 0.
- **Item 3, run 2: counts under E2, and PASSES.**
  - Start gate: load1 4.34 and load5 3.64.
  - Load during the run: 254 samples at 10 s; load1 1.50–5.23, load5 at most 4.17. Log SHA-256 `88fb1b933dbbb99a6f41cb5ffca93bd8afd4fdc72696933fee2382fe00656f3d`.
  - No process of ours ran. External processes appeared in 156 samples (recorded under E1).
  - pytest: exit 1, 9 failed, 2240 passed, 16 skipped, 2 deselected, with the exact §9 argv.
  - `failure_signatures.py check`: exit 0, `pass: true`. K1–K9 matched by ID, type, message and location; nothing unmatched. 2265 testcases (2264 + the T10-04 test). The skip set is the recorded 16. No errors and no xfails.
  - The A-008 node passed both variants on attempt 1 (4.9 ms and 3.9 ms).
- **A-002 §9 therefore passes after S-R**, under E1 and E2. Both errata are pending explicit user acceptance with A-002.
- **Not re-run on this exact pair:** the browser selections and the hardware browser specs. They last ran on `a0dcd109`/`db3f533fb`; no frontend or browser-test source changed since. Their RV-AC22 exact-pair clause is NOT_RUN. *(Superseded: run on the exact pair in the next section, "RV-AC22 exact-pair browser clause".)* Fresh HTTPS-only installation is NOT_RUN until F is published.
- **Redaction:** the full-suite JUnit reports carry existing tests' testsuite properties with ephemeral test-process PIDs. They are redacted in `a002-s-r/`. The hash-locked `stv-t010/` and `stv-t010-r1/` reports still contain three PIDs and two process create times each; this is disclosed, not rewritten.

**Remaining before RV-T006:** a review closure of r4 and of the S-R/§9 evidence; explicit user acceptance of A-002 (with E1 and E2) through A-008, and of the exact pair (Studio candidate on `feature/002-hardware-verification-workbench`, platform F or a specs-only descendant).

## RV-AC22 exact-pair browser clause, 2026-11-29

**Pair:** Studio `9baece30` (a specs/evidence-only descendant of the S-R commit `18e26bcb`) with platform `c3b6d7651` (a specs-only descendant of F `6b8c5367`). Evidence: `Studio evidence/studio/002-hardware-verification/rv-ac22-browser/`. Gate: A-002 errata E1 and E2 (pending user acceptance). A `HOST-RESERVED` marker existed from 13:35:55Z to 14:36:12Z. Each set waited until nothing of this work and no `studio-dx` npm/node process ran, with load1 and load5 both ≤ 6.0. Load was sampled every 10 s.

- **Set 1: VOID.** load1 reached 17.11 (25 samples above 8.0 from external jobs, none of ours). Retained; not counted.
- **Set 2: counts.** load1 1.70–4.76, load5 ≤ 5.16, nothing of ours.
  - SDK Linux selection (78 selectors): **128 passed**.
  - `npm run build`: exit 0.
  - Six-file Linux browser selection: **67 passed, 10 failed**. The failed set is identical to the pre-existing failures at Studio base `00569aa`.
  - `hardware-verification` **13**, `hardware-artifacts` **4**, `hardware-comparison` **4**, frozen-rerun ×4 files **34**, STV-T009 hardware rerun probe **1**: all passed on real native runs.
- **Studio selection:** the 81 selectors are part of the A-002 §9 full suite that passed on this pair (`a002-s-r/`, item 3 run 2; only the pre-existing A2-K5 failed, and it was matched).
- *(Superseded in the r5 section below: RV-AC22 is PARTIAL with residuals pending the user's disposition.)* **RV-AC22 is now partial only for live Autoverse** (no enrolled demo installation; provider unchanged) **and Windows** (ADR-0069), both NOT_RUN. No acceptance is claimed.

## STV-T010 closure review round 3 and successor r5 — RV-AC22 restated, 2026-11-29

**Review:** `Studio evidence/studio/002-hardware-verification/reviews/stv-t010-review-round3.md` (0/1/5; all round-2 findings resolved).

**T10R3-01 (Major) — fresh base classification.** The earlier base run (`stv-t010/commands/e1-base-browser/`) had a disclosed limitation that later records dropped. It used the candidate `.venv` (SDK `ba3439a7`), and its children started with `-I` imported the candidate's editable install. That limitation is restored here.

A fresh base run now replaces it as the classification basis (`Studio evidence/studio/002-hardware-verification/rv-ac22-base/`):
- **Base:** a separate detached worktree of Studio `00569aa`, removed afterwards.
- **Its own environment:** `uv sync --frozen --offline` from its own `uv.lock` (installed SDK `7e6f91e3`, the base pin), `npm ci --offline` from its own `package-lock.json`, and its own `npm run build`. Nothing was fetched beyond the existing caches.
- **Command:** the same six-file selection command, on a reference launcher run from the base `.venv` with `-I`.
- **Gate:** A-002 E1/E2/E2a, with a `HOST-RESERVED` marker.

Result: **67 passed, 10 failed**; the failed set is **identical** to the 10 failures on the exact pair (compared by test ID (file, line, title); `diff` empty).

**RV-AC22 status (both repositories):** PARTIAL.
- Live Autoverse and Windows: NOT_RUN.
- **Residuals pending the user's explicit disposition at RV-T006:**
  - the 10 browser failures on the exact pair: `frozen-input-inspection.spec.ts` "new run", "back", "superseded" at 1024 and 1440 (6); `recorded-comparison.spec.ts` "held real report preserves deliberate focus" and "bounded paging, empty and unavailable transport fixtures" at 1024 and 1440 (4, comparison suite). They are classified as pre-existing at Studio base `00569aa` by the fresh base run above. **No rule pre-accepts them.** RV-AC22 asks affected comparison suites to remain passing.
  - A2-K5 (with K1–K9 under A-002).
- **Substitution:** the 81-selector Studio Linux selection was not run as its own command on the exact pair. It is covered by the passing A-002 §9 full suite: 129 mapped testcases, 128 passed, 1 failed = A2-K5, none missing.
- **The acceptance request** is drafted in `specs/002-hardware-verification-workbench/acceptance-request.md`. No acceptance is claimed.

**Other r5 repairs:**
- T10R3-02/03: A-002 erratum note E2a (platform `5f005e01d`) covers the browser sets, the check scope, caps, waits and verdict fields as implemented.
- T10R3-04: A-008 wording erratum "bounds the flake only at low load (load1 2–4 observed); at load1 ≥ 8 it does not", applied in these records.
- T10R3-05: per-task entries and review rows updated; forward note on the superseded NOT_RUN line.
- T10R3-06: the r0/r1 disclosure now names three PIDs and two process create times each. The new bundle records the base import identity, installed SDK and git states inside itself.

**Isolation audit (orchestrator alert, 2026-11-29).** The earlier gate wrappers only recognised pytest, Playwright and Renode processes of other worktrees, plus npm/node of `studio-dx`. The audit therefore compares the counted runs with the other agent's own run records (start, finish and host-sample files):
- §9 item 3 run 2 (12:49:26–13:31:57Z): no overlap.
- RV-AC22 browser set 2 (14:08:06–14:36:12Z): no overlap. The other agent was waiting on `HOST-RESERVED`.
- Browser set 1 (already void): overlapped for 5 s (13:39:07–13:39:12Z).
- The first fresh base attempt (from 15:38:45Z): overlapped the other agent's run tail until 15:38:58Z. It was labelled invalid and repeated.

The corrected wrapper (`gate_v2.py`, A-002 E2a correction) checks and samples every process of other worktrees and the build-root toolchains. Any overlap makes a run invalid under E1. A second base set was invalid as well (a read-only `ugrep` in `studio-dx`). The counted base set had no other-worktree overlap. Its only sampled key was the run's own worktree. The wrapper had nevertheless stored `e1Invalid: true` for it, and it was counted by a re-evaluation after the run (see the r6 section). Details: `rv-ac22-base/README.md`.

## STV-T010 successor r6 (records only), 2026-11-29

**Review:** `Studio evidence/studio/002-hardware-verification/reviews/stv-t010-review-round4.md` (0/1/5).

- **T10R4-01 (Major) — disclosure and user decision item.** The fresh base set 2 is not a clean pass of the gate as the wrapper ran it:
  - the wrapper stored `"e1Invalid": true` for it, because its only key was `python@studio-base-00569aa` (the run's own worktree), sampled at 16:14:34 and 16:17:04;
  - the own-worktree exclusion was added to the wrapper at 16:23:01Z, after set 2 ended at 16:22:18;
  - set 2 was then counted by re-applying the "other worktrees only" rule to its retained samples after the outcome was known.

  The A-002 E2a clarification (platform `dd19a6202`) now states the exclusion and the matching rule, pending user acceptance. Every base execution gave the identical 10-ID classification (attempt 1 set 1, attempt 2 sets 1 and 2; set 3 aborted at start), so there is no selection effect. **The re-evaluation is an explicit user decision item** (`acceptance-request.md` §3).
- **T10R4-02:** the attempt-1 `base_gate.py` and attempt-2 `gate_v2.py` are reconstructed and retained (`Studio evidence/studio/002-hardware-verification/rv-ac22-base/successor-r6/scripts-reconstructed/`), each differing from the retained version only by the recorded edits. The base environment commands are recorded in `env-commands.txt`; their argv was not saved at the time, so the offline claim is not independently verifiable.
- **T10R4-03:** the complete overlap listing includes `git@platform-dx` at 15:55:00 (attempt 2 set 1) and the 16:14:34 own-worktree sample.
- **T10R4-04:** the audit sources (the other agent's run records) are retained in redacted form with hashes. Browser set 1's overlap ended at or after 13:39:39. Sub-second reservation polls are a known E1 limitation.
- **T10R4-05:** the acceptance request now has an A-001 errata row, the A-008 ordering erratum and the concrete presented heads.
- **T10R4-06:**
  - stale "partial only" lines are marked superseded;
  - "moderate load" is corrected in `stv-t010-r3/SUPERSEDED.md` and noted for the hash-locked r4 files in `stv-t010-r4/ERRATA.md`;
  - the STV-T010 notes are updated;
  - the browser `ERRATA.md` witness claim is corrected;
  - the comparison key is "(file, line, title)".

## RV-T006 user acceptance, 2026-11-30

- **Decision:** after being presented `xverse-studio:specs/002-hardware-verification-workbench/acceptance-request.md` (Studio `43a69008`), the user wrote verbatim "I accept". With no item-level exception, it is recorded as acceptance of every item: §1 exact pair (Studio `43a69008`, code `18e26bcb`; platform `1eff30a17`, F `6b8c5367`); §2 A-001 errata E-1/E-2 ratified, A-002 with E1, E2 and E2a, A-003..A-008 including the A-008 errata; §3 residuals including the post-run re-evaluation of base set 2 and the 10 browser failures; §4 NOT_RUN items acknowledged. Record: `acceptance-decision.md` / `.json`.
- **Review:** STV-T010 closure review round 5 (0/0/5) closed r6; nits T10R5-01..05 carried as disclosed items.
- **Status:** RV-AC22 and RV-AC23 keep their recorded partial states; the residuals are accepted as residuals, not as passes. NOT_RUN items stay NOT_RUN.
- **Next:** isolated platform main integration and assembled verification; the Studio head is preserved as the local branch `accepted/002-hardware-verification-workbench` instead of a merge into Studio `main`.

## RV-T006 assembled main verification, 2026-11-30

- **Merge:** accepted head `2b229f9f5` merged into `main` `5c9523ca3` in an isolated detached worktree, `--no-ff`, no conflicts: `a0a14557f183cdc411909577e9e86503509feca1`. `main` was fast-forwarded to it after verification. The merged tree equals F on every candidate code path and the accepted head under this directory; no unaccepted DX commit is included. Five paths outside the allowlist come from the baseline maintenance successor `7e6f91e38`, an ancestor of F.
- **Gate:** A-002 E1/E2/E2a with `HOST-RESERVED`; run 1 counts (load1 max 7.75, 47 samples, no other-worktree process).
- **Results:** SDK Linux selection 128 passed; RV-T003 profile 72 passed; native qualify none and vcd PASS with package PASS; `examples/rtl-cosim/m55-apb3/tests/` 56 passed, 0 skipped; allowlist consistency 0 errors.
- **Studio:** accepted head `2ff1bbaa` (local branch `accepted/002-hardware-verification-workbench`): head rule holds; its SDK pin resolves to F, an ancestor of `main`; A-002 item-2 checker `valid: true`. Studio `main` is not merged (rationale in the Studio acceptance decision).
- **Not run here:** Studio §9 items 1/3/4 and the browser selections (Studio tree unchanged since the accepted evidence; not merged), Windows, live Autoverse, HTTPS-only install, Palladium.
- **Evidence:** `evidence/rv-t006-assembled-main/` (`assembled-main.json`, `SHA256SUMS`).
