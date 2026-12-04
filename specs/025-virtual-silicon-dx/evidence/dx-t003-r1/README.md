# DX-T003 successor r1 evidence

**Status:** task-local evidence for the successor candidate below. No acceptance case is closed and
no user acceptance is implied. The successor needs an affected re-review. Product maturity: prototype.
Predecessor evidence: [`../dx-t003/`](../dx-t003/README.md), now superseded. Its step-0 records
(rebase SHAs and the 024 regression re-run) still apply, because r1 changes only DX-T003 files
(`build_hdk.py`, the HDK `README.md` and `test_build_hdk.py`), none of which the 024 selection uses.

Trigger: independent review round 1 (`evidence/reviews/dx-t003-review-round1.md` in the DX working
directory, outside the repository; 0 Blockers, 1 Major, 9 Nits). The orchestrator's decisions are
applied as stated below. Model: Claude Opus 5.5.

## 1. Identity

| Item | Value |
| --- | --- |
| Successor code commit | `b2bc72efc3f56026f7a8cc170ec684308c3a5ce3` (predecessor `49ea21868`; base `67ae3c52b`) |
| Dirty-diff digest | none (clean tracked tree before and after every command) |
| Successor HDK (staging) | `build/virtual-hdk-staging/m55-apb3-reference-hdk-1.0.0/`; `hdkManifestDigest` `sha256:b00db5b2115d50e3bc4ef91822936d17674529599d14fda63efb4dc83c48bad8`; `platformRevision` `b2bc72efc…` |
| Successor trust candidate | `build/virtual-hdk-staging/m55-apb3-reference-hdk-1.0.0.trust-candidate.json`, SHA-256 `476abcbf7c5d5437be2308cfc20daad0ba91c310ba1b29a191b240d50f6ac321` |
| Copies kept here | `hdk/` (byte copies of the manifest and the trust candidate) |
| DX-T003 HDK left in place | `build/virtual-hdk/m55-apb3-reference-hdk-1.0.0/` (`48289c84…`), which DX-T004 is reading. The orchestrator swaps in the staging HDK after DX-T004 finishes. |

The successor HDK differs from the predecessor only in `docs/README.md` (X3-10 wording) and in
`platformRevision`. The model, the platform descriptions, the provenance, the notices and the
header are byte-identical.

## 2. Results

| ID | What | Result |
| --- | --- | --- |
| `t3sw` | T3-1…T3-12, **T3-6b** (new), SW-1…SW-4 on clean `b2bc72efc` | 17 passed, 0 failed, 0 skipped |
| `hdk-build` | builder on clean `b2bc72efc` (`.venv/bin/python -I`), output to staging | exit 0, digest above |
| `boundary-diff` | `git diff --exit-code 67ae3c52b… -- examples/rtl-cosim/m55-apb3 xdl src` | exit 0, empty |
| `probe-x3-04` | `--output` containing the byte 0xff | exit 2, `HDK_USAGE: path-encoding`, nothing written |
| `probe-git-env` | builder run with `GIT_DIR=/nonexistent-git-dir` and `GIT_INDEX_FILE=<empty>` | exit 0, manifest byte-identical to the staging HDK |

Details are in `evidence-manifest.json` (argv, roles, environment additions, timestamps,
timeout/cancel state, exit codes, original and retained log digests), `commands/` (bounded,
sanitized logs) and `tool-identity.json`.

## 3. Disposition of the review findings

| Finding | Severity | Disposition |
| --- | --- | --- |
| X3-01 | Major | **Repaired.** Step 6 reads each roster source once and requires its git blob id to equal `git rev-parse <HEAD>:<path>`, otherwise `HDK_SOURCE_DIRTY` with reason `hdk-source-blob`. Steps 8 and 10 reuse exactly those bytes. Every inherited `GIT_*` variable is removed from git calls. The builder refuses (`HDK_USAGE builder-location`) when it is not at its repository path. New test T3-6b: skip-worktree plus an edit is refused. Probe `probe-git-env`. |
| X3-02 | Nit | **Accepted residual.** A same-uid process creating an empty `--output` directory in the microsecond window before `rename` would have that directory replaced. Single-operator host; no integrity loss. |
| X3-03 | Nit | **Accepted residual, erratum candidate.** Bundle-manifest `schemaVersion`, `contractRef` and `sourceRevision` are not checked. The manifest bytes are authenticated by the trust record at step 3. |
| X3-04 | Nit | **Repaired.** Every path argument must round-trip as UTF-8 (`HDK_USAGE path-encoding`) before anything is written. Probe `probe-x3-04`. |
| X3-05 | Nit | **Repaired.** Every refusal test asserts the exact reason token (`output-exists`, `bundle-member-digest`, `no-single-trusted-build`, `closure-digest`, `hdk-source-directory`, `hdk-source-blob`, `platform.repl`, `notices-section-count`, `model-digest`). |
| X3-06 | Nit | **Repaired.** T3-12 asserts that the SPDX line of `$VERILATOR_SRC/include/verilated.h` equals the section-3 `License:` value. |
| X3-07 | Nit | **Recorded** in `tool-identity.json`: interpreter path forms (both resolve to pyenv 3.13.13, `9907c621…`); host C++ 11.4.0 (`2360901d…`); GTest 1.11.0-3; the reused 024 build directory's revision and artifact digests. Correction found while recording: that directory's `libVtop.so` is the trace-capable RV-T005 r1 model (`af38caea…`, equal to `m2r1-vcd`), not the m0-final model. Its firmware, `rtl_test` and compat source equal the m0-final receipt. This concerns only the step-0 native m55-apb3 regression (`p0`), not the HDK. |
| X3-08 | Nit | **Erratum candidates** for the pending 025 amendment: D1 (`tasks.md` ordered list vs SW-4 vs PA-05 wording); `hdk.md` §6.4 "16 726 B" should read 16 730 B; `hdk.md` §6.2 step 5's `archiveSha256` branch is unreachable, because the trust parse at step 3 already refuses another archive digest with `HDK_TRUST_INVALID`. OI-A, OI-B and OI-E of the predecessor stand. |
| X3-09 | Nit | **Accepted residual.** Builder reads are weaker than Studio's: ancestor symlinks are followed, and world-writable and hard-link refusal apply only to the runtime closure. All inputs are read once into memory and digest-verified; Studio enrollment re-checks the release with its own rules. |
| X3-10 | Nit | **Repaired.** U+FEFF is written as an escape. The HDK README says that the builder and the sample workspace live in the platform repository, not in the release. |

## 4. Deviations

- **DX-T003-D4 (new; for the `hdk.md` §6.2 erratum).** Step 6 is stricter than the contract text,
  using the same code `HDK_SOURCE_DIRTY`. Besides the porcelain check, each roster source's git blob
  id must equal the blob at `platformRevision`. Git runs without inherited `GIT_*` variables. T3-6b
  is a new test ID added under the orchestrator's decision. `contracts/hdk.md` is not in DX-T003's
  file allowlist, so it is not edited here; the orchestrator folds this into the contract as an
  erratum.
- D1, D2 and D3 are unchanged (see the predecessor README); the reviewer found all three acceptable.

## 5. Files

`SHA256SUMS` covers every other file in this directory.
