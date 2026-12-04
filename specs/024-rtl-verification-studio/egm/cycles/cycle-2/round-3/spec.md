# Capability 024: firmware-driven RTL verification in Studio

**Status:** specification adapter; implementation **PLANNED**, new execution **NOT_RUN**, user acceptance **NOT_GRANTED**. Companion allocation: `xverse-studio/specs/002-hardware-verification-workbench`.

## Authority and use

[design_draft.md](design_draft.md) is the sole owner of this feature's requirements, architecture, task definitions and acceptance cases. This file is a Spec Kit index into that canonical design, not a second requirement source. Requirement labels below aid navigation; their normative behavior is in [§4](design_draft.md#4-requirements-and-acceptance-allocation). Resolve any discrepancy by recording it against the canonical design and refreshing the adapters, without silently broadening execution or file scope.

Use [plan.md](plan.md) for sequencing, [data-model.md](data-model.md) for entity/ownership relationships, [unit-specifications.md](unit-specifications.md) for verification allocation, [tasks.md](tasks.md) for the unchecked implementation worklist, [acceptance.md](acceptance.md) for the case ledger, and [traceability.json](traceability.json) for forward/reverse links. [implementation-files.json](implementation-files.json) alone defines permitted implementation paths.

## Stakeholder need and user scenarios

The user develops SoC IP and currently exercises its registers and interrupts using HAL firmware on a Cortex-M55 modeled in Palladium. The requested capability supplies an open-source functional verification lane inside existing X-Verse Studio. The reference executes Arm firmware against actual SystemVerilog compiled by Verilator and loaded in Renode; the CPU remains modeled. Public GPIO and UART are intermediate M3a admission targets; the user's own SoC and HAL follow through M3b intake and an admitted target contract.

The first functional scenario is to select the reference blueprint, inspect immutable firmware/model identities, preflight, run, and read results in Studio. Its normal case exercises polling and interrupt completion. Its second case deliberately disconnects the IRQ and must show a firmware failure together with the expected-negative case assessment. A complete browser/backend/native evidence chain is required.

A retained-result scenario reads original evidence after reload or tool removal, distinguishes observation from present integrity, and requires fresh admission for a new run. A later diagnostic scenario adds a bounded optional waveform and imports explicitly user-normalized external evidence for comparison of selected functional fields. These scenarios allocate the canonical requirements below; they introduce no additional identifiers or success criteria.

## Requirement index

All entries are **PLANNED**. Exact definitions: [canonical §4](design_draft.md#4-requirements-and-acceptance-allocation). Exact test oracles: [canonical §12](design_draft.md#12-verification-and-evidence-requirements).

| Requirement | Navigation label | Canonical tasks | Canonical cases |
| --- | --- | --- | --- |
| `RV-FR-001` | Paired baseline and reference provenance | `RV-T001`, `RV-T002` | `RV-AC01` |
| `RV-FR-002` | Canonical executable XDL | `RV-T003`, `STV-T001` | `RV-AC02`, `RV-AC03` |
| `RV-FR-003` | Inert registration and byte-verified enrollment | `RV-T004`, `STV-T002` | `RV-AC04`, `RV-AC05` |
| `RV-FR-004` | Actual firmware-to-native-RTL execution | `STV-T003`, `STV-T004` | `RV-AC06` |
| `RV-FR-005` | Finite APB/MMIO/reset/IRQ semantics | `RV-T003`, `STV-T003` | `RV-AC03`, `RV-AC07` |
| `RV-FR-006` | Studio in the first functional milestone | `STV-T001`, `STV-T005` | `RV-AC08` |
| `RV-FR-007` | Backend admission, immutability and capacity | `STV-T002`, `STV-T003` | `RV-AC05`, `RV-AC09` |
| `RV-FR-008` | Original child ownership and bounded cleanup | `STV-T004` | `RV-AC10`, `RV-AC11` |
| `RV-FR-009` | Separate public lifecycle/hardware evidence | `STV-T006` | `RV-AC12`, `RV-AC13` |
| `RV-FR-010` | Independent outcome and integrity dimensions | `STV-T006`, `STV-T005` | `RV-AC06`, `RV-AC08`, `RV-AC14` |
| `RV-FR-011` | Original clock semantics | `STV-T006`, `STV-T008` | `RV-AC15` |
| `RV-FR-012` | Bounded captures, diagnostics and traces | `RV-T005`, `STV-T007` | `RV-AC16`, `RV-AC17` |
| `RV-FR-013` | Historical readback and freshly admitted rerun | `STV-T006`, `STV-T009` | `RV-AC18` |
| `RV-FR-014` | Inert normalized external evidence | `STV-T008` | `RV-AC19`, `RV-AC20` |
| `RV-FR-015` | Qualified functional comparison | `STV-T008` | `RV-AC21` |
| `RV-FR-016` | Existing Linux/Autoverse and Windows-hold preservation | `RV-T001`, `STV-T010` | `RV-AC22` |
| `RV-FR-017` | Private material and non-executable imports | `STV-T002`, `STV-T007`, `STV-T008` | `RV-AC04`, `RV-AC17`, `RV-AC20` |
| `RV-FR-018` | Exact-candidate evidence, review and acceptance | `RV-T006`, `STV-T010` | `RV-AC23` |
| `RV-FR-019` | Explicit actual-IP intake and admission gate | `RV-T007` | `RV-AC24` |

## Scope and maturity

| Boundary | Planned disposition |
| --- | --- |
| M0 | Port and qualify the owned reference, package its immutable artifacts, and prove the new direct no-listener capture recipe. No Studio execution claim. |
| M1 | Real Studio vertical slice using public Maestro and separate lifecycle/hardware Argus sources. Studio is mandatory at this checkpoint. |
| M2 | Bounded trace/artifact handling, normalized external import, qualified comparison, frozen rerun and affected Linux regressions. |
| M3a / M3b | Public GPIO then UART need their own reviewed contracts/allowlists; only subsequent M3b user-IP/HAL admission is blocked on the private intake in canonical §14. Both remain NOT_RUN. |
| Windows | Existing obligations remain frozen/NOT_RUN under Studio ADR-0069, including Windows-policy tests. |
| Acceptance | No main integration, publication, user-IP success, or Palladium equivalence follows from this plan. |

The finite reference contract, fields and limits are defined only in [§5–10](design_draft.md#5-canonical-model-and-closed-profile-contract). Exact executable resources, independent trust and regression selection are fixed by [reference-xdl.md](contracts/reference-xdl.md), [trust-record.md](contracts/trust-record.md) and [linux-regression-selection.md](contracts/linux-regression-selection.md). Execution is opt-in through host enrollment of the independently selected clean build. The UI has no general build server, arbitrary path/command input, or authority to replace the enrolled reference with an unrelated executable. Core XDL, Maestro and X-COM semantics remain unchanged; APB observations are not native X-COM messages.

## Baseline and evidence classification

The selected platform candidate is `7e6f91e385f836f0f0e944b8c830aee930f5c771`; Studio is `00569aaef5bf5a52de5199cd6ffa947656af7989`. [baseline-inventory.json](baseline-inventory.json) and [sources.md](sources.md) preserve their roles and source witnesses. Platform024 and Studio002 are additive; existing platform022/023 and Studio001 retain their identities and statuses.

Standalone reference source `70ca4217a417bd67c3a6d84a8010319c40812266` has the retained run `20261127T041658Z-e10d1bc8`: six RTL scenarios and two Robot integration cases passed. Its ten runner checks and four static XDL validations are separate evidence with explicitly incomplete supplemental invocation metadata. That run neither used Studio/public Maestro nor exercised the new direct capture protocol. It satisfies **none** of the new candidate's acceptance cases by inheritance. The evidence packet at `da919e73a9f5e87201cfa568461cbc78cfb9121e` preserves that historical scope.

REF-002 architectural allocations remain with their existing owners. Normative source text is unavailable; feature applicability is `needs_clarification` and satisfaction is not claimed, as documented in [canonical §13](design_draft.md#ref-002-disposition).
