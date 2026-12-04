# DX-T003 successor r3 evidence

**Status:** task-local evidence for the successor candidate below. No acceptance case is closed and
no user acceptance is implied. The candidate needs an affected re-review limited to step 6 and the
records. Product maturity: prototype.

**Predecessors:** [`../dx-t003/`](../dx-t003/README.md) (step 0 and the first HDK),
[`../dx-t003-r1/`](../dx-t003-r1/README.md) and [`../dx-t003-r2/`](../dx-t003-r2/README.md). All
are superseded but remain evidence for exactly what they name. The step-0 records still apply,
because r1–r3 change only DX-T003 files that the 024 selection does not use.

**Trigger:** affected re-review round 3 (`evidence/reviews/dx-t003-review-round3.md` in the DX working
directory, outside the repository; 0 Blockers, 1 Major, 2 Nits). The orchestrator's decision was to
apply the stronger fix and close X3R3-01, X3R3-02 and X3R3-03 together.

**Model:** Claude Opus 5.5.

**Placeholder:** `${SCRATCH}` means `${VSDX_ROOT}/scratch/dx-t003`. All other `${…}` placeholders are
`${VSDX_ROOT}/env.sh` variables.

## 1. Identity

| Item | Value |
| --- | --- |
| Successor r3 code commit | `3057ef029b6f957c5c1a0db180cb1305d4b2a71f` (predecessors `49ea21868`, `b2bc72efc`, `e5e6d5ca0`; base `67ae3c52b`) |
| Dirty-diff digest | none. The tracked tree was clean before and after every command. No replace ref, temporary worktree, temporary repository or temporary git HOME was left behind. |
| Successor HDK (staging) | `build/virtual-hdk-staging/m55-apb3-reference-hdk-1.0.0/`; `hdkManifestDigest` `sha256:08262d0a74e3036cb10501e27951c8428895ea797b9bc471bc3ad1d9835f8eb6`; `platformRevision` `3057ef029…`. It replaces the r2 staging output. |
| Successor trust candidate | `build/virtual-hdk-staging/m55-apb3-reference-hdk-1.0.0.trust-candidate.json`, SHA-256 `5dfc09496fb1f95e39dda341648342b0bc67a119573306fd8b26a75a4f41b2da` |
| Copies kept here | `hdk/` (byte copies of the manifest and the trust candidate) |
| HDK in use by DX-T004 (untouched) | `build/virtual-hdk/m55-apb3-reference-hdk-1.0.0/` (`48289c84…`). The orchestrator swaps in the staging HDK after DX-T004. |

Compared with the HDK in use, the r3 HDK differs only in `docs/README.md` (the r1 wording) and
`platformRevision`. All other roster files are byte-identical.

## 2. Results

| ID | What | Result |
| --- | --- | --- |
| `t3sw` | T3-1…T3-12, T3-6b, **T3-6c** (3 variants), T3-6d (2 variants), **T3-6e**, SW-1…SW-4 on clean `3057ef029` | 23 passed, 0 failed, 0 skipped |
| `hdk-build` | builder on clean `3057ef029` (`.venv/bin/python -I`), output to staging | exit 0, digest above |
| `boundary-diff` | `git diff --exit-code 67ae3c52b… -- examples/rtl-cosim/m55-apb3 xdl src` | exit 0, empty |

Details are in `evidence-manifest.json` and `commands/`. `tool-identity.json` is carried over (same tools).

## 3. What changed in step 6

1. **Isolated git.** Inherited `GIT_*` variables and `XDG_CONFIG_HOME` are removed. `HOME` is an empty
   temporary directory, removed after the build. Git runs with `GIT_CONFIG_NOSYSTEM=1`,
   `GIT_CONFIG_GLOBAL=/dev/null`, `GIT_NO_REPLACE_OBJECTS=1`, `--no-replace-objects` and
   `-c core.useReplaceRefs=false`. Repository-level config cannot be excluded, so git's object
   resolution is not trusted.
2. **Self-verified objects.** `HEAD^{commit}` is resolved once to `platformRevision`. The raw commit,
   every tree down to and below `examples/rtl-cosim/virtual-hdk/m55-apb3`, and every blob are read
   with `git cat-file --batch`. Each object's SHA-1 (`<type> <len>\0<content>`) is recomputed in
   Python and must equal the requested id. Trees are parsed in Python. Links and gitlinks in the tree
   refuse.
3. **Every tracked file is hashed.** Each tracked file in the directory is read raw from the
   working tree, with no git filters. This covers the builder, the sample workspace and the sources.
   Links and other file types refuse. Each file must equal its verified blob. Missing files refuse,
   and so do untracked files that are not ignored.
4. **Published bytes.** The published roster sources are the verified blob bytes.
5. **Kept checks.** The porcelain check and the index-flag check remain.

| Refusal (`HDK_SOURCE_DIRTY`) | Cause |
| --- | --- |
| `hdk-source-directory` | porcelain not empty (modified, staged or untracked) |
| `hdk-source-object-hash` / `hdk-source-object-missing` / `hdk-source-tree` | an object fails self-verification |
| `hdk-source-unexpected-type` | link, gitlink or other file type |
| `hdk-source-missing` / `hdk-source-untracked` / `hdk-source-blob` | the working tree does not hold exactly the verified files |
| `hdk-source-index-flags` | a skip-worktree or assume-unchanged flag |

## 4. Disposition of the round-3 findings

| Finding | Severity | Disposition and test |
| --- | --- | --- |
| X3R3-01 | Major | **Repaired.** Points 1 and 2 above. T3-6c variant `replace-ref-global-config`: `HOME/.gitconfig` sets `core.useReplaceRefs=true` and a replace ref forges HEAD's tree, so plain git reports an empty status. The builder refuses with `hdk-source-directory`. Variant `replace-ref-repository-config`: the same with the key in repository config; also `hdk-source-directory`. |
| X3R3-02 | Nit | **Repaired** (beyond a recorded residual). T3-6c variant `forged-loose-object`: a forged loose tree object stored under the committed tree's name, so plain git reports an empty status. The builder refuses with `hdk-source-object-hash`. |
| X3R3-03 | Nit | **Repaired.** Every tracked file is hashed, the builder included. T3-6e: a same-size edit of `build_hdk.py` with the mtime restored, hidden by `core.trustctime=false` and `core.checkStat=minimal` (plain git reports an empty status), refuses with `hdk-source-blob`. |

**Test isolation.** The T3-6c variants and T3-6e run in a throw-away repository that `git init`
creates under `tmp_path`. It borrows this repository's objects read-only through
`objects/info/alternates`. Its replace refs, config and forged objects are written only inside it,
and it is deleted afterwards. T3-6, 6b, 6d and 10 keep the D2 temporary worktree.

Studio counterpart: `f0239565` (DX-T003 entry of `specs/003-virtual-silicon-dx/traceability.json` only).

## 5. Recorded residuals (also in DX-T003-D4, `sources.md` §1)

- The `git` binary is taken from `PATH`. A substituted git could lie, like a substituted interpreter.
  Under `env.sh` it resolves to `/usr/bin/git` 2.34.1, as recorded.
- A `.git` file can redirect to another repository. The published bytes then equal that repository's
  self-verified commit, which `platformRevision` names.
- Files hidden by repository-level ignore rules (`.git/info/exclude`, `core.excludesFile` in
  repository config) are not inspected. Only tracked files are shipped. Run the builder with
  `python3 -I`, as the tests do, so that no file in its directory can shadow a standard-library
  module.
- An operator who deliberately subverts their own repository or toolchain beyond these checks.

## 6. Deviations

- **DX-T003-D4** (erratum candidate for `contracts/hdk.md` §6.1–§6.2; full text in `sources.md` §1).
  It now also covers the isolated git configuration, the self-verified object chain, hashing of every
  tracked file and the added test T3-6e. `contracts/hdk.md` is not in DX-T003's file allowlist and
  is not edited.
- D1, D2 and D3 are unchanged.

## 7. Files

`SHA256SUMS` covers every other file in this directory.
