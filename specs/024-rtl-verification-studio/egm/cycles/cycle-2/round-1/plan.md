# Implementation plan adapter — platform024 / Studio002

**State:** all implementation **PLANNED**; all new runtime checks **NOT_RUN**. This plan indexes [canonical §11](design_draft.md#11-detailed-implementation-plan) and does not supersede it. Task definitions are canonical; the checkbox ledger is [tasks.md](tasks.md).

## Authorized sequence and source boundary

The current work product is an EGM design/handoff package. A subsequent user submission of the prompt first authorizes completion of the recorded EGM readiness work, then M0–M2 on isolated feature branches. Read egm/review-status.md before product implementation; if convergence is absent, repair recorded findings and run a new actual fresh-context cycle within the plan. The delivered cycle caps at5rounds and requires2consecutive clean complete rounds; R4 was not clean, so even a clean R5 alone cannot meet that condition. No R5 outcome is assumed here. Acceptance and main integration remain separate exact-candidate gates. M3a admits public GPIO then UART under reviewed additive contracts; M3b alone depends on the user target inputs. Do not interpret creation of this document as execution authorization or a passed milestone.

Begin from platform `7e6f91e385f836f0f0e944b8c830aee930f5c771` and Studio `00569aaef5bf5a52de5199cd6ffa947656af7989`; verify both checkout states and dependency witnesses. Port only enumerated reference assets from `70ca4217a417bd67c3a6d84a8010319c40812266`. The old reference's feature022 directory cannot replace the selected SDK's existing022. Record original and successor file identities under024.

Platform's referenced `.specify` constitution/commands are absent at the selected baseline; RV-T001 records the gap without fabricating them. Studio has its own constitution and workflow. Select Studio002 explicitly and preserve Studio001 task IDs and unfinished acceptance obligations. Preserve the Windows hold, including tests and packaging.

## Milestones, dependencies and exit evidence

| Milestone | Allocated tasks in dependency order | Exit evidence | State |
| --- | --- | --- | --- |
| M0 | RV-T001 → RV-T002 → RV-T003 → RV-T004 | Exact paired inventory; source provenance; retained reference tests repeated on successor; current package identity; actual two-snapshot direct capture and no-child/no-listener qualification. | PLANNED / NOT_RUN |
| M1 | STV-T001 after RV-T003; STV-T002 → STV-T003 → STV-T004 after RV-T004; STV-T006 after STV-T003, runtime checks after STV-T004; STV-T005 after STV-T001/004/006 | Real browser → backend → public Maestro → Renode/RTL → two Argus sources → browser. Both cases, stop, readback, uncertain-ownership boundaries and exact evidence. | PLANNED / NOT_RUN |
| M2 | RV-T005 then STV-T007; STV-T008 and STV-T009 after M1; STV-T010 after STV-T007/008/009; RV-T006 last | Bounded trace, safe retained artifacts, inert normalized import, qualified comparison, new-run admission, affected Linux regression and exact-pair review package. | PLANNED / NOT_RUN |
| M3a / M3b | RV-T007 after M2; public target review first, private inputs only for M3b | Reviewed public GPIO/UART contracts, then separately defined user-IP/HAL/Palladium cases; no placeholder acceptance or M0–M2 allowlist expansion. | M3a PLANNED / NOT_RUN; M3b BLOCKED_TARGET_INPUTS |

STV-T001 can prepare static UI/profile work while later M0 tasks proceed, using disjoint files. STV-T006 can develop pure readers/reducers after STV-T003, but cannot claim runtime verification before STV-T004. M2 parallel tasks must respect actual shared file ownership in the allowlist. Every milestone freezes a candidate, runs affected verification, receives separate read-only review, and repairs into a successor followed by repeated affected checks.

## Architecture and language allocation

The architecture and alternatives remain in [canonical §3](design_draft.md#3-architecture-and-decisions). These implementation allocations follow its existing boundaries.

| Module boundary | Language/runtime and purpose | Canonical decisions / tasks |
| --- | --- | --- |
| Reference IP, firmware, native bus adapter | SystemVerilog for real RTL; C for Arm firmware/startup; C++ for the Verilator/native bridge; fixed CMake recipe. Preserve hardware behavior and avoid a host-language substitute. | D02/D05/D06; RV-T002/004/005 |
| Profile and blueprint | JSON Schema plus ordinary XDL; existing Python schema registration/blueprint code. One executable model and finite admitted fields. | D01/D02; RV-T003, STV-T001 |
| Enrollment, preparation and original runtime owner | Existing Studio Python backend using public Maestro types and original child handles. Python handles orchestration, not per-transfer APB traffic. | D01/D03/D05; STV-T002/003/004/009 |
| Hardware evidence/import/comparison | Existing Python/public Argus APIs with strict versioned data models and bounded reads; preserve source identity independently of the simulator. | D04/D07; STV-T006/007/008 |
| Hardware panels and browser verification | Existing React/TypeScript UI and generated API contracts; existing Playwright harness for actual browser flow. The browser does not clock hardware or own the child. | D01/D02; STV-T001/005/007/008/010 |

The fixed native build remains outside Studio run lifecycle. Studio starts only the direct enrolled Renode apphost and its owned script; Robot and the standalone CLI remain host validation tools. Performance claims require measured evidence; no new throughput target or language rewrite is allocated.

## Implementation and public-contract controls

[implementation-files.json](implementation-files.json) enumerates exact repository/path/action/task allocations. [traceability.json](traceability.json) indexes them; its file links are planned assignments, not existence or execution evidence. Additional paths need a recorded amendment and affected fresh review before implementation. Generated output globs do not authorize adjacent production refactoring.

Use the current installed-provider extension, persistent public execution service, original `OwnedChild`, the exact [reference XDL bundle](contracts/reference-xdl.md), independent [host trust record](contracts/trust-record.md), and public evidence APIs. Normal capture publication leaves the child alive until public stop and provider cleanup release it. The public handle supplies child state but no exit code; no SDK API addition or private process read is allocated. A shared10second startup budget and owner cancellation Event use short state locks, at most50ms cooperative polling and5second cleanup; deadline overruns remain failure/unknown. Recheck the cumulative128claim root cap independently of one active run, including refusal of claim129 without rotation. If these cannot express the admitted behavior, stop the affected task and report the missing public contract before changing platform internals. A direct-child qualification failure cannot be bypassed with a shell, Robot child, PID-based signaling or a private Maestro writer.

Keep all accepted executable inputs in immutable effective configuration and plan identity. Preflight is side-effect-free and expires; start independently enforces current artifact/installation/profile/provider identity, capacity, idempotency and authorization. Evidence readback is separate from activation. [data-model.md](data-model.md) indexes these ownership and identity boundaries.

## Verification, review and rollout

[unit-specifications.md](unit-specifications.md) assigns acceptance cases to code/test boundaries; [acceptance.md](acceptance.md) lists all 24 cases as NOT_RUN. Preserve original capture bytes and separate outcome dimensions. Test actual positive and disconnected-IRQ native execution; use fault fixtures only for their named failure semantics. No screenshot, synthetic external fixture or prior standalone run can establish the full live lane.

Resolve actual tools from the selected environment and record executable hashes, versions and exact invocation arrays. Studio's pinned Python/Node environment and the reference's toolchain are distinct inputs, not evidence of compatibility by version name. Use the exact existing Linux node/file selection and exclusions in [linux-regression-selection.md](contracts/linux-regression-selection.md) and its JSON ledger; the earlier source file inventory is not an unfiltered test command. Do not run the excluded Windows-policy functions.

Retain source candidate SHAs/dirty state, bounded logs, commands/statuses/timeouts, artifacts, browser traces, run IDs, findings and repair evidence. Public copies preserve original hashes alongside sanitized-copy hashes and a declared transformation. User acceptance names the exact pair; integration follows only that decision and assembled-main verification.

Opt-in enrollment is the rollout boundary. Rollback removes future activation while retaining historical evidence; unresolved ownership continues to fence reuse and cleanup claims. Maintenance includes versioned readers, dependency identities, backup/retention coverage, privacy-safe evidence, and the M3a public-target / M3b private-input gates. Risks and detailed limits are canonical [§13–14](design_draft.md#13-risks-compatibility-maintenance-and-rollout).

## Model allocation

Canonical task guidance recommends Sol/high for bounded implementation, Astra/high for unresolved bus/lifecycle/evidence design and independent review, Terra for browser interaction review after functional proof, and Luna for bounded document consistency. These are planning recommendations, not measured cost/performance claims or model switches.

Control timing follows the existing asynchronous signed-command channel: the5second cooperative stop budget starts at verified provider receipt/terminal-intent selection, not HTTP acceptance. Late delivery after normal completion settles through existing RUN_TERMINAL_BEFORE_COMMAND reconciliation. See the canonical runtime contract for the exact race and command-result rules.

## Pre-run authoring and import refinements

The pre-run path is fixed by [enrollment-authoring.md](contracts/enrollment-authoring.md) and [enrollment.schema.json](contracts/enrollment.schema.json): existing provider/capabilities descriptors expose the bounded enrolled-build inventory, while the new read-only provider enrollment artifact GET returns only original build-receipt/source-provenance bytes. STV-T002 owns that reader/API and generated-client foundation before STV-T006 runtime evidence; no run, permit or evidence-store dependency is introduced. The static project begins with unresolved artifact tokens. Apply enrolled build previews typed source changes, then uses existing document PUT for Deployment followed by Scenario with the returned revision/ETag. Saves are per-document, not a transaction. Mixed identities, stale sets, failed/ambiguous second saves and concurrent edits keep readiness closed until explicit reload/reconciliation; existing source drafts and untouched documents are preserved.

The closed import contract is [import-result.md](contracts/import-result.md) with [import-result.schema.json](contracts/import-result.schema.json). POST/detail return immutable record plus freshly checked current integrity; the private storage wrapper is not a public response. Idempotency stores only the original record reference. An identical retry keeps that record but rechecks current bytes after lookup, so changed/missing sources remain visible without rewriting the original. Comparison consumes this qualified view under [comparison-result.md](contracts/comparison-result.md), not a flat cached import result.

The author [Argus protocol check](contracts/argus-protocol-probe.md) establishes only public annotation/storage behavior for synthetic nonexecutable fixtures. Corrected envelopes omit causation_id and use correlation_id=None. It is not provider, firmware, Studio or hardware-result proof and does not close RV-AC12, which remains NOT_RUN.

## Exact native qualification receipt

RV-T004 produces the exact native qualification receipt under [verification-receipt.md](contracts/verification-receipt.md) and its [closed schema](contracts/verification-receipt.schema.json) / [synthetic example and fixed roster](contracts/verification-receipt-examples.json). The selected object is embedded at build-receipt.json.verification; verificationReceiptDigest hashes its complete canonical UTF8 bytes, independently of the containing buildReceiptDigest. Keep the fixed eight package members. The native run.py qualify operation selects --trace-mode none for M0 or vcd for M2; package requires an explicit --verification-receipt path. No latest-result search, legacy result.json, stale/mixed build proof, successful subset from another invocation or self-enrollment is admitted. Bind the actual clean source, tools/runtime, binaries, templates, exact check roster, command/log facts and both original direct ready/capture witnesses. Studio M1 is not a prerequisite for this native M0 qualification. STV-T002 validates the embedded original and independent trust equality without re-executing tests at enrollment.
