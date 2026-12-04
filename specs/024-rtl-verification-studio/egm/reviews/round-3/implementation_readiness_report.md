# Round3 implementation readiness — COMPLETE / NOT READY

Reviewer: /root/goldfish_r3_readiness, fresh native fork_turns=none. Findings:0 Blocker,3 Major,0 Nit. Author-normalized retention of every finding and completion attestation; not a verbatim transcript.

## G3-I-001 — Major — unresolved Argus correlation

The exact annotation recipe sets correlation_id=runId but event IDs are hw-event-N; no event is named runId. Actual Argus causation.py3–5,60–80 treats correlationId and causationId as accepted event references. writer.py176–186 adds ARGUS2-REASON-UNRESOLVED-CAUSATION for an unresolved reference;283–289 finalizes incomplete. open_run creates no runId event. Maestro evidence.py30–50 correctly references its actual initial event.

Following the recipe would make otherwise successful hardware evidence incomplete, blocking M1 acceptance and qualified M2 comparisons. Set correlation_id=None (run/plan remain in envelope/extensions), or define a real first-event identity and ordering. Add an exact public writer/finalize/read assertion for complete evidence and no unresolved correlation; no Argus source change needed.

## G3-I-002 — Major — enrollment-to-blueprint data path unspecified

Canonical enrollment authority and UI selection require the admitted ELF/model/receipt tuple. Six-resource templates require those independently admitted substitutions. Proposed descriptor contains no inventory, endpoint list contains no pre-run enrollment projection, and selected Studio examples.py270–304 is static with no installation/store argument. Projects.create312–324 reads those static examples; Catalog._builtins/register expose declarations, not verified host enrollment.

Specify one closed bounded projection, such as hardwareVerification.enrolledBuilds, and how the panel retrieves it before running. Define tuple-consistent repeated-leaf edits, inspectable no-enrollment blueprint, pre-run receipt/provenance inspection, exact existing/new editing API and write boundaries. No arbitrary catalog registration can confer enrollment. Test mixed tuple, stale/no enrollment and successful first-project authoring with actual admitted identities.

## G3-I-003 — Major — external import storage/responses lack closed shapes

Runtime166–170 specifies request but outlines only names such as original sizes, digests, status for persistence/response/list. Missing exact storage version, size names, UTC representation, list/detail/POST fields, status vocabulary, expected outcome/case assessment placement and immutable-original versus current projection on retry. Strict generated API/TS contract cannot be produced without new API/schema choices.

Define closed storage record, detail/POST view and list page/item, exact hashes/sizes/IDs/timestamps/status codes, current availability/integrity, derived oracle results, idempotent retry after mutation, bounds and invalid-record/missing/changed-file behavior. Use existing models/exchange/API/client/test allocations. Verify later mutation and identical retry change current projection only, never original identity/report or a cached false-valid response.

## Completion and isolation

All19 requiredFullReads plus persona, implementation standard and target manifest read fully; truncated ranges completed. All25 file hashes/sizes checked at start and completion, zero mismatches. TargetSHA79942eee2e2998376e65dd3ce897d34d061813d7312c9c5857af88cda85b155a. SDK/Studio HEADs match7e6f91e385f836f0f0e944b8c830aee930f5c771 and00569aaef5bf5a52de5199cd6ffa947656af7989; key source witnesses match selected Git blobs. Reference inspected at70ca421 while checkout head is documented successor da919e7. Public Maestro/Argus, Studio blueprint/catalog/project/control, fixture/native interfaces inspected. No writes/builds/tests/native/browser/collaboration-status/history/memory/otherreports/latercanonical reads. M0 native qualification and gatedM3 are legitimate future gates, not findings by themselves.
