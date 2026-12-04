## What this proposes

The document proposes a Linux-only Studio workflow for running a fixed Cortex-M55 firmware image against real SystemVerilog compiled into a Verilator library and loaded inside one directly owned Renode process. Users would author ordinary XDL, apply an independently admitted immutable reference build, preflight it, and run it through public Maestro APIs; results would keep firmware outcome, expected-negative case assessment, lifecycle, cleanup, and evidence integrity separate. M0 qualifies the standalone build and new direct-capture recipe, M1 delivers the actual Studio-to-native-runtime workflow, and M2 adds bounded waveforms, retained readback and rerun, inert external evidence import, and narrowly defined functional comparisons. Public GPIO/UART integration and the user’s own IP remain separately gated M3 work, and none of these milestones claims general Palladium equivalence.

## How the existing system works, per this document

The selected platform baseline already supplies public Maestro execution and released-claim recovery APIs, while the paired Studio baseline supplies installed-provider dispatch, preflight, run controls, frozen inputs, lifecycle evidence presentation, and an existing automotive demonstration workflow. A separate reference fixture has executed real firmware and RTL tests successfully, but it has not run through Studio or public Maestro and does not consume its illustrative XDL. Public Maestro owns its original lifecycle evidence source and original native child handle, so the proposed provider must create a separate hardware evidence source and retain ownership through the public APIs. The document also says that the available public handle cannot supply process exit codes or process-group ownership, and that Windows work remains expressly frozen.

## Findings

### G5-C-001 — Major — Task completion criteria conflict with the declared strict dependency order

**Affected scope:** §11, “Task ownership and order,” especially lines 331 and 338–342; §12, RV-AC04 and RV-AC09, lines 370 and 375. The qualification clarification in §6, line 162, is relevant.

**Discrepancy and rationale:** The table calls its dependencies **strict** and labels the last column **“Done means,”** but some early tasks require complete acceptance cases that include later tasks’ work.

For example:

- **RV-T004** must be done before **STV-T002** starts, yet its completion criterion includes **RV-AC04**. RV-AC04 includes independently admitted enrollment tuples in the provider descriptor and pre-run receipt/provenance reads, while STV-T002 is the later task that adds host enrollment and readiness.
- **STV-T002** must be done before **STV-T003** and **STV-T004**, yet its completion criterion includes **RV-AC09**, which requires active-run enforcement, cumulative execution-claim behavior, start idempotency, and lost-acknowledgement behavior. STV-T003 and STV-T004 subsequently introduce this provider’s public lifecycle mapping and runtime owner.

Section 6 explicitly says M0 qualification does not require finishing Studio M1. That makes the intended direction understandable, but it does not identify which clauses of the aggregate acceptance cases constitute the earlier tasks’ actual completion gates. The reader must choose between a literal dependency deadlock and an unstated rule that “Done means” includes only a task-specific subset of each cited acceptance case.

**Impact:** A fresh implementation session cannot apply the prescribed task order and completion checks consistently. It may stop prematurely, start a dependent task before its stated prerequisite is complete, or mark an entire acceptance case passed using evidence for only part of it.

**Recommended repair:** Separate task-local exit checks from milestone-wide acceptance coverage. Either split the aggregate cases into stable subcases, such as native-package checks versus Studio-enrollment checks, or add an explicit “required before dependents start” criterion to each affected task and identify which remaining acceptance clauses close later. Keep M0 native qualification and M1 runtime acceptance distinct in the task table itself.

This finding concerns the meaning of the written dependency and completion rules. It does **not** treat planned M0 qualification as missing merely because it has not run.

### G5-C-002 — Nit — Fused prose, identifiers, and version numbers make several references harder to interpret

**Affected scope:** Repeated throughout the document; representative instances are §2, line 44; §5, line 156; §6, lines 164–166; and §11, line 336.

**Discrepancy and rationale:** Many prose labels run directly into numbers or identifiers: examples include `and023`, `SDK7e6`, `Renode1.17.0`, `Python3.13.13`, and `Existing6RTL+2firmware`. Most remain recoverable from context, but `io.xverse.experiment0.1.0 Profile` is particularly unclear because it visually resembles one literal namespace rather than a namespace followed by a version.

**Impact:** Readers must repeatedly infer token boundaries. In references intended to guide schema registration or exact pin selection, this also makes it easier to copy an unintended combined identifier.

**Recommended repair:** Add spaces and consistent code formatting around prose references and values. For example, write “the `io.xverse.experiment` Profile, version `0.1.0`,” “Renode `1.17.0`,” and “six RTL cases plus two firmware cases.” Preserve actual machine-readable identifiers unchanged.

## Review outcome and counts

| Severity | Count |
| --- | ---: |
| Blocker | 0 |
| Major | 1 |
| Nit | 1 |
| **Total** | **2** |

**Disposition:** Complete comprehension review; **not clean**, because G5-C-001 remains a Major finding.

I could reconstruct the purpose and connection of every section. The document clearly distinguishes prior standalone evidence from planned direct capture and Studio integration, separates source integrity from imported-evidence authenticity, and distinguishes planned M3 admission from implemented reference support. I did not classify the unexecuted M0 qualification, gated M3 work, or unavailable normative REF-002 text as missing implementation merely because those items remain future or unavailable.

## Target identity and read attestation

- **Target:** `/workspace/scratch/07665dbffb15/xverse-platform-egm/specs/024-rtl-verification-studio/egm/reviews/round-5/design_draft.md`
- **Size:** 82,396 bytes.
- **Lines:** 436.
- **SHA-256:** `5abba26cc87af093fd0095cb6958478e2705ce3d1a74547a29e42a14467ab581`
- **Expected hash:** Matched before review and on the final identity check.
- **Persona read:** The complete 4,748-byte official `agents/comprehension.md` was read before the target.
- **Full target read:** Every byte was read in the contiguous half-open ranges `[0, 22000)`, `[22000, 44000)`, `[44000, 66000)`, and `[66000, 82396)`. Selected target passages were subsequently reread with line numbers.
- **Truncation:** No read output was truncated; no target range remains unread.
- **Isolation:** This report uses only the supplied task instructions, official comprehension persona, and immutable target. I did not consult linked contracts, source repositories, other files, review reports, other rounds, later canonical drafts, baselines, personal context, memory, private author answers, or agent status. I did not communicate with or spawn other agents.
- **Read-only compliance:** No files were written or modified, and no tests, builds, application launches, browser operations, or implementation actions were performed.
