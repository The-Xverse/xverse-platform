# DX-T003 successor r2 evidence

**Status:** task-local evidence for the successor candidate below. No acceptance case is closed and
no user acceptance is implied. The candidate needs an affected re-review, limited to step 6 and the
records. Product maturity: prototype.

**Predecessors:** [`../dx-t003/`](../dx-t003/README.md) (step 0 and the first HDK) and
[`../dx-t003-r1/`](../dx-t003-r1/README.md) (round-1 repairs). Both are superseded but remain
evidence for exactly what they name. The step-0 records (rebase SHAs, 024 regression re-run) still
apply, because r1 and r2 change only DX-T003 files that the 024 selection does not use.

**Trigger:** the affected re-review round 2 (`evidence/reviews/dx-t003-review-round2.md` in the DX
working directory, outside the repository; 0 Blockers, 1 Major, 3 Nits), with the orchestrator's
decisions applied.

**Model:** Claude Opus 5.5.

**Placeholder:** `${SCRATCH}` means `${VSDX_ROOT}/scratch/dx-t003`, the scratch directory of the
evidence recorder. It has the same meaning in `dx-t003/` and `dx-t003-r1/`. All other `${…}`
placeholders are the variables exported by `${VSDX_ROOT}/env.sh`.

## 1. Identity

| Item | Value |
| --- | --- |
| Successor r2 code commit | `e5e6d5ca0f3c94ea6ad949c4e313f17adfc3075e` (predecessors `49ea21868`, `b2bc72efc`; base `67ae3c52b`) |
| Dirty-diff digest | none (clean tracked tree before and after every command; no replace ref or temporary worktree left behind) |
| Successor HDK (staging) | `build/virtual-hdk-staging/m55-apb3-reference-hdk-1.0.0/`, `hdkManifestDigest` `sha256:567af6f969fbecac58207b18ee6faec4498715c67a83a61c9f01c3d38a9e5261`, `platformRevision` `e5e6d5ca0…`. It replaced the r1 staging output. |
| Successor trust candidate | `build/virtual-hdk-staging/m55-apb3-reference-hdk-1.0.0.trust-candidate.json`, SHA-256 `b6137b5e806e7af995593c58636bea84eaae81e26216039aa29cf5bf22fdfc3a` |
| Copies kept here | `hdk/` (byte copies of the manifest and the trust candidate) |
| HDK in use by DX-T004 (untouched) | `build/virtual-hdk/m55-apb3-reference-hdk-1.0.0/` (`48289c84…`). The orchestrator swaps in the staging HDK after DX-T004 finishes. |

Compared with the DX-T003 HDK in use, the r2 HDK differs only in `docs/README.md` (the r1 wording)
and `platformRevision`. All other roster files are byte-identical.

## 2. Results

| ID | What | Result |
| --- | --- | --- |
| `t3sw` | T3-1…T3-12, T3-6b, **T3-6c**, **T3-6d** (2 variants), SW-1…SW-4 on clean `e5e6d5ca0` | 20 passed, 0 failed, 0 skipped |
| `hdk-build` | builder on clean `e5e6d5ca0` (`.venv/bin/python -I`), output to staging | exit 0, digest above |
| `boundary-diff` | `git diff --exit-code 67ae3c52b… -- examples/rtl-cosim/m55-apb3 xdl src` | exit 0, empty |

Details are in `evidence-manifest.json` and `commands/` (bounded, sanitized logs). `tool-identity.json`
is carried over unchanged from r1; the same tools were used.

## 3. Disposition of the round-2 findings

| Finding | Severity | Disposition |
| --- | --- | --- |
| X3-R2-01 | Major | **Repaired.** Every builder git call runs with `--no-replace-objects` and `GIT_NO_REPLACE_OBJECTS=1`, set after inherited `GIT_*` variables are stripped. T3-6c forges HEAD's tree with a replace ref (the porcelain check under replacement prints nothing, and `rev-parse HEAD` is unchanged), and the builder refuses with `HDK_SOURCE_DIRTY: hdk-source-directory`. The test replaces only a throw-away commit created inside its temporary worktree and always deletes the ref, because `refs/replace` is shared by every worktree of the repository. |
| X3-R2-02 | Nit | **Repaired.** Step 6 refuses with `HDK_SOURCE_DIRTY: hdk-source-index-flags` when any tracked file under the HDK source directory, the builder included, has a `git ls-files -v` tag other than `H` (that is, skip-worktree `S` or a lowercase assume-unchanged tag). The check runs after the blob check, so T3-6b still exercises `hdk-source-blob`. T3-6d covers two variants: skip-worktree on `build_hdk.py`, and assume-unchanged on `sample-workspace/src/main.c`. |
| X3-R2-03 | Nit | **Records fixed.** The DX-T003-D4 note in `sources.md` §1 now lists the blob binding, the index-flag refusal, `--no-replace-objects`, the `HDK_USAGE builder-location` and `HDK_USAGE path-encoding` refusals, and the added test IDs. `traceability.json` DX-AC02 `caseIds` include T3-6b, T3-6c and T3-6d. The `implementation-files.json` reason for `test_build_hdk.py` names them. The Studio `specs/003-virtual-silicon-dx/traceability.json` DX-T003 status is updated on the Studio DX branch with a commit limited to that file (Studio `3dca0676`). |
| X3-R2-04 | Nit | **Records fixed.** `generatedOutputGlobs` lists `xverse-platform/build/virtual-hdk-staging/**`. `${SCRATCH}` is defined above. |

Round-1 dispositions stand as verified by round 2: X3-04, 05, 06, 07 and 10 are repaired or recorded,
and X3-02, 03, 08 and 09 are accepted residuals or erratum candidates.

## 4. Deviations

- **DX-T003-D4** (erratum candidate for `contracts/hdk.md` §6.1–§6.2; full text in `sources.md` §1):
  - blob binding of the roster sources (`hdk-source-blob`);
  - index-flag refusal (`hdk-source-index-flags`);
  - git without inherited `GIT_*` variables and without replace objects;
  - `HDK_USAGE builder-location` and `HDK_USAGE path-encoding`;
  - added test IDs T3-6b, T3-6c and T3-6d.

  `contracts/hdk.md` is not in DX-T003's file allowlist and is not edited.
- D1, D2 and D3 are unchanged (predecessor README); the reviewer found them acceptable.

## 5. Files

`SHA256SUMS` covers every other file in this directory.
