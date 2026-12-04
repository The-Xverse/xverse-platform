# Comprehension Goldfish report — A-001, cycle 2, round 2

Mode: REVIEW. Persona: `egm-comprehension` (naive reader). Standard: feature-spec-standard.
Scope read: `target/specs/024-rtl-verification-studio/egm/amendments/A-001.md` (frozen), `A-001-evidence.json`, and in `contracts/runtime-and-evidence.md` only the subsection "Closed child environment (amendment A-001)" (lines 71-102) and the tool-closure sentence containing "Limit (amendment A-001)" (line 33). Nothing else was read.

## What this proposes

Amendment A-001 stops the Renode child process from inheriting the host environment. Two launchers are covered: the platform's M0 native harness (`run_direct_case` in `examples/rtl-cosim/m55-apb3/run.py`) and the Studio `renode.verilator` provider, which launches through `FixedProcessInstallation`. Both give the child a complete replacement environment with exactly four entries in mode `none`: `DOTNET_EnableDiagnostics=0`, a private `HOME` and a private `TMPDIR` under a run-specific mode-0700 `<child-env>` directory, and `XVERSE_TRACE_MODE`. Mode `vcd` (M2) adds a run ID and a nonce, for six entries. The harness validates the dict before `Popen`. After launch it reads `/proc/<pid>/environ` once as a witness. On a mismatch or unreadable witness while the child is running, it stops the child with `result-invalid`/`RTL_INSTALLATION_CHANGED`. It then removes `<child-env>` and replaces the observation key `environmentAdditions` with `childEnvironment`. Studio creates `<child-env>` in `cpu-prepare` and re-checks it in `cpu-start`. Studio's native tests then inspect the live child's environment, sockets and children. The contract text is already edited. The code changes (platform RV-T004 and Studio STV-T004) start only after review convergence. They are followed by a three-commit platform sequence (code, provenance, evidence), a platform re-qualification, and a Studio test run, each with retained evidence.

## How the existing system works, per this document

Today the harness launches Renode with the inherited host environment plus `DOTNET_EnableDiagnostics=0`. The contract lists only trace "additions" on an unspecified base. That was review finding M0-R1-01. Measurement E1 shows that without the switch the .NET apphost opens a Unix diagnostics listener. E2/E3, a self-quitting probe rather than the normative recipe, show that Renode needs a writable `HOME`. They also show that without a private `TMPDIR`, Renode extracts and loads a native library under the shared `/tmp`. Studio already has STV-T004 files that contain a stub gate (`CHILD_ENVIRONMENT_PENDING_A001`), with interim assertions and "pending A-001" skips. Earlier M0 native qualification evidence exists at commit d05ef0fc2.

Paraphrase check: I could paraphrase every section, so no section is a Blocker. The *why* (listener plus shared-`/tmp` writes), the *what* (exact table and harness/Studio rules), and the *who/where* (RV-T004 in `xverse-platform`, STV-T004 in `xverse-studio`) are each recoverable. The gaps below concern what stays unchanged, Studio-side sequencing, and how retained evidence is reproduced.

## Findings

### C2R2-C-01 — Major — "Unchanged" contradicts the changes the amendment makes
- **Location:** A-001.md line 75 ("Unchanged"). Related: lines 21, 65, 70; contract line 33 ("Limit (amendment A-001)") and contract line 102 ("adds no receipt, manifest, schema or HTTP field").
- **Evidence:** "Unchanged" lists "limits" and "receipt/manifest/HTTP schemas", but the amendment changes things in both areas:
  - It records a new limit: the extracted runtime library is not pinned (Risks line 70; contract line 33, labelled "Limit (amendment A-001)").
  - It renames a retained observation key, `environmentAdditions` → `childEnvironment` (line 65), with a new record structure (contract "Retained record").
  - It rewrites wording in `contracts/verification-receipt.md` (line 21).
  
  The reader cannot tell which "limits" list is meant to stay unchanged. They also cannot tell whether the `harness-observations.json` structure counts as a "schema", and so whether the new limit and key must be added to a spec-level limits list or schema somewhere else.
- **Recommendation:** Name exactly what "limits" and "schemas" refer to, for example "the spec's §N resource limits" and "receipt/manifest/HTTP JSON schemas; `harness-observations.json` is not schema-governed". Alternatively, list the new tool-closure limit and the observation-key change under "Change" and remove them from the implied "Unchanged" set.

### C2R2-C-02 — Major — Studio commit and evidence sequence is unspecified, unlike the platform's
- **Location:** A-001.md lines 43-48 (STV-T004) and line 59 (Studio re-verification).
- **Evidence:** The platform side defines a code commit, a provenance commit and an evidence commit, plus a `SUPERSEDED.md` for prior evidence (lines 41, 57). The Studio side says only "after the STV-T004 implementation commit" and "Retain argv, exit status, the Studio commit and the output in `evidence/studio/002-hardware-verification/stv-t004/`". The reader must guess:
  - whether the Studio evidence goes in a separate later commit. It must, because it records "the Studio commit", but this is not stated.
  - whether that commit may contain only evidence files.
  - which evidence file names and structure to use (no `summary.json` equivalent is given).
  - what happens to earlier evidence already in `stv-t004/`. STV-T004 already produced files and interim assertions, but no Studio supersession marker is specified.
- **Recommendation:** Add a "Commit sequence (STV-T004)" paragraph that mirrors the platform's. It should cover the implementation commit, the evidence-only commit and its glob, the retained file names, and either a supersession rule for existing `stv-t004/` evidence or a statement that none exists.

### C2R2-C-03 — Major — Prefix-replacement order is unspecified for nested host paths, so retained bytes and hashes are not reproducible
- **Location:** A-001.md line 57 ("Before retaining, replace these host prefixes literally…"); also line 59 ("with the same prefix replacements").
- **Evidence:** Six prefixes are listed: platform root, build directory, `$RENODE_ROOT`, `$RVI_ROOT`, the toolchain root `<VSDX>` and the system temporary directory. Some of these paths contain others:
  - The build directory `build/rtl-verification` is under the platform root. If `<REPO>` is applied first, `<BUILD>` never matches.
  - The environment file itself lives under `<VSDX>`, which suggests that `RENODE_ROOT`, `RVI_ROOT` and `PLATFORM_WT` may also sit under `<VSDX>`.
  
  The order (as listed, or longest prefix first) is not stated. "The system temporary directory" is also ambiguous: `/tmp`, or `$TMPDIR` of the qualifying shell? Two implementers following the text could produce different retained files and different "retained SHA-256" values in `summary.json`, and a reviewer could not reproduce either.
- **Recommendation:** State the rule explicitly, for example "longest original prefix first; each byte range is replaced at most once". Give the literal source of each value, for example "platform root = `$PLATFORM_WT` resolved; system temp = `/tmp`".

### C2R2-C-04 — Nit — The retained file list contains an unnamed item and paths the reader cannot locate
- **Location:** A-001.md line 57; line 39.
- **Evidence:** "the trust candidate's existing portable projection" does not name a file. Only `m0-final.trust-candidate.json` is named. Two other locations are missing: the source path of "each native case's `harness-observations.json`", and the path of `reference-provenance.json` (line 39 gives only the filename). It is also unclear whether `verificationReceiptDigest`, `buildReceiptDigest` and `bundleManifestDigest` are SHA-256 hashes of the original bytes, of the retained bytes, or values copied from inside the receipts.
- **Recommendation:** Give each retained file's source path and retained name. State what each `*Digest` key hashes.

### C2R2-C-05 — Nit — The regression-test setup does not say which case runs or whether real Renode is required
- **Location:** A-001.md lines 34-37.
- **Evidence:** "use the case's deterministic `identity["runId"]`" does not say which direct case (positive or negative) each of the seven tests drives. The post-launch witness tests (`environ_reader` returning "the real bytes") imply a real Renode launch with `RENODE_ROOT`/`RVI_ROOT`, but this prerequisite is not stated.
- **Recommendation:** Name the case each test drives and state that the tests need the environment file and a real Renode.

### C2R2-C-06 — Nit — Content of `childEnvironment` on refusal or mismatch is undefined
- **Location:** A-001.md lines 28 and 35-37; contract "Retained record".
- **Evidence:** `names` is "sorted names", but the source dict is not stated: the built dict, the override's returned dict, or the observed `environ`. This matters for the pre-launch refusal tests, for example when the override adds `PATH`, and for `mismatched` runs. The tests assert only `witness`, so the expected `names`/`perRun` values in these paths are left to guess.
- **Recommendation:** State that `names`/`perRun` describe the dict that was validated or launched, or the expected table, in every outcome.

### C2R2-C-07 — Nit — Undefined project terms in the active scope
- **Location:** A-001.md lines 1, 3, 12, 29, 44, 47, 65; contract lines 89 and 98.
- **Evidence:** The following are used without definition or link:
  - "successor 6"
  - "the reviewed 84 paths" / "allowlist"
  - "identical content" (how identity is established, for example by a hash)
  - `PLATFORM_WT`/`STUDIO_WT` (and whether "platform repository root" equals `$PLATFORM_WT`)
  - "build-limitation text"
  - "the A-001 gate"
  - "operator-selected trust record for M1"
  - `ready.json`/"stop marker"
  - `cpu_anchor`, "CPU staging directory", "unknown-release fencing", "reverse cleanup"
  - which `trace_mode`/`run_id`/`nonce` Studio passes in mode `none`
  
  Most of these can be inferred from context or likely live in referenced contracts, but a fresh reader cannot confirm that.
- **Recommendation:** Add one-line definitions to "Terms", or a section or file reference for each.

### C2R2-C-08 — Nit — Non-convergence outcome and sampling-window edge case are not stated
- **Location:** A-001.md line 3; line 47.
- **Evidence:** Cycle 2 is capped at five rounds, but the document does not say what happens if it does not converge. In the Studio native test, "at most every 50 ms and at least 10 times" needs a ready-to-stop window of about 450 ms or more. The document does not say whether a shorter window fails the test or is extended.
- **Recommendation:** State the non-convergence outcome and the rule for a short window.

## Counts

- Blocker: 0
- Major: 3 (C2R2-C-01, C2R2-C-02, C2R2-C-03)
- Nit: 5 (C2R2-C-04 … C2R2-C-08)
