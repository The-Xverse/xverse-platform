# Round1 implementation readiness — retained findings

Reviewer: `/root/goldfish_r1_readiness`. Native spawn: fork_turns=none.
Disposition: COMPLETE / NOT CLEAN; 1 Blocker, 7 Major, 2 Nit.
Target SHA256: `1b5743dce728a75fc4d35f4cb902d47c9230aa2bd5b2876959f8aca680f1343b`.

This is an author-normalized retention of every finding and the completion attestation returned by the native reviewer, not a verbatim transcript. No severity or finding was removed. Full native output was received before successor repair. The reviewer did not read author responses or later revisions, change files, run tests, or access history/personal context.

## G1-I-001 — Blocker — Exit classification and completion unavailable

Private _process is sole return-code source. Normal quit can trigger failed cleanup through public observe. Choose supported contract and exact capture/observe/stop ordering; do not leave architecture to STV-T004.

## G1-I-002 — Major — Outer lock defeats cancellation

Specify context lock scope and overlapping stop supervisor, cancellation before startup finishes, bounded version-conflict handling. Existing Autoverse worker has separate supervisor for this reason.

## G1-I-003 — Major — No independent trust anchor

Self-consistent bundle source/build/verification claims cannot independently admit successor ELF/native binaries. Define host-owned exact trust record, launcher binding, clean-source policy, runtime closure and forged self-consistent rejection.

## G1-I-004 — Major — Executable XDL graph unspecified

Profile constants do not define full executable graph. Current three compiled bindings require prepare/start/ready each. Supply exact resources or finite grammar, substitutions, units/targets/actions/observers/flows and mapper with added-semantics refusal.

## G1-I-005 — Major — Closed result and event shapes incomplete

Missing provider/version/build/tool/clocks. Capture wrapper members, admitted reason codes and annotation payload unclear. Publish complete canonical shapes and retained source origins.

## G1-I-006 — Major — Outcome and configuration cardinality disagree

External outcome conflates firmware/test axes. Global functionalConfigDigest includes caseId/IRQ but report permits32cases and renamed mappings. Restrict to one canonical case/two phases or move identity per case, and test negative semantics.

## G1-I-007 — Major — Native trace control/status undesigned

Parameterless Init has no enable/path/close/status protocol. Specify trusted config, exact signal set, origin/reset/MMIO cycle counts, hard prewrite cap, closure/status and trace-failure/HAL independence.

## G1-I-008 — Major — Linux regression node selection not enumerated

Listed whole files contain Windows-policy tests prohibited by ADR0069. Enumerate exact allowed node selectors and exclusions after source inspection; do not rely on host skip behavior.

## G1-I-009 — Nit — Output root mismatch

Runner default build/m55-apb3 conflicts with build/rtl-verification allowlist. Pass explicit --build-dir in all documented recipes or deliberately change default.

## G1-I-010 — Nit — Source IDs and role conflict

Use one bounded source ID construction and role enum throughout.

## Required reads and completion attestation

Reviewer fully read its official upstream persona and applicable feature/readiness standard; all frozen design, runtime contract, profile/capture schemas, implementation allowlist, source catalog, baseline inventory and target manifest. Truncated reads were completed. All seven target manifest file hashes matched. Both baseline HEADs were checked: SDK7e6f91e385f836f0f0e944b8c830aee930f5c771, Studio00569aaef5bf5a52de5199cd6ffa947656af7989. Selected public SDK/Studio source and reference fixture source were inspected; relevant production source areas were unchanged. The M3 target input gap and planned M0 direct-capture qualification were not themselves treated as M0–M2 design defects.
