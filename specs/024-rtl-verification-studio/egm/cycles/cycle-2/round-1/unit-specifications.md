# Unit and integration specification adapter

**Implementation: PLANNED. Verification: NOT_RUN.** This is a verification allocation for canonical [§11–12](design_draft.md#11-detailed-implementation-plan); it defines no new normative requirement or acceptance ID. The labels below identify design areas, not claims that code or tests already exist. Exact paths/actions/ownership remain in [implementation-files.json](implementation-files.json), with reverse links in [traceability.json](traceability.json).

## Verification assignments

| Unit or integration boundary | Owning/contributing tasks | Canonical acceptance cases | Required exercise and observable boundary |
| --- | --- | --- | --- |
| Closed XDL/schema and blueprint | `RV-T003`, `STV-T001`, `STV-T003` | `RV-AC02`, `RV-AC03`, `RV-AC07` | Use equal source bytes, layout edits and unsupported fields to establish the actual compiler/preparation boundary; preserve unknown content for editing without execution. |
| Reference firmware/native RTL | `RV-T002`, `RV-T004` | `RV-AC06`, `RV-AC07` | Repeat the actual retained RTL behavior and firmware loop on successor sources; direct capture is a new protocol requiring real reads at both intervals. |
| Build package and host enrollment | `RV-T004`, `STV-T002` | `RV-AC04`, `RV-AC05` | Verify all bytes and safe members before atomic publication; declarations and invalid bundles have no process/download effect. |
| Immutable preparation, admission and idempotency | `STV-T002`, `STV-T003` | `RV-AC02`, `RV-AC03`, `RV-AC05`, `RV-AC09` | Freeze every accepted executable field and enforce TTL, current identity, finite capacity and exact idempotency at the backend. |
| Original service/native owner | `RV-T004`, `STV-T004` | `RV-AC06`, `RV-AC09`, `RV-AC10`, `RV-AC11` | Qualify the direct apphost and retain original service/handle ownership; actual release and uncertain ownership are different outcomes. |
| Bounded capture and result reducer | `STV-T004`, `STV-T006` | `RV-AC06`, `RV-AC13`, `RV-AC14` | Treat original raw observations as the oracle; full positive and expected-negative signatures, late changes, absent/invalid capture and cleanup uncertainty remain independent. |
| Public dual-source evidence | `STV-T006` | `RV-AC12`, `RV-AC13`, `RV-AC18` | Use separate original lifecycle/hardware roots and public readers; verify both identities and retain immutable facts when current integrity changes or tools disappear. |
| Clock and numeric representation | `STV-T006`, `STV-T008` | `RV-AC15` | Preserve requested durations, local measured ticks and host clocks with explicit units/origins; large integer strings survive API/UI and no missing mapping is invented. |
| Real Studio controls/results/frozen inputs | `STV-T001`, `STV-T005` | `RV-AC02`, `RV-AC06`, `RV-AC08`, `RV-AC09`, `RV-AC14`, `RV-AC15` | Exercise the browser against real backend/native execution, including keyboard stop, reconnect and expected IRQ failure presentation; screenshots are supporting artifacts only. |
| Optional native VCD | `RV-T005`, `STV-T007` | `RV-AC16` | Use real signal output with default-off, byte/cycle caps and explicit partial coverage; HAL capture continues independently. |
| Safe download, privacy and retention | `STV-T007` | `RV-AC17`, `RV-AC18` | Resolve only owned manifest entries and verify digest/size/type; restore retained new roots/records and protect owned or unresolved runs. |
| Normalized external evidence parser | `STV-T008` | `RV-AC19`, `RV-AC20` | Use clearly synthetic original bytes, strict bounded report parsing and retained normalization/producer qualifications; imports stay inert. |
| Typed functional comparison | `STV-T008` | `RV-AC15`, `RV-AC21` | Require explicit case/identity/condition compatibility and complete verified inputs; exercise equal, different, incompatible and indeterminate outcomes. |
| Historical read and fresh execution | `STV-T006`, `STV-T009` | `RV-AC18` | Read old originals with tools absent; a rerun creates new run/permit and rejects stale or missing artifacts without recovering old signaling authority. |
| Pair preservation and delivery records | `RV-T001`, `RV-T006`, `STV-T010` | `RV-AC01`, `RV-AC22`, `RV-AC23` | Select affected Linux contracts, retain exact evidence and independent repair history, and keep user acceptance separate; frozen Windows tests remain unexecuted. |
| Target intake gate | `RV-T007` | `RV-AC24` | Public GPIO/UART require M3a contract/allowlist review; the user target then requires M3b private facts. Neither inherits reference admission or runtime evidence. |

An acceptance case can span multiple units and milestones. Contribution by a pure parser or fixture test closes only that boundary; it does not close the live case. Canonical §12 remains the complete oracle. In particular, a simulated process fixture can test refusal/unknown cleanup, but RV-AC06/08/10 require actual admitted Renode/browser/native observations as specified.

## Planned test-file assignment

These paths are copied from the implementation allowlist. Existing regression selection is frozen by exact selectors and exclusions in [linux-regression-selection.md](contracts/linux-regression-selection.md), refining [sources.md §5](sources.md#5-ui-and-verification-anchors), without granting write access to those tests. Test names/commands/results are to be recorded from the actual candidate; no invocation is invented here.

| Repository / exact test path | Allowlist task allocation | Verification assignment |
| --- | --- | --- |
| `xverse-platform` / `examples/rtl-cosim/m55-apb3/sim/rtl_test.cpp` | `RV-T002` | `RV-AC07` |
| `xverse-platform` / `examples/rtl-cosim/m55-apb3/tests/firmware.robot` | `RV-T002` | Retained standalone regression; execution is repeated under RV-T002 and does not substitute for the new direct capture. |
| `xverse-platform` / `examples/rtl-cosim/m55-apb3/tests/test_runner.py` | `RV-T002`, `RV-T004` | Retained standalone regression; execution is repeated under RV-T002 and does not substitute for the new direct capture. |
| `xverse-platform` / `tests/test_rtl_verification_profile.py` | `RV-T003` | `RV-AC02`, `RV-AC03`, `RV-AC07` |
| `xverse-platform` / `examples/rtl-cosim/m55-apb3/tests/test_package.py` | `RV-T004` | `RV-AC04`, `RV-AC05`, `RV-AC23` |
| `xverse-platform` / `examples/rtl-cosim/m55-apb3/tests/test_direct_capture.py` | `RV-T004` | `RV-AC06`, `RV-AC10`, `RV-AC23` |
| `xverse-platform` / `examples/rtl-cosim/m55-apb3/tests/test_trace_bounds.py` | `RV-T005` | `RV-AC16`, `RV-AC23` |
| `xverse-studio` / `tests/contract/test_renode_verilator_admission.py` | `STV-T002`, `STV-T003` | `RV-AC03`, `RV-AC04`, `RV-AC05`, `RV-AC06`, `RV-AC09`, `RV-AC17`, `RV-AC23` |
| `xverse-studio` / `tests/contract/test_renode_verilator_preparation.py` | `STV-T002`, `STV-T003` | `RV-AC02`, `RV-AC03`, `RV-AC05`, `RV-AC07` |
| `xverse-studio` / `tests/contract/test_renode_verilator_owner.py` | `STV-T004` | `RV-AC06`, `RV-AC09`, `RV-AC10`, `RV-AC11` |
| `xverse-studio` / `tests/integration/test_renode_verilator_execution.py` | `STV-T004` | `RV-AC06`, `RV-AC10`, `RV-AC11`, `RV-AC14` |
| `xverse-studio` / `tests/integration/test_hardware_verification_evidence.py` | `STV-T002`, `STV-T006` | `RV-AC04`, `RV-AC05`, `RV-AC12`, `RV-AC13`, `RV-AC14`, `RV-AC15`, `RV-AC17`, `RV-AC18` |
| `xverse-studio` / `tests/e2e/hardware-verification.spec.ts` | `STV-T005` | `RV-AC02`, `RV-AC03`, `RV-AC04`, `RV-AC05`, `RV-AC06`, `RV-AC08`, `RV-AC09`, `RV-AC14`, `RV-AC15`, `RV-AC17` |
| `xverse-studio` / `tests/integration/test_hardware_artifacts.py` | `STV-T007` | `RV-AC16`, `RV-AC17` |
| `xverse-studio` / `tests/integration/test_hardware_retention.py` | `STV-T007` | `RV-AC17`, `RV-AC18` |
| `xverse-studio` / `tests/integration/test_hardware_external_import.py` | `STV-T008` | `RV-AC19`, `RV-AC20` |
| `xverse-studio` / `tests/integration/test_hardware_comparison.py` | `STV-T008` | `RV-AC15`, `RV-AC21` |
| `xverse-studio` / `tests/e2e/hardware-comparison.spec.ts` | `STV-T008` | `RV-AC15`, `RV-AC19`, `RV-AC21` |
| `xverse-studio` / `tests/integration/test_hardware_rerun.py` | `STV-T009` | `RV-AC18` |

## Failure boundaries and oracle discipline

Admission tests consume the exact finite resource bundle in contracts/reference-xdl.md and distinguish static XDL validity, installed readiness, finite permission and actual execution. Reject a forged but self-consistent executable bundle unless its actual manifest/build/tool/artifact hashes match the independently selected host trust record; recheck the complete runtime closure and clean-source successor policy. Test a change after preflight and before start, not only rejection at initial parsing. Idempotency tests observe acquisition counts and retained run identity, including a missing acknowledgement or reconnect.

Ownership tests cover aggregate startup10seconds, short owner locks, cancellation Event polling at most50ms, and5second cooperative cleanup. A complete capture leaves the child alive until public stop; test immediate unexpected exit after capture and concurrent capture/observe/cancel. No public exit-code API exists, so assert null plus explicit unsupported availability. Test the cumulative128claim cap separately from one-active capacity. Ownership tests observe the original handle and cleanup result. A live backend PID does not establish a live backend task, and a stale recorded PID cannot restore authority. The direct apphost must qualify with no runtime children/listeners. Normal stop needs actual released cleanup within deadline; TERM refusal or missing original ownership must stay unknown/fenced.

Hardware tests read real RTL state through the firmware/bridge. Both positive snapshots must retain the expected success signature; both negative snapshots must retain the expected disconnected-IRQ signature, including distinct mailbox/IP results. Raw capture identity and complete signature are required before assessing the case. Process liveness/release or a convenient single counter does not stand in for this oracle; a numeric process exit code is not exposed by the selected public handle.

Evidence tests alter originals and re-read projections to demonstrate invalid/unavailable integrity without rewriting historical observations. Compare separate `planDigest` and `inputSemanticDigest`; preserve lifecycle and hardware source IDs. Read completed capture, immutable provenance and original build/source receipts after removing execution tools without activating or re-enrolling them.

Importer/comparison tests use explicitly synthetic external fixtures, one canonical case with after-run/after-settle phases, and explicit firmwareVerdict. Identical expected-negative signatures must agree while preserving firmware FAIL; renamed/multi-case reports are refused and unknown verdict is indeterminate. They establish parsing and functional comparison behavior, not a real Palladium export grammar or live cross-simulator result. Private source, code and paths remain outside default exports. Clock tests preserve exact integer values and absent mappings.

## Evidence assignment and review

Every executed test record will cite its canonical case, owning task, exact source pair, tool/environment identity, command array, exit/timeout/cancel outcome, bounded log and source/artifact digests. Browser cases also retain actual run IDs and a browser trace. Review findings precede repairs; successor sources repeat affected verification. [acceptance.md](acceptance.md) retains the NOT_RUN ledger until such evidence exists.

M3a public-IP tests are not designed by substituting reference constants; use the pinned GPIO/UART annex and a reviewed additive contract/allowlist. RV-T007 then records M3b private packet completeness and unsupported facts; actual user target tests require canonical §14 intake and reviewed contract. Windows implementation and tests remain frozen, including portable Windows-policy cases.

Control timing follows the existing asynchronous signed-command channel: the5second cooperative stop budget starts at verified provider receipt/terminal-intent selection, not HTTP acceptance. Late delivery after normal completion settles through existing RUN_TERMINAL_BEFORE_COMMAND reconciliation. See the canonical runtime contract for the exact race and command-result rules.

## Refined first-project and import witnesses

Within existing AC02/03/04/05/08/17, admission tests cover first static source with unresolved tokens, absent/forged/stale enrollment, the bounded pre-run receipt/provenance GET and refusal of native/path reads. Existing evidence tests check original receipt byte/size/digest projection without a run and later tool-free run evidence. The existing hardware browser test covers explicit preview/apply, Deployment then Scenario PUT with returned revision, preservation of drafts/other documents, failed or ambiguous second save, concurrent-tab conflict, late project response and reload/reconciliation before preflight. A failed Apply cannot claim a cross-document transaction or native acquisition. RV-AC24 stays the later M3 intake gate.

AC20 import tests alter/remove original files, retry the identical idempotent request, and require the same immutable record with freshly degraded current state. Invalid stored metadata is refused rather than silently repaired; comparison consumes only admitted current values. Existing import/comparison files own these checks. The corrected synthetic Argus annotation probe does not satisfy AC12 or a live acceptance case.

## Qualification receipt witnesses

RV-T004/STV-T002 use contracts/verification-receipt.md under AC04/05/06/23. Existing test_package.py covers explicit receipt selection, wrong/stale build and source/tool/template mutation, incomplete/failed/skipped roster, missing/truncated local logs, immutable embedding and trust mismatch. Existing test_direct_capture.py supplies the real two-case/two-phase original ready/capture evidence, post-capture liveness and cooperative normal-stop facts; refusal fixtures do not substitute for native execution. Existing test_trace_bounds.py supplies the additional fixed vcd group under RV-T005. All commands/counts/logs are bound to the exact qualifying source/build; native CLI exit facts do not make the Studio public handle expose an exit code. No Studio M1 evidence is required to produce M0 qualification. These are planned witnesses only.
