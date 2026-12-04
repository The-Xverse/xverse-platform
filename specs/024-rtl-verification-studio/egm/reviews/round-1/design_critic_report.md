# Round1 design critic — retained findings

Reviewer: `/root/goldfish_r1_critic`. Native spawn: fork_turns=none.
Disposition: COMPLETE / NOT CLEAN; 1 Blocker, 4 Major, 1 Nit.
Target SHA256: `1b5743dce728a75fc4d35f4cb902d47c9230aa2bd5b2876959f8aca680f1343b`.

This is an author-normalized retention of every finding and the completion attestation returned by the native reviewer, not a verbatim transcript. No severity or finding was removed. Full native output was received before successor repair. The reviewer did not read author responses or later revisions, change files, run tests, or access history/personal context.

## G1-D-001 — Blocker — Finite process contract exceeds public API

OwnedChild only exposes configure/observe/stop; it has no public return code. PublicExecutionService.observe treats exited as MPX-RUNTIME-EXITED failure. Normal quit races observation. Select supported public facts or explicitly amend the API; define completion ordering and test immediate exit after capture.

## G1-D-002 — Major — Startup/cancel budgets and locking

Per-phase10second budgets do not enforce aggregate startup10seconds. Outer owner lock across synchronous start blocks early SDK stop cancellation. Define aggregate deadline, short lock scope, cooperative wakeup and request-to-release measurement.

## G1-D-003 — Major — External outcome axis ambiguous

Expected IRQ-negative firmwareVerdict is fail while caseAssessment is pass. External outcome has no single counterpart. Use explicit firmwareVerdict, fixed expected oracle and negative comparison coverage.

## G1-D-004 — Major — Persistent128claim limit absent

runtime.py rejects the129th durable claim even after completed runs; recovery preserves claims. Expose remaining capacity, refuse before start and retain cap without unsafe root rotation; test boundary.

## G1-D-005 — Major — Closed result omits provenance and clocks

Required provider/build/tool identity and trace clock origin cannot be expressed by closed HardwareResult or capture. Retain immutable bounded provenance, define clock/tick semantics and test readback without installed tools.

## G1-D-006 — Nit — Source names disagree

Canonical prefixed run IDs can exceed128chars; detailed hash IDs and hardware role differ. Unify hashed lc-/hw- IDs, hardware-verification role and seven exact comparison names.

## Required reads and completion attestation

Reviewer fully read its official upstream persona and applicable feature/readiness standard; all frozen design, runtime contract, profile/capture schemas, implementation allowlist, source catalog, baseline inventory and target manifest. Truncated reads were completed. All seven target manifest file hashes matched. Both baseline HEADs were checked: SDK7e6f91e385f836f0f0e944b8c830aee930f5c771, Studio00569aaef5bf5a52de5199cd6ffa947656af7989. Selected public SDK/Studio source and reference fixture source were inspected; relevant production source areas were unchanged. The M3 target input gap and planned M0 direct-capture qualification were not themselves treated as M0–M2 design defects.
