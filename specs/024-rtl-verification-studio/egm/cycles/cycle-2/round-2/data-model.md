# Data-model adapter — inputs, ownership and evidence

**State:** planned design; no schema or provider implementation is claimed here. This index explains relationships defined in canonical [§5](design_draft.md#5-canonical-model-and-closed-profile-contract), [§6](design_draft.md#6-artifacts-build-and-enrollment), [§7](design_draft.md#7-native-lifecycle-capture-and-cancellation), [§8](design_draft.md#8-hardware-behavior-clocks-and-results), [§9](design_draft.md#9-argus-traces-and-immutable-readback) and [§10](design_draft.md#10-studio-workflow-apis-and-comparison). Canonical contracts own exact field definitions, constants, limits and enums; this file adds no competing schema.

## Input and identity entities

| Entity / owner | Key relationships and meaning | Planned allocation |
| --- | --- | --- |
| Authored XDL / project | Original Component/System/Deployment/Scenario/Profile bytes; the exact reference bundle includes the experiment and RTL Profiles while retaining the five resource kinds; selected Scenario extensions bind their closed semantics. Logical firmware, CPU and IP identities share one admitted native execution owner. | RV-T003, STV-T001 |
| Artifact reference / catalog | Portable firmware/model URN plus expected byte digest and receipt identity. Registration is inert; a URN does not resolve itself into an executable host path. | RV-T004, STV-T002 |
| Reference bundle / native build recipe | Manifest, build receipt, fixed ELF/library/platform and owned script templates. Relative fixed members, individual size/digest and original/successor provenance bind source, tools and outputs. | RV-T002/004 |
| Enrolled installation / trusted host | Private, content-addressed copy verified against the independently host-selected trust record, complete Renode closure and provider/host identity. The bundle cannot authorize its own successor hashes. Host startup configuration supplies paths; project/API content cannot install code. | STV-T002 |
| Frozen submission and plan / public preparation | `CanonicalSubmission`, selection/schema pins/bindings, effective bytes and immutable lifecycle plan. `inputSemanticDigest` and `planDigest` identify different facts; layout is outside executable identity. | STV-T003 |
| Preflight / backend | Existing finite-lived check result bound to inputs/provider/schema/artifacts/enrollment. It neither owns a process nor authorizes a later changed start. | STV-T002/003 |
| Host execution permit / trusted backend | Exact preparation, lifecycle/runtime/environment binding and approval reference. This is authority issued at admission; imported metadata or a recorded PID is not a permit. | STV-T003 |

No sixth XDL resource and no new SQL run database are introduced. New inert import/comparison records use the existing Store with versioned kinds; hardware results are derived projections of retained originals.

## Lifecycle and authority entities

The phases below are conceptual steps from canonical §7, not replacement Maestro state enum values.

| Phase or condition | Owned state and valid transition | Retained meaning |
| --- | --- | --- |
| Unenrolled reference | Blueprint and metadata can be inspected; execution lacks an installed binding. | Static validity is distinct from availability and permission. |
| Admitted start request | After pure preparation, backend verifies current frozen inputs, enrollment/capacity and issues the exact host permit. | Same idempotency key and request refer to one run; a changed request conflicts. |
| Native start/readiness | One persistent provider owner retains its original `PublicExecutionService` and original `OwnedChild`; stage only bounded owned files. | Ready confirms initialization/ownership, not firmware success. |
| Observing | Direct Renode process executes firmware/native RTL and writes two bounded memory-read snapshots. | Host timing, requested virtual durations and any measured trace ticks retain separate meanings. |
| Completing | Freeze verified capture while the child waits; enter public stop, publish the owned stop marker in cleanup, release the original child and finalize evidence. | An exit before cleanup is unexpected failure even with capture. Capture assessment, child state, cleanup and integrity remain independent; public exit code is unavailable. |
| Stop, cancel or timeout | Public service acts through original handle and state version within deadlines. | Incomplete capture remains unknown/indeterminate; a timeout cannot create PASS. |
| Lost owner or uncertain cleanup | No reconstructed signaling authority; unresolved claim fences further runs. | Cleanup remains unknown. Existing public released-claim recovery applies only when its own provenance contract is met. |
| Historical read / fresh rerun | Read retained originals without tools; rerun gets a new ID and current admission/permit. | Prior source bytes are not rewritten, and old permission/child ownership is never reused. |

`FixedProcessInstallation` supports direct-child ownership, not a new process-group lifecycle. Qualification must demonstrate no runtime descendants/listeners. Runtime owner state cannot be reconstructed from persisted PIDs. One active run and one unresolved service context fence the installation. A separate cumulative128claim service-root cap includes completed runs; preflight/start expose remaining capacity and refuse claim129 without deleting or rotating the root. Startup shares10seconds across phases; owner cancellation polling is at most50ms and cleanup is5seconds, with cooperative overrun/unknown semantics rather than a hard OS guarantee.

## Capture, result and source entities

| Entity | Fields / links that must remain distinct | Integrity and completeness boundary |
| --- | --- | --- |
| Raw capture | Schema version, run/case/contract, plan and input semantic digests, artifact/installation identities, exactly two snapshots with raw unsigned32-bit reads and `requestedVirtualTimeNs`. | Atomically publish the bounded original file after actual memory reads; malformed, missing, oversized or identity-mismatched capture cannot support PASS. |
| Hardware result projection | `xverse.hardware-result/1.0`; run/snapshot identities; expected outcome; firmware verdict; case assessment; execution/child state; null processExitCode with explicit unsupported-by-public-handle availability; cleanup; original source IDs; current integrity/completeness; clocks/trace/limitations. | Derived read view; keep original observed outcome even when current integrity fails, and prevent that observation from becoming global acceptance. |
| Maestro source | `lc-<h>`, role `lifecycle`, original public-service Argus root. | Public lifecycle evidence remains owned by Maestro; no hardware writes into its private or closed stream. |
| Hardware source | `hw-<h>`, role `hardware-verification`, provider-owned `<runId>.hardware.argus` root. | Same run and compiled-plan identity; independent source integrity and explicit input semantic digest. Finalize after original file bytes settle. |
| Immutable provenance | Versioned provenance.json plus retained portable build/source receipts and tool/provider identities, linked from HardwareResult with bounded projection. | Read original identity and declared/observed clocks after the installation disappears; projection is not rebuilt from current tools. |
| Trace artifact | Fixed signal-set identity, VCD bytes/digest, local tick domain, bounds and coverage/truncation/last tick. | Optional and off by default; filling a cap stops trace output while HAL observation continues. A partial waveform cannot support absent coverage. |
| Evidence receipt | Exact paired revisions/dirty diff, requirement/task/case links, argv/environment/tool identities, statuses/times/log/source/artifact hashes, browser run IDs and review/repair records. | Original execution hashes and any sanitized-copy hashes are separate. A documentation successor does not imply a new execution. |

`h` is the first32 lowercase hexadecimal characters of SHA-256 over UTF8 runId; this keeps each source ID within the128character bound. The exact capture wrapper, provenance fields, clock and trace-status formats are owned by [runtime-and-evidence.md](contracts/runtime-and-evidence.md) and [provenance.schema.json](contracts/provenance.schema.json).

The expected-negative case preserves `firmwareVerdict: fail` when the full specified disconnected-IRQ signature makes `caseAssessment: pass`. Canonical §8 supplies the exact mailbox and IP values; in that case mailboxResult remains the earlier polling value while ipResult reflects completed second computation. Late observation of both snapshots matters. No field is synthesized from an expected constant, a process exit code or a test name.

## External import and comparison entities

| Entity / persistence | Identity and interpretation | Execution boundary |
| --- | --- | --- |
| External import / `hardwareEvidenceImport` | Versioned normalized report, original filename/bytes/digest, producer assertion, normalization description/version, supplied tool/firmware/RTL/configuration identities, exactly one canonical case with two phase records, firmwareVerdict and explicit unknowns. The admitted oracle derives expected signature/caseAssessment; imported reports cannot override it. | Inert. Original-byte integrity verifies retained bytes, not their producer or semantic mapping. Unknown grammar remains unsupported. |
| Functional comparison / `hardwareComparison` | Immutable normalized request, selected run and import, explicit case mapping, compatibility facts, selected functional fields and original source identities. | Recheck both sources on read. Missing/incomplete facts or unknown firmwareVerdict yield indeterminate; verified incompatible identity/configuration yields incompatible; equal selected fields never imply timing or Palladium equivalence. |

Both entities use strict bounded API models, existing idempotency and auth/CSRF/origin/host rules, and explicit retention/backup inventory. Decimal-string ticks preserve large integer values in the browser. Host paths, native code, source IP and authority are not imported as executable fields.

## Clock and result invariants

`requestedVirtualTimeNs` is a cumulative requested `RunFor` duration, not an observed timestamp. RTL ticks count rising edges at the reference clock from local model construction, including reset and MMIO-driven edges. Trace-control/status and closure follow the fixed trusted protocol; requested virtual durations are not mapped to these cycles. Host monotonic values measure host operation durations. No mapping is inferred between these domains or to Palladium clocks.

Result assessment follows the canonical reducer: unavailable/invalid source is indeterminate (decoding error may be error); complete mismatching observations fail; exact observations pass only the selected case. Cleanup or integrity failure still prevents delivery acceptance. The UI, API/export and comparison consumer must preserve those distinctions consistently.

All entities and transitions remain **PLANNED/NOT_RUN** for024/002. The separate reference proof in canonical §2 establishes no Studio entity, lifecycle or new capture protocol by inheritance.

Control timing follows the existing asynchronous signed-command channel: the5second cooperative stop budget starts at verified provider receipt/terminal-intent selection, not HTTP acceptance. Late delivery after normal completion settles through existing RUN_TERMINAL_BEFORE_COMMAND reconciliation. See the canonical runtime contract for the exact race and command-result rules.

## Pre-run authoring and import refinements

The pre-run path is fixed by [enrollment-authoring.md](contracts/enrollment-authoring.md) and [enrollment.schema.json](contracts/enrollment.schema.json): existing provider/capabilities descriptors expose the bounded enrolled-build inventory, while the new read-only provider enrollment artifact GET returns only original build-receipt/source-provenance bytes. STV-T002 owns that reader/API and generated-client foundation before STV-T006 runtime evidence; no run, permit or evidence-store dependency is introduced. The static project begins with unresolved artifact tokens. Apply enrolled build previews typed source changes, then uses existing document PUT for Deployment followed by Scenario with the returned revision/ETag. Saves are per-document, not a transaction. Mixed identities, stale sets, failed/ambiguous second saves and concurrent edits keep readiness closed until explicit reload/reconciliation; existing source drafts and untouched documents are preserved.

The closed import contract is [import-result.md](contracts/import-result.md) with [import-result.schema.json](contracts/import-result.schema.json). POST/detail return immutable record plus freshly checked current integrity; the private storage wrapper is not a public response. Idempotency stores only the original record reference. An identical retry keeps that record but rechecks current bytes after lookup, so changed/missing sources remain visible without rewriting the original. Comparison consumes this qualified view under [comparison-result.md](contracts/comparison-result.md), not a flat cached import result.

The author [Argus protocol check](contracts/argus-protocol-probe.md) establishes only public annotation/storage behavior for synthetic nonexecutable fixtures. Corrected envelopes omit causation_id and use correlation_id=None. It is not provider, firmware, Studio or hardware-result proof and does not close RV-AC12, which remains NOT_RUN.

## Exact native qualification receipt

RV-T004 produces the exact native qualification receipt under [verification-receipt.md](contracts/verification-receipt.md) and its [closed schema](contracts/verification-receipt.schema.json) / [synthetic example and fixed roster](contracts/verification-receipt-examples.json). The selected object is embedded at build-receipt.json.verification; verificationReceiptDigest hashes its complete canonical UTF8 bytes, independently of the containing buildReceiptDigest. Keep the fixed eight package members. The native run.py qualify operation selects --trace-mode none for M0 or vcd for M2; package requires an explicit --verification-receipt path. No latest-result search, legacy result.json, stale/mixed build proof, successful subset from another invocation or self-enrollment is admitted. Bind the actual clean source, tools/runtime, binaries, templates, exact check roster, command/log facts and both original direct ready/capture witnesses. Studio M1 is not a prerequisite for this native M0 qualification. STV-T002 validates the embedded original and independent trust equality without re-executing tests at enrollment.
