# Goldfish round1 — comprehension

Native fresh-context reviewer: `/root/goldfish_r1_comprehension`; fork_turns=`none`.
Target SHA-256: `1b5743dce728a75fc4d35f4cb902d47c9230aa2bd5b2876959f8aca680f1343b`.
Status: completed; persona and entire target read; no other project/history/memory files read; no writes or runtime tests.

## What this proposes

This design proposes a Linux firmware-and-RTL verification lane inside the existing X-Verse Studio application. Studio will use canonical XDL and explicitly enrolled reference artifacts to start one owned Renode process through public Maestro APIs, execute Cortex-M55 firmware against an actual Verilator model, and retain separate lifecycle and hardware evidence. M0 qualifies and packages the existing reference fixture; M1 delivers the working Studio flow, including successful and deliberately disconnected-IRQ cases; M2 adds bounded traces, external evidence import, comparison, and rerun. M3 admits the user's own IP and HAL only after the missing target facts and artifacts have been supplied.

## How the existing system works, per this document

The selected Studio baseline already supports installed providers, backend-owned tasks, XDL authoring, preflight, run control, and evidence presentation; the selected SDK supplies public Maestro execution and recovery APIs. Maestro owns process lifecycle evidence, while hardware observations will require a separate provider-owned Argus source. A standalone reference has already built and tested the firmware and RTL, including normal and disconnected interrupts, but that execution did not use Studio, public Maestro, or its illustrative XDL. The proposed direct Renode capture protocol remains unverified, and Windows work remains frozen.

## G1-C-001 — Major — capture addresses and full observation signature

§7 instructs reads of four mailbox values plus pending (five values); §8 requires seven including ipResult and ipStatus. The mailbox word mapping and register offsets are not supplied. Add the seven-field normative address/width/meaning table, require every field in both snapshots, and verify against source in M0.

## G1-C-002 — Major — ambiguous functional comparison mapping

§10 uses result while §8 distinguishes mailboxResult from ipResult; the negative case differs (1 versus0x23456789). The case outcome could mean firmwareVerdict or caseAssessment, and the two-snapshot comparison policy is undefined. Define exact local/external field, outcome axis and snapshot mappings.

## G1-C-003 — Major — nondeterministic comparison status/clock rules

Missing/unknown compatibility is incompatible or indeterminate without a selection rule; AC21 nevertheless requires exact outcomes. Explain precedence for identity mismatch, missing data, coverage/integrity, scalar difference and clock declarations. Distinguish request rejection from retained statuses, and decide whether clocks gate functional comparison.

## G1-C-004 — Major — no observable ready boundary

§7 says ready confirms capture initialization, but the only specified file appears after the completed experiment. Stdout/stderr is unavailable. Add an initialization record/public signal after setup and before RunFor, deadline origin, exact identities, missing/malformed/early-exit outcomes, and reproducible cancel-before/after tests.

## G1-C-005 — Nit — unnamed helper dependency

Define IntegrationLibrary's origin and role and identify the helper repository to which the supplied commit belongs; link its manifest/source.

## Reviewer completion

Reviewer verified the exact target hash and fully read the official comprehension persona and target. No missing required reads. Totals:0 Blocker,4 Major,1 Nit. This report is an author-normalized substantive retention of all findings and completion, not a verbatim transcript. It is a design audit, not runtime acceptance.
