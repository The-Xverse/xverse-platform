# Implementation task adapter — platform024 / Studio002

**Status 2026-11-30:** the user accepted the exact M2 candidate on 2026-11-30 (RV-T006; Studio `43a69008` / code `18e26bcb`, platform `1eff30a17` / F `6b8c5367`; every item of the acceptance request, see `acceptance-decision.md`). STV-T010 review round 4 (0/1/5) was addressed records-only in r6, and closure review round 5 (0/0/5) closed r6; nits T10R5-01..05 are carried as disclosed items. Platform main integration and assembled verification are complete (merge `a0a14557f`, evidence `specs/024-rtl-verification-studio/evidence/rv-t006-assembled-main/`); the Studio head is the local branch `accepted/002-hardware-verification-workbench` (`2ff1bbaa`), not merged into Studio `main`. Where the 2026-11-29 status below says that no user acceptance has occurred, it is superseded.

**Status 2026-11-29:** RV-T001..T005 and STV-T001..T009 are implemented (states per task); STV-T010 is implemented (task-local verification passed; review closure pending; successors r2–r4, A-008 in r3, round-2 repairs in r4; A-002 S-R re-pin to F `6b8c5367` (Studio `18e26bcb`) done, and its §9 repeat passed under E1/E2 (item-3 run 2; run 1 void)); RV-T006 and RV-T007 remain planned. No aggregate case is closed and no user acceptance has occurred. Original planning sentence, unchanged: **All implementation tasks are PLANNED and unchecked; all verification is NOT_RUN.** Canonical task work, dependency order and done conditions are in [design §11](design_draft.md#task-ownership-and-order). This checklist reproduces those task IDs and work descriptions for Spec Kit use. It does not create a second task namespace or mark plan authoring as implementation.

Case contributions below explain where each task supports the canonical oracle; they do not weaken the complete case or expand the file allowlist. Requirement allocations are copied exactly from canonical §4. [traceability.json](traceability.json) carries direct and reverse requirement/task/case/file links, including code/test paths from [implementation-files.json](implementation-files.json).

The current authorization is preparation of this EGM package. Later implementation starts from the selected pair on isolated branches when the user submits its prompt. M0–M2 use the owned reference. M3a reviews public GPIO then UART before M3b waits for private target facts; neither is silently added to the reference allowlist. Preserve Studio001, SDK022/023, prior evidence and the entire frozen Windows lane.

`[P]` is the canonical parallel-candidate marker. Dependencies remain mandatory, and shared files require a single owner or serialization. A task with no allowed production path is a records/review/intake task; this checklist grants no implicit additional write path.

## M0 tasks

- [ ] **RV-T001 — M0.** Platform owner inventories paired pins/rules/locks, isolates branches, records missing constitution and frozen Windows lane.

    **Owner:** Platform owner. **Depends on:** none. **Canonical requirement allocation:** `RV-FR-001`, `RV-FR-016`. **Case contributions:** `RV-AC01`, `RV-AC22`.

    **Canonical done condition:** RV-AC01 plus documented baseline regression commands. **State:** IMPLEMENTED / PASS_TASK_LOCAL (2026-11-28; see validation.md). Inventory and Linux selection recorded; SDK selection 128 passed; Studio selection 128 passed + 1 pre-existing base failure; browser selection NOT_RUN until STV-T010. 2026-11-29: S-R re-pin to `F` = `6b8c536715af8a978615fcfba9638855fc137e21` performed (A-002, Studio `18e26bcb`); task-local PASS retained.

- [ ] **RV-T002 — M0.** Platform owner ports enumerated reference files, renames references to024, captures original/successor hashes and reproduces standalone tests.

    **Owner:** Platform owner. **Depends on:** `RV-T001`. **Canonical requirement allocation:** `RV-FR-001`. **Case contributions:** `RV-AC01`, `RV-AC07`.

    **Canonical done condition:** Existing6RTL+2firmware cases on successor, no old022 collision. **State:** IMPLEMENTED / PASS_TASK_LOCAL (2026-11-28; see validation.md). 19 files byte-identical to 70ca421; standalone 6 RTL + 2 Robot + 10 runner pass on successor.

- [ ] **RV-T003 — M0.** Platform owner freezes schema/blueprint contract and source-derived reset/IRQ constants; Studio owner registers same schema.

    **Owner:** Platform owner; Studio schema owner. **Depends on:** `RV-T002`. **Canonical requirement allocation:** `RV-FR-002`, `RV-FR-005`. **Case contributions:** `RV-AC02`, `RV-AC03`, `RV-AC07`.

    **Canonical done condition:** RV-AC02/03/07; no unresolved executable field. **State:** IMPLEMENTED / PASS_TASK_LOCAL (2026-11-28; see validation.md). Profile schema + six-resource graph; 72 tests; static probe digests reproduced.

- [ ] **RV-T004 — M0.** Platform owner adds package receipt and direct no-listener capture templates; qualifies the direct apphost with exact current outputs.

    **Owner:** Platform owner. **Depends on:** `RV-T003`. **Canonical requirement allocation:** `RV-FR-003`. **Case contributions:** `RV-AC04`, `RV-AC05`, `RV-AC06`, `RV-AC10`, `RV-AC23`.

    **Canonical done condition:** RV-AC04/06 and direct-child admission proof. **State:** IMPLEMENTED / PASS_TASK_LOCAL (2026-11-28; see validation.md). Final qualification 20261128T101923Z-db0316dd on provenance commit 0f7a50b3b under accepted A-001; package m0-final; 42 tests; code nits A1I-02..10 deferred to RV-T005 successor.

## M1 tasks

- [ ] **STV-T001 — M1 [P].** Studio owner adds blueprint/profile binding and hardware configuration panel using the canonical schema.

    **Owner:** Studio owner. **Depends on:** `RV-T003`. **Canonical requirement allocation:** `RV-FR-002`, `RV-FR-006`. **Case contributions:** `RV-AC02`, `RV-AC03`, `RV-AC08`.

    **Canonical done condition:** Static workflow, semantic-equivalent edit/source behavior; not live acceptance. **State:** IMPLEMENTED / PARTIAL (2026-11-28; see validation.md). Blueprint, schema registration and panels; existing-test fallout (withdrawn A-002 set) pending re-measured amendment.

- [ ] **STV-T002 — M1.** Studio provider owner adds host enrollment, hash/ISA/artifact readiness and launcher options.

    **Owner:** Studio provider owner. **Depends on:** `RV-T004`. **Canonical requirement allocation:** `RV-FR-003`, `RV-FR-007`, `RV-FR-017`. **Case contributions:** `RV-AC04`, `RV-AC05`, `RV-AC06`, `RV-AC09`, `RV-AC17`, `RV-AC23`.

    **Canonical done condition:** RV-AC04/05/09. **State:** IMPLEMENTED / PASS_TASK_LOCAL (2026-11-28; see validation.md). Real bundle enrollment, identities and pre-run reads; contract examples reproduced.

- [ ] **STV-T003 — M1.** Studio provider owner maps frozen XDL to public preparation/lifecycle/host permit and installs descriptor.

    **Owner:** Studio provider owner. **Depends on:** `STV-T002`. **Canonical requirement allocation:** `RV-FR-004`, `RV-FR-005`, `RV-FR-007`. **Case contributions:** `RV-AC02`, `RV-AC03`, `RV-AC05`, `RV-AC06`, `RV-AC07`, `RV-AC09`.

    **Canonical done condition:** Public preparation and stale/admission failure tests. **State:** IMPLEMENTED / PASS_TASK_LOCAL (2026-11-28; see validation.md). Descriptor and finite public preparation; refusal matrix.

- [ ] **STV-T004 — M1.** Studio provider owner implements persistent backend owner, native dispatch/observe/cleanup and source capture.

    **Owner:** Studio provider owner. **Depends on:** `STV-T003`. **Canonical requirement allocation:** `RV-FR-004`, `RV-FR-008`. **Case contributions:** `RV-AC06`, `RV-AC09`, `RV-AC10`, `RV-AC11`, `RV-AC14`.

    **Canonical done condition:** RV-AC06/10/11 on actual Renode. **State:** IMPLEMENTED / PASS_TASK_LOCAL (2026-11-28; see validation.md). Native Renode runs via public lifecycle with closed environment; Studio d2f11311 (a) 229 passed; claim count limited to own claims (no public SDK accessor).

- [ ] **STV-T006 — M1.** Evidence owner implements separate public hardware Argus writer/reader and result reducer/API.

    **Owner:** Evidence owner. **Depends on:** `STV-T003`; runtime verification additionally needs `STV-T004`. **Canonical requirement allocation:** `RV-FR-009`, `RV-FR-010`, `RV-FR-011`, `RV-FR-013`. **Case contributions:** `RV-AC06`, `RV-AC12`, `RV-AC13`, `RV-AC14`, `RV-AC15`, `RV-AC18`.

    **Canonical done condition:** RV-AC12/13/14/15. **State:** IMPLEMENTED / PASS_TASK_LOCAL (2026-11-28; see validation.md). Hardware Argus source, reducer, hardware-result API; fresh native runs read both sources.

- [ ] **STV-T005 — M1.** UI owner integrates real start/stop/results/frozen inputs and live browser tests.

    **Owner:** UI owner. **Depends on:** `STV-T001`, `STV-T004`, `STV-T006`. **Canonical requirement allocation:** `RV-FR-006`, `RV-FR-010`. **Case contributions:** `RV-AC02`, `RV-AC03`, `RV-AC04`, `RV-AC05`, `RV-AC06`, `RV-AC08`, `RV-AC09`, `RV-AC14`, `RV-AC15`, `RV-AC17`.

    **Canonical done condition:** RV-AC08; M1 cannot close without this task. **State:** IMPLEMENTED / PARTIAL (2026-11-28; see validation.md). Browser spec 13 passed natively; completed live resync during an active run NOT_RUN (sub-second fixed recipe).

## M2 tasks

- [x] **RV-T005 — M2 [P].** Platform owner adds opt-in bounded VCD and updated package identity; default reference still trace-off.

    **Owner:** Platform owner. **Depends on:** `M1`. **Canonical requirement allocation:** `RV-FR-012`. **Case contributions:** `RV-AC16`, `RV-AC23`.

    **Canonical done condition:** RV-AC16. **State:** IMPLEMENTED / PASS_TASK_LOCAL (2026-11-28; see validation.md). Successor r1: code `f9a3f9565`, provenance `694a18dea`, evidence `ba3a006c2`; qualifications `20261128T153039Z-82bbca34` (none) and `20261128T153234Z-0c06d6f8` (vcd); bundles `m2r1-none`, `m2r1-vcd`; amendments A-003, A-004; review round 2 0/0/3. Includes repairs of A-001 implementation nits A1I-02..10. Studio portion of RV-AC16 closes in STV-T007.

- [x] **STV-T007 — M2.** Evidence/UI owner adds safe artifact download and trace coverage panel, backup/retention support.

    **Owner:** Evidence/UI owner. **Depends on:** `RV-T005`. **Canonical requirement allocation:** `RV-FR-012`, `RV-FR-017`. **Case contributions:** `RV-AC16`, `RV-AC17`, `RV-AC18`.

    **Canonical done condition:** RV-AC17/18. **State:** IMPLEMENTED / PASS_TASK_LOCAL (2026-11-29; see validation.md). Studio `1c421098`..`3c79ff0b` (repairs r1–r4 after review rounds 1–4; round 5 0/0/3); nit T7R5-01 repaired in `a0dcd109`; allowlist deviations under A-006 (pending acceptance). Native complete trace coverage NOT_RUN (A-004 cap).

- [x] **STV-T008 — M2 [P].** Evidence/UI owner adds normalized external import and typed functional comparison/API/panel.

    **Owner:** Evidence/UI owner. **Depends on:** `M1`. **Canonical requirement allocation:** `RV-FR-011`, `RV-FR-014`, `RV-FR-015`, `RV-FR-017`. **Case contributions:** `RV-AC15`, `RV-AC19`, `RV-AC20`, `RV-AC21`.

    **Canonical done condition:** RV-AC19/20/21, labeled synthetic tests. **State:** IMPLEMENTED / PASS_TASK_LOCAL with labeled synthetic external evidence (2026-11-29; see validation.md). Studio `eaae4c33`..`f509e9a9` (repair r1; review round 2 0/0/4; nits T8R2-01..04 open). Real Palladium comparison NOT_RUN (M3b).

- [x] **STV-T009 — M2.** Studio provider owner enables frozen rerun only after new-id/fresh-admission/ownership rules pass.

    **Owner:** Studio provider owner. **Depends on:** `M1`. **Canonical requirement allocation:** `RV-FR-013`. **Case contributions:** `RV-AC18`.

    **Canonical done condition:** RV-AC18; no reuse of execution permit or child handle. **State:** IMPLEMENTED / PASS_TASK_LOCAL (2026-11-29; see validation.md). Studio `91bb2199`..`2474d15c` (repairs r1, r2; review round 2 0/0/4); T9R2-04 repaired in `a0dcd109`; code A-005 pending acceptance; separate review of repair r2 and `a0dcd109` pending.

- [x] **STV-T010 — M2.** Review/QA owner verifies affected Linux/Autoverse regressions and real browser candidate, updates002 traceability.

    **Owner:** Review/QA owner. **Depends on:** `STV-T007`, `STV-T008`, `STV-T009`. **Canonical requirement allocation:** `RV-FR-016`, `RV-FR-018`. **Case contributions:** `RV-AC22`, `RV-AC23`.

    **Canonical done condition:** RV-AC22/23 with no Windows execution. **State:** IMPLEMENTED; verification task-local PASS pending closure of its review (2026-11-29). Review round 1 0/1/7: T10-01 resolved by A-002 erratum E1 (`601acd017`, pending user acceptance), under which the r1 A-002 §9 item-3 run (Studio `831282f8`, platform `1f3c4c75c`) passes; T10-02..08 repaired in successor r2 (Studio `026f1f68`, platform `f00552dd3`); A-008 applied in successor r3 (Studio `ed78dd1f`, platform `a744e28e0`); review round 2 (0/1/3) repaired in r4 (Studio `81a03184`; A-002 erratum E2 `a4374839a`/`34eaab0bf`). A-002 S-R re-pin to F `6b8c5367` (Studio `18e26bcb`); §9 repeat on the final pair passed under E1/E2; RV-AC22 exact-pair browser clause run; closure review round 3 (0/1/5) repaired in r5 (fresh base classification, erratum note E2a, RV-T006 acceptance-request draft). Superseded states: r0 IMPLEMENTED / BLOCKED; r1 PASS_TASK_LOCAL. See validation.md. Acceptance runs on Studio `a0dcd109` + platform `db3f533fb`: A-002 §9 item 3 not passed (one intermittent Autoverse node); RV-T003 profile test fails at `db3f533fb` (stale literal after RV-T005); separate review of the STV-T010 candidate pending. No Windows work. **2026-11-30:** review round 4 (0/1/5) addressed records-only in successor r6; closure review round 5 (0/0/5) closed r6 (verification exit reached; nits T10R5-01..05 carried as disclosed items); the exact candidate, its residuals and amendments were accepted by the user (RV-T006).

- [x] **RV-T006 — M2.** Platform owner assembles exact-pair evidence/review/maintenance handoff and requests user acceptance of that candidate.

    **Owner:** Platform owner. **Depends on:** `STV-T010`. **Canonical requirement allocation:** `RV-FR-018`. **Case contributions:** `RV-AC23`.

    **Canonical done condition:** RV-AC23; no self-acceptance or auto-merge. **State:** PLANNED / NOT_RUN (2026-11-29: waits for the separate review of the STV-T010 candidate, the A-002 S-R re-pin and its §9 repeat, and explicit user acceptance of amendments A-002..A-007 and the exact candidate). **2026-11-30: accepted by the user** ("I accept", recorded as acceptance of every item of the acceptance request; `acceptance-decision.md`). Isolated main integration and assembled verification are in progress. **2026-11-30: done.** Merge `a0a14557f` (no conflicts) is on `main`; assembled verification passed (SDK selection 128, RV-T003 72, native qualify none/vcd and package PASS, m55-apb3 56; allowlist consistent; Studio pin = F). Evidence: `specs/024-rtl-verification-studio/evidence/rv-t006-assembled-main/`.

## M3a and M3b target-admission task

- [ ] **RV-T007 — M3.** Target owner admits public GPIO/UART through the M3a annex, then obtains private intake for M3b and reviews each additive contract/allowlist.

    **Owner:** Target owner. **Depends on:** `M2`; user target inputs only for M3b. **Canonical requirement allocation:** `RV-FR-019`. **Case contributions:** `RV-AC24`.

    **Canonical done condition:** RV-AC24; each target needs its own reviewed contract/tests. **State:** M3a PLANNED / NOT_RUN; M3b BLOCKED_TARGET_INPUTS.

## Contract refinements for the allocated tasks

RV-T003/STV-T001/STV-T003 consume the exact [reference XDL](contracts/reference-xdl.md), including typed substitutions and all three compiled units. RV-T004/STV-T002 consume the independent [host trust](contracts/trust-record.md); all build/test/package recipes pass --build-dir build/rtl-verification. STV-T004 implements capture-wait/public-stop ordering, explicit unavailable exit code, aggregate startup and cooperative cancellation budgets. STV-T006 retains immutable provenance; STV-T008 accepts one canonical case/two phases and compares firmwareVerdict separately from caseAssessment. RV-T001/STV-T010 use the exact [Linux selection](contracts/linux-regression-selection.md) and its exclusions. These are refinements of existing tasks/cases, not extra task IDs or completion claims.

## Completion discipline

At each milestone, freeze the actual source pair and update affected requirement/test/file links, execute the needed cases in the selected Linux environment, record failures and unavailable checks honestly, and obtain separate read-only review. Record findings before repairs; changed sources become a successor and repeat affected verification. A plan, source inspection, skipped test or previous reference result cannot check a runtime task complete.

RV-T006 requests explicit user acceptance of a concrete candidate/evidence pair. It does not self-accept, publish or merge. M3 and Windows statuses cannot be changed by closing reference tasks. Exact future commands, statuses and artifacts belong in validation/evidence records, not reconstructed from checklist text.

## Pre-run API and source-save task boundary

STV-T002 implements the enrollment inventory projection and original receipt/provenance GET in the existing planned hardware model/reader/API/generated-client files. This precedes STV-T006, which adds run evidence; it creates no dependency cycle. STV-T003 supplies the existing descriptor integration. STV-T001/005 implement the static unresolved-token project, explicit enrolled-build preview/apply, existing source PUT revision chaining (Deployment then Scenario), draft/late-response guards and closed failure handling under contracts/enrollment-authoring.md.

STV-T008 implements the closed immutable-record/current import projections and fresh identical-retry readback, with AC20 corruption/missing-original checks. Read the import/comparison schemas rather than preserving a flat legacy response. The synthetic Argus protocol check informs the annotation repair only; all implementation tasks and RV-AC12 remain NOT_RUN.

## Verification receipt producer and consumer

RV-T004 produces the exact native qualification receipt under [verification-receipt.md](contracts/verification-receipt.md) and its [closed schema](contracts/verification-receipt.schema.json) / [synthetic example and fixed roster](contracts/verification-receipt-examples.json). The selected object is embedded at build-receipt.json.verification; verificationReceiptDigest hashes its complete canonical UTF8 bytes, independently of the containing buildReceiptDigest. Keep the fixed eight package members. The native run.py qualify operation selects --trace-mode none for M0 or vcd for M2; package requires an explicit --verification-receipt path. No latest-result search, legacy result.json, stale/mixed build proof, successful subset from another invocation or self-enrollment is admitted. Bind the actual clean source, tools/runtime, binaries, templates, exact check roster, command/log facts and both original direct ready/capture witnesses. Studio M1 is not a prerequisite for this native M0 qualification. STV-T002 validates the embedded original and independent trust equality without re-executing tests at enrollment.

## Source and generated-script identity checks

RV-T004/STV-T002/STV-T006/STV-T008 apply [rtl-source-identity.md](contracts/rtl-source-identity.md) and its synthetic examples: derive the composite from the exact RTL member, preserve raw source pins, verify the complete provenance inventory and pre-existing origin, propagate one identity, and reject native disagreement or external comparison mismatch. STV-T003/STV-T004/STV-T006 apply the generated-script identity subsection of [runtime-and-evidence.md](contracts/runtime-and-evidence.md) and [generated-script-identity-examples.json](contracts/generated-script-identity-examples.json): validate both rendered originals, freeze the closed manifest digest at complete preparation, recheck before acquisition, and preserve historical null/value semantics. These refine existing tasks and allocated test files; no new task, payload member or production path is added.

RV-T005 supplies the additional vcd qualification group through its existing trace-bounds test path. RV-T004/STV-T002 contribute to AC04/05/06/23 by producing/binding and admitting the exact original proof; none of those component checks closes the full live Studio or candidate-acceptance gate. All work remains PLANNED/NOT_RUN.


## Task-local completion and aggregate acceptance

The canonical task table now defines exact local exit conditions required before dependents start and identifies coverage that closes later. The AC links in this adapter are scoped contributions, never full-case completion gates for an earlier task. RV-T004 exits on native qualification/package checks before Studio enrollment; STV-T002 exits on enrollment/projection/reader component checks before provider dispatch and active-run verification. Full RV-AC09 closes only after STV-T003/004 and browser/reconnect checks. Record task-local evidence and keep aggregate cases partial/NOT_RUN until all applicable clauses are verified. User acceptance and main integration remain separate. The traceability task_local_exit objects copy the canonical conditions; they introduce no new task/case IDs.
