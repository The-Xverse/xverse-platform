## What this proposes

This plan adds an opt-in Linux verification lane to X-Verse Studio that executes reference Cortex-M55 firmware against actual SystemVerilog compiled by Verilator, with Renode running as one directly owned child of the public Maestro service. M0 establishes the ported reference, native qualification, immutable packaging and direct capture recipe; M1 must demonstrate the complete Studio workflow for both normal operation and a deliberately disconnected interrupt. M2 adds bounded waveforms, retained artifacts, normalized external evidence, qualified functional comparisons and freshly admitted reruns. Execution authority comes from independently trusted host enrollment and backend admission, while lifecycle evidence, hardware observations, firmware verdict, case assessment, cleanup and integrity remain distinct. Public GPIO/UART and the user’s actual IP/HAL belong to separately gated M3 contracts and are outside the M0–M2 implementation-readiness claim.

## How the existing system works, per this document

The selected platform and Studio candidates already provide public Maestro execution and recovery APIs, installed-provider integration, authoring, preflight, run controls, frozen inputs and lifecycle evidence. A separate reference fixture has executed firmware and native RTL tests, including the disconnected-interrupt case, but has not run through Studio or public Maestro and has not consumed its illustrative XDL. The current public process handle owns an original child through pidfd-based mechanisms, exposes no process exit-code accessor and does not provide process-group ownership; Studio delivers control commands asynchronously rather than through a synchronous provider hook. Existing Studio 001/Autoverse behavior must remain intact, and Windows work remains frozen under the documented hold.

## Findings

### C2R1-C-001 — Nit: Capture instructions point in the wrong direction

**Affected scope:** §7, line 221, “Capture uses in-process Renode Python … at all seven addresses in the table below”; the relevant address table is at lines 207–217.

**Discrepancy and rationale:** The seven-address table precedes this instruction. There is no corresponding address table below it, so the directional reference briefly sends a new reader away from the capture contract they need. The intended table is otherwise identifiable, and this does not prevent understanding or implementation.

**Repair recommendation:** Change “the table below” to “the table above,” or refer explicitly to the seven-word snapshot address table.

## Comprehension assessment

No Blocker or Major comprehension gaps were identified within M0–M2. The document connects the proposed workflow to the stated existing capabilities and explains the principal project-specific concepts inline or through named documentation locations.

The following distinctions are sufficiently explicit:

- Native qualification and packaging precede Studio enrollment; task-local exits do not incorrectly depend on later aggregate acceptance.
- Bundle consistency does not grant execution authority. Independent trust selection, installation identity, enrolled inventory and fresh admission have separate roles.
- Normal completion uses an owner-selected stop intent; a ready marker or captured result does not establish current liveness, successful cleanup or a process exit code.
- The negative interrupt case can pass its case assessment while retaining a failing firmware verdict.
- Historical readback does not require current simulator enrollment, while rerun creates a new execution with current admission.
- External evidence is user-normalized and does not establish vendor authenticity or general Palladium equivalence.
- M3 requirements and missing private target inputs do not block the bounded M0–M2 reference lane.

The planned acceptance cases are future implementation obligations. Their unexecuted status was not treated as a design failure.

## Completion record

**Finding counts:** Blocker **0**; Major **0**; Nit **1**.

**Review status:** **COMPLETE.** Clean under §15’s criterion of no unsettled Blocker or Major findings, with one nonblocking cross-reference correction. This is a comprehension disposition for this frozen document, not implementation acceptance or evidence of overall EGM convergence.

**Target:** `/workspace/scratch/07665dbffb15/xverse-platform-egm/specs/024-rtl-verification-studio/egm/cycles/cycle-2/round-1/design_draft.md`

**SHA-256 verified before and after reading:**

```text
17c18d8e9a3d0ca9534a0b71cbf6e4acbf63e8ed487b290de078c389baa0c1c7
```

Both measurements matched the expected hash.

### Full-read attestation

The official persona was read completely: **4,748 bytes**, byte range **[0, 4748)**, **lines 1–69**.

The frozen target was read completely: **91,166 bytes**, byte range **[0, 91166)**, **lines 1–447**. Its content was displayed and read in the following bounded chunks; byte offsets are zero-based and half-open, and line ranges are inclusive.

| Chunk | Actual byte range read | Actual lines read |
| --- | --- | --- |
| 1 | [0, 7954) | 1–54 |
| 2 | [7954, 15949) | 55–119 |
| 3 | [15949, 23264) | 120–164 |
| 4 | [23264, 30659) | 165–196 |
| 5 | [30659, 38246) | 197–224 |
| 6 | [38246, 45552) | 225–253 |
| 7 | [45552, 53500) | 254–276 |
| 8 | [53500, 61475) | 277–318 |
| 9 | [61475, 69238) | 319–352 |
| 10 | [69238, 77132) | 353–385 |
| 11 | [77132, 84864) | 386–418 |
| 12 | [84864, 91166) | 419–447 |

No displayed chunk was truncated, and no target range was omitted.

### Isolation and verification limitations

This review used only the supplied review instructions, the official comprehension persona and the exact frozen target. I did not consult parent conversation history, memory, prior reviews, other agents’ reports or status, unfrozen drafts, linked contracts or source repositories. I did not spawn or contact other agents.

No files were edited, and no application, native or browser tests were run. Command execution was limited to read-only extraction and hash verification. Consequently, linked material’s existence, contents and consistency, baseline API behavior, prior execution claims and implementation feasibility were not independently verified. The shared workspace was accessible; these restrictions describe the sources actually consulted, not a claim of enforced filesystem isolation.
