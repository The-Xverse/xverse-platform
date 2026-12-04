# Acceptance adapter and execution ledger

**All 24 new cases: NOT_RUN. Implementation: PLANNED. User acceptance: NOT_GRANTED.** This file indexes the authoritative case definitions in [canonical §12](design_draft.md#12-verification-and-evidence-requirements). The exercise descriptions aid implementation and evidence collection; they neither replace the full oracle nor assert results.

## Case ledger

A case can span several tasks or checkpoints. M0 direct capture is a prerequisite for M1, not a substitute for Studio's complete browser/backend/native chain. Task contributions are allocated in [unit-specifications.md](unit-specifications.md) and [traceability.json](traceability.json).

| Case | Verification focus | Planned lane | Contributing tasks | Current result |
| --- | --- | --- | --- | --- |
| `RV-AC01` | Exact paired baseline, provenance and feature numbering | M0 inventory/source identity | `RV-T001`, `RV-T002` | NOT_RUN |
| `RV-AC02` | Canonical UI/CLI executable identity | M0/M1 schema + preparation + browser | `RV-T003`, `STV-T001`, `STV-T003`, `STV-T005` | NOT_RUN |
| `RV-AC03` | Closed-profile and finite-mapper rejection | M0/M1 contract negatives | `RV-T003`, `STV-T001`, `STV-T003`, `STV-T005` | NOT_RUN |
| `RV-AC04` | Inert registration and byte-safe reference enrollment | M0/M1 package/enrollment | `RV-T004`, `STV-T002`, `STV-T005` | NOT_RUN |
| `RV-AC05` | Fresh preflight and mutation invalidation | M1 backend admission | `RV-T004`, `STV-T002`, `STV-T003`, `STV-T005` | NOT_RUN |
| `RV-AC06` | Actual direct capture, positive and disconnected IRQ | M0 direct native; M1 provider/browser | `RV-T004`, `STV-T002`, `STV-T003`, `STV-T004`, `STV-T006`, `STV-T005` | NOT_RUN |
| `RV-AC07` | RTL behavioral contract and admitted access width | M0 RTL; M1 preparation | `RV-T002`, `RV-T003`, `STV-T003` | NOT_RUN |
| `RV-AC08` | Actual browser workflow and keyboard controls | M1 browser/native | `STV-T001`, `STV-T005` | NOT_RUN |
| `RV-AC09` | Capacity, idempotency and reconnect/lost acknowledgement | M1 backend/browser | `STV-T002`, `STV-T003`, `STV-T004`, `STV-T005` | NOT_RUN |
| `RV-AC10` | Actual native normal stop/cancel/timeout cleanup | M0 qualification; M1 native lifecycle | `RV-T004`, `STV-T004` | NOT_RUN |
| `RV-AC11` | Uncertain ownership and recovery remain fenced | M1 native failure/ownership | `STV-T004` | NOT_RUN |
| `RV-AC12` | Two public Argus sources and independent identities | M1 public Argus integration | `STV-T006` | NOT_RUN |
| `RV-AC13` | Current integrity detects source corruption | M1 source-tamper integration | `STV-T006` | NOT_RUN |
| `RV-AC14` | Missing/invalid/failing capture and cleanup remain distinct | M1 native/result/UI negatives | `STV-T004`, `STV-T006`, `STV-T005` | NOT_RUN |
| `RV-AC15` | Clock semantics and exact large integer ticks | M1 evidence; M2 comparison | `STV-T006`, `STV-T005`, `STV-T008` | NOT_RUN |
| `RV-AC16` | Optional real VCD caps and partial coverage | M2 native VCD + artifact projection | `RV-T005`, `STV-T007` | NOT_RUN |
| `RV-AC17` | Safe artifacts, privacy, retention and backup | M2 artifact/retention | `STV-T002`, `STV-T005`, `STV-T007` | NOT_RUN |
| `RV-AC18` | Tool-free readback and independently admitted rerun | M1 readback; M2 rerun/retention | `STV-T006`, `STV-T007`, `STV-T009` | NOT_RUN |
| `RV-AC19` | Original external bytes and normalization provenance | M2 synthetic external fixture + browser | `STV-T008` | NOT_RUN |
| `RV-AC20` | Strict inert import rejection boundaries | M2 parser/security negatives | `STV-T008` | NOT_RUN |
| `RV-AC21` | Qualified functional comparison outcomes | M2 synthetic comparison + browser | `STV-T008` | NOT_RUN |
| `RV-AC22` | Affected existing Linux/Autoverse regression preservation | M0 baseline inventory; M2 selected existing Linux suites | `RV-T001`, `STV-T010` | NOT_RUN |
| `RV-AC23` | Exact candidate, evidence, review and acceptance record | M2 exact-pair delivery review | `RV-T004`, `STV-T002`, `RV-T005`, `STV-T010`, `RV-T006` | NOT_RUN |
| `RV-AC24` | Public/private target admission gate | M3a public contracts; M3b private intake | `RV-T007` | NOT_RUN / separate target gates |

## Planned evidence exercise

| Case | Evidence to collect at the exact candidate |
| --- | --- |
| `RV-AC01` | Record checkout/dirty state, pair and dependency witnesses, source hashes and preserved feature namespaces. |
| `RV-AC02` | Feed the same original bytes to both routes; compare semantic/plan identities and a layout-only edit. |
| `RV-AC03` | Attempt unsupported profile/graph/bus/reset/clock/path fields; establish rejection before acquisition. |
| `RV-AC04` | Observe no acquisition/download on declarations; reject wrong/shortened/aliased/changed bytes and a self-consistent forged bundle absent from independent host trust. Check clean successor and full Renode closure identity. |
| `RV-AC05` | Expire or mutate each admission input after preflight and demonstrate backend refusal on start. |
| `RV-AC06` | Read both actual snapshots for each case, including the later negative observation; retain actual memory-read capture and native identities. |
| `RV-AC07` | Repeat the retained six behavioral scenarios and reject unsupported access semantics at preparation. |
| `RV-AC08` | Operate the real running product through both cases, stop, reload/frozen readback and keyboard control; retain browser trace and run IDs. |
| `RV-AC09` | Exercise duplicate and changed starts, one-active-run capacity, cumulative claim128/129 boundary and lost acknowledgement; no second process or automatic root rotation. |
| `RV-AC10` | Exercise capture-wait/public-stop ordering, immediate unexpected exit after capture, delayed readiness and capture/observe/cancel races. Measure verified provider receipt-to-release against cooperative wakeup/cleanup budgets; overrun/unknown cannot pass. |
| `RV-AC11` | Inject owner/handle/task/recovery uncertainty and TERM refusal; preserve unknown cleanup and prevent reuse/signaling reconstruction. |
| `RV-AC12` | Inspect both original source manifests and projected/exported plan versus input semantic identities. |
| `RV-AC13` | Alter or remove each original source/manifest/artifact and truncate events; re-read to expose integrity degradation. |
| `RV-AC14` | Keep processExitCode null with unavailable-public-API reason; exercise unexpected exit, missing/malformed capture, unexpected negative observations and cleanup unknown across API/UI without conflation. |
| `RV-AC15` | Read clock units/origins and large decimal-string ticks; reject unsupported cross-clock timing conclusions. |
| `RV-AC16` | Capture real fixed signals with trace off/on and each cap; inspect bytes, last tick and explicit partial coverage. |
| `RV-AC17` | Reject unsafe artifact resolution/type/size, rehash on download and restore retained new roots/records without exporting private code/paths. |
| `RV-AC18` | Remove tools for historical capture/provenance/receipt read, then rerun with fresh ID/current permit; changed or missing original inputs must refuse activation. |
| `RV-AC19` | Import clearly synthetic normalized input and original bytes; inspect recomputed hash and retained producer/normalization qualifications. |
| `RV-AC20` | Exercise malformed/oversized/version/duplicate/nonfinite/path cases and observe no executable effect. |
| `RV-AC21` | Exercise exact comparison precedence, one canonical case/two phases, unknown firmwareVerdict, identical negative signatures retaining firmware failure, renamed/multi-case rejection, configured-clock mismatch and differing observation clocks. |
| `RV-AC22` | Run only the exact selectors/exclusions in contracts/linux-regression-selection.md at the assembled pair; record unavailable authorized live Autoverse checks as NOT_RUN and execute no Windows lane. |
| `RV-AC23` | Bind results to exact revisions/dirty digest and commands; preserve separate review/repair history and obtain explicit user acceptance of the pair. |
| `RV-AC24` | Admit public GPIO then UART only after reviewed M3a contracts/tests; require the private packet for M3b and retain concrete unknown/mismatch diagnostics. No public source inspection becomes runtime PASS. |

## Outcome interpretation

The reference's disconnected-IRQ case is an expected failure of the firmware. Only a complete match to the specified negative observations can make the **case assessment** pass. Firmware verdict, observed child/lifecycle state, explicitly unavailable native exit code, cleanup and source integrity remain visible separately. Known firmware failure is retained; timeout, malformed or missing capture, and unknown cleanup cannot be turned into a global PASS.

External comparison fixtures are synthetic tests of normalized import and selected functional fields. They are not a live Palladium comparison. Actual user-IP/HAL/Palladium work remains NOT_RUN under M3b until supplied facts, a reviewed admitted contract and real evidence exist. The CPU remains modeled; the reference establishes no full-SoC or cross-clock timing equivalence.

## Evidence packet required before acceptance

Use the canonical §12 schema1.0 receipt requirements: paired repository SHAs and dirty diff digest; requirement/task/case IDs; exact invocation array and working-directory role; permitted nonsecret environment and tool version/executable hashes; timestamps, timeout/cancel and exit status; bounded stdout/stderr digests; source/artifact identities; actual browser traces/run IDs; findings and successor verification. Missing metadata remains explicitly unavailable rather than reconstructed.

Portable copies declare their sanitization and preserve both original execution and sanitized-copy hashes. Current source integrity is checked separately from the originally recorded observation. A documentation-only successor can reference an older executed source only after proving relevant source bytes unchanged, and does not become a fresh execution.

## Candidate decision checklist

- [ ] Exact platform/Studio implementation pair and dirty state frozen; all dependency witnesses agree.
- [ ] M0–M2 canonical cases have sufficient current evidence for their complete scope; gaps, failures and unavailable authorized regressions are disclosed.
- [ ] Actual browser/backend/native positive and disconnected-IRQ cases are evidenced, including both snapshots and original identities.
- [ ] Normal cleanup is released within bounds; uncertain ownership and source integrity remain explicit and fenced.
- [ ] Separate read-only review findings are retained before any repair, with affected successor verification and traceability.
- [ ] Privacy, retained-result maintenance, rollback and current limitations are documented.
- [ ] User explicitly accepts the exact candidate/evidence pair before main integration; assembled-main verification is then recorded separately.

These are decision gates, not additional numbered acceptance cases. The current plan closes none of them.

## Historical proof kept separate

The standalone source `70ca4217a417bd67c3a6d84a8010319c40812266` and run `20261127T041658Z-e10d1bc8` are described in [canonical §2](design_draft.md#what-has-actually-run) and [sources.md §6](sources.md#6-reference-proof-and-toolchain-provenance). They include real reference firmware/RTL testing, but no Studio/public Maestro run, no new direct-capture qualification and no user IP. Supplemental runner/static-XDL metadata limitations remain attached to that packet. None of the RV-AC results above inherits PASS from it.

Windows obligations remain frozen and NOT_RUN; this plan creates no Windows acceptance gate. Existing Autoverse obligations remain with Studio001 and are neither waived nor automatically closed. REF-002 normative satisfaction is not claimed while the source text is unavailable.

## Refined witnesses without new acceptance IDs

- AC02/03/04/05/08/17 include unresolved first-project authoring, enrolled inventory and pre-run original receipt/provenance inspection; typed Apply uses the existing Deployment-then-Scenario source PUT sequence with returned revisions. Mixed/stale identities and incomplete, conflicting or ambiguous saves remain closed to readiness until explicit reconciliation. No native/host-file reads are exposed.
- AC20 includes immutable import record versus fresh current integrity, missing/changed originals, invalid stored metadata and identical retries that recheck rather than replay stale HTTP status.
- AC24 remains public/private target intake under M3; first-project enrollment does not satisfy it.
- The author Argus protocol probe checks synthetic annotations/storage only. AC12 remains NOT_RUN and still requires actual dual-source native/Studio evidence.

## Exact build qualification evidence

AC04/05/06/23 require the embedded verification receipt and canonical digest defined by contracts/verification-receipt.md: exact selected successful native qualification, clean current source/build/tool/runtime/template identities, complete fixed roster and original direct ready/capture/normal-stop proof. Explicit package selection refuses stale/mixed/legacy/incomplete receipts and missing or changed local witnesses. STV-T002 verifies the independent trust equality without silently rerunning or inventing evidence. The synthetic receipt example is schema data, not executed proof; all24 acceptance cases remain NOT_RUN.

AC04/05/18/20/23 also cover contracts/rtl-source-identity.md: composite-versus-raw substitution, wrong member/path, changed bytes, complete provenance-inventory disagreement, source-origin/containing-commit separation, and native/external identity comparison. AC05/06/18 cover the generated-script subsection of contracts/runtime-and-evidence.md: both original rendered scripts and exact manifest required, either-script/line-ending mutation refusal before acquisition, null until complete preparation, and retained historical identity after cleanup without re-rendering. The linked synthetic examples supply expected arithmetic only; these acceptance cases remain NOT_RUN.
