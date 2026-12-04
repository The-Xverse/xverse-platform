# Addendum 1 to rv-t004-m0-final-qualification (2026-11-28)

Corrects statements in `candidate-evidence-manifest.json` without changing any retained bytes or hashes:
- The A-001 errata E-1 (coarse clock by id 5) and E-2 (bounded wait for the published environment area) now exist in `egm/amendments/A-001.md` and are folded into `contracts/runtime-and-evidence.md`; the manifest's "Needs an A-001 erratum" note is resolved.
- The post-implementation review report location is `specs/024-rtl-verification-studio/evidence/reviews/a001-impl-review-round1.md`.
- The recorded pytest command of record is the A-001 command without `-rs` (the earlier `-rs` invocation was diagnostic and is not the evidence run).
