## What this proposes

The design proposes a Linux reference verification lane inside the existing X-Verse Studio: canonical XDL selects an independently enrolled M55 firmware ELF and Verilator RTL library, public Maestro owns one direct Renode process, and the native Renode–Verilator bridge carries the firmware’s APB and interrupt interactions. M0 ports and pins the reference sources, qualifies the new direct capture recipe, and produces verifiable packages; M1 delivers the actual browser-to-native-to-evidence workflow for both normal IRQ operation and a deliberately disconnected IRQ. M2 adds bounded optional VCD capture, retained artifact access, inert normalized external evidence, restricted functional comparison, and newly admitted reruns from frozen inputs. Firmware outcome, expected-case assessment, lifecycle, cleanup, and evidence integrity remain separate facts throughout the UI and retained results. Public GPIO/UART and the user’s actual IP/HAL remain separately admitted M3 work, and neither the reference lane nor functional comparison establishes Palladium equivalence. (§§1, 3, 7–11, 14)

## How the existing system works, per this document

The selected Studio and SDK baselines already provide installed-provider integration, canonical XDL preparation, public Maestro execution and ownership APIs, and existing authoring, run-control, and evidence views. A separate reference fixture has built and executed real firmware and RTL through standalone tests, including the disconnected-IRQ case, but it has not run through Studio or public Maestro and does not consume its illustrative XDL. Maestro owns its lifecycle evidence store, while its public process handle supports original-child ownership without a public exit-code accessor; those constraints explain the proposed separate hardware evidence source and explicit unknown exit-code field. Studio currently delivers accepted controls asynchronously through a signed command channel, so the design places the decisive cancellation/completion ordering at the provider owner’s receipt boundary. Existing Autoverse obligations remain in place, and Windows work remains frozen under the stated hold. (§§2, 3, 7, 9)

## Review disposition

**COMPLETE — clean for M0–M2 design comprehension.**

| Severity | Count |
| --- | ---: |
| Blocker | **0** |
| Major | **0** |
| Nit | **0** |

No findings are issued; consequently, there are no `C2R3-C-*` finding IDs.

This conclusion concerns the comprehensibility of the frozen design. It does not declare implementation complete, independently verify the prior execution claims, or establish the correctness of linked contracts that this review was instructed not to open.

## Comprehension assessment

**Scope and intended result are clear.** The draft explains who needs the feature, why real M55 firmware and RTL execution matter, and why Studio belongs in the first functional milestone. It distinguishes plan completion, implementation acceptance, and success with the user’s actual target. The reference memory map and fixture cannot be mistaken for an already supplied user SoC contract. (§§1–4, 14)

**Authored inputs, enrollment, and authority connect coherently.** The reader can follow the path from an inspectable unresolved blueprint, through selection and application of a verified enrolled build tuple, to compilation, preflight, and authenticated execution admission. The draft distinguishes an inert artifact declaration from independently trusted executable bytes, and it explains why neither imported metadata nor an artifact URN becomes a host path or permit. The partial two-document save behavior is explicit: admission rejects incomplete or inconsistent tuples, and reload/reconciliation is the recovery path. More detailed serialization and schema decisions have named contract references rather than being left as unexplained automatic behavior. (§§5–6, 10)

**The lifecycle model is understandable.** Three logical units produce a nine-phase graph, but only CPU start acquires the Renode process; the firmware and IP phases manage immutable bindings. The direct-child restriction, aggregate startup deadline, separate runtime limit, asynchronous control boundary, original-handle cleanup, and fencing of unresolved ownership fit together. The draft also explains why normal completion requests public stop while Renode remains alive, why a ready marker is not proof of current liveness or firmware success, and why an unexpected exit after capture remains a lifecycle failure. (§7)

**The result and evidence model avoids an ambiguous overall “pass.”** Both cases have explicit seven-word expectations, including why the negative case retains the earlier polling result in its mailbox. The distinction between firmware failure and successful detection of the expected IRQ failure is readily paraphrasable. Lifecycle and hardware evidence remain separate sources; historical observations are preserved while current source integrity can degrade, and missing tools do not prevent inert historical readback. The three clock meanings—requested virtual durations, local RTL ticks, and host elapsed time—are also explicitly separated. (§§8–9)

**M2 comparison has a comprehensible boundary.** External data enters as an explicit user-normalized report with retained original bytes, without an unsupported claim of vendor authenticity. Comparison uses identified phases and selected functional values, with a stated precedence for malformed requests, missing or invalid evidence, incompatible inputs, different observations, and equal observations. Timing equivalence and full Palladium equivalence are outside that result. (§10)

**Task exits and acceptance gates are distinguishable.** The dependency table explains the difference between task-local evidence and completion of an aggregate acceptance case. In particular, native qualification does not wait for Studio enrollment, preparation tests do not imply live runtime acceptance, and M1 cannot close without the actual Studio/browser workflow. The remaining native, API, browser, failure-boundary, and regression checks are specified as implementation work. Their current `NOT_RUN` status is appropriate for this plan and is not a missing design decision. (§§11–12)

**M3 remains explicitly gated.** M3a requires separately reviewed public-target contracts; M3b additionally requires the user’s target and evidence inputs. Neither public source inspection nor a reference run admits those targets, and unresolved M3 inputs do not block the bounded M0–M2 work. (§§11, 14)

## Isolation, full-read, and hash attestation

The review used only:

1. The complete assigned persona:  
   `/workspace/scratch/07665dbffb15/egm-upstream/agents/comprehension.md`
2. The complete frozen canonical target:  
   `/workspace/scratch/07665dbffb15/xverse-platform-egm/specs/024-rtl-verification-studio/egm/cycles/cycle-2/round-3/design_draft.md`

The persona was read completely before the target. The canonical target contained **92,451 bytes**, all of which were read in six contiguous, non-overlapping intervals: **0–15,999; 16,000–31,999; 32,000–47,999; 48,000–63,999; 64,000–79,999; and 80,000–92,450**. **No content was truncated or skipped.**

The canonical SHA-256 matched the required value both before and after the complete read and review:

```text
Before: e048f36264d77eb60eb5da9db0a39d62d3749189c66107da8043bd51bcb3797e
After:  e048f36264d77eb60eb5da9db0a39d62d3749189c66107da8043bd51bcb3797e
```

No links were followed. No other contracts, source repositories, unfrozen plans, prior reviews, history, personal context, agent outputs, or `AGENTS` files were read. No collaboration calls, edits, tests, application commands, native execution, browser actions, or production commands were performed.
