# Comprehension Goldfish — A-001, cycle 2, round 3

Mode: REVIEW. Persona: `agents/comprehension.md`. Standard: `feature-spec-standard.md`.
Read scope: `egm/amendments/A-001.md` (whole), `egm/amendments/A-001-evidence.json` (whole), and in `contracts/runtime-and-evidence.md` the subsection "Closed child environment (amendment A-001)" (lines 71-102) and the tool-closure sentence "Limit (amendment A-001)" (line 33). Nothing else was read.

## What this proposes

A-001 replaces the inherited host environment of the direct Renode apphost child with a closed, fully enumerated one: four entries in mode `none` (`DOTNET_EnableDiagnostics=0`, private `HOME`, private `TMPDIR`, `XVERSE_TRACE_MODE`), six in `vcd`. Both of these launchers use it: the platform native harness (`run_direct_case`, task RV-T004, `xverse-platform`) and the Studio `renode.verilator` provider (task STV-T004, `xverse-studio`). The harness creates a run-private `<child-env>` directory, validates the dict before `Popen`, reads `/proc/<pid>/environ` once after launch as a witness, stops the run as `result-invalid` on a mismatch or read error, removes `<child-env>` once the child is known gone, and retains a `childEnvironment` record in place of `environmentAdditions`. Studio creates `<child-env>` in `cpu-prepare` and re-checks it in `cpu-start`. Studio drops its "pending A-001" gate and skips and adds live-child `/proc` inspection to a native test. Re-verification: a platform `qualify`/`package`/pytest run on a new provenance commit, retained under a new evidence directory that supersedes the old one. Then a four-file Studio pytest run on a Studio implementation commit, retained under the Studio evidence path. The contract text is already edited. The code changes wait until the reviews converge.

## How the existing system works, per this document

The harness used to launch Renode with `{**os.environ, DOTNET_EnableDiagnostics: "0"}`. The contract listed only trace "additions" on top of an unspecified base, which review finding M0-R1-01 flagged. Measurement E1 shows the .NET diagnostics listener appears unless the switch is set. E2 and E3 (a self-quitting probe, not the normative recipe) show that Renode needs a writable `HOME` and, without a private `TMPDIR`, extracts and loads a native library under the shared `/tmp`. Studio already has STV-T004 files containing stubs (`create_child_env_directory`, `closed_child_environment`). The stubs are gated by `A001_PENDING`/`CHILD_ENVIRONMENT_PENDING_A001`, and native tests skip with "pending A-001". The harness has existing roster tests (`DirectCaptureTests`, bound into the receipt) and regression tests (`DirectRecipeRegressionTests`, checked against `DIRECT_REGRESSION_CASES`, which by arithmetic currently holds 8 names).

Overall, I could paraphrase every section. I could answer what changes, why, what stays the same, which task and repository owns each file, and which commands re-verify it. One gap still needs guessing: what the retained `summary.json` fields contain.

## Findings

### C2R3-C-01 — Major — retained `summary.json` fields and retained-file sources are not fully defined
- **Location:** A-001.md, "Re-verification and retained evidence", the platform retention paragraph (line 59) and the Studio paragraph (line 61).
- **Evidence:** `summary.json` has `"verificationReceiptDigest": "..."`, `"buildReceiptDigest": "..."` and `"bundleManifestDigest": "..."`. The document never says which algorithm these use, whether they cover the original or the prefix-replaced bytes, or whether they are an existing contract-defined digest (such as a canonical receipt digest). It also never names the source path of `build-receipt.json`, `bundle-manifest.json`, the two `cases/*/harness-observations.json` files or `trust-candidate-projection.json`. That last file is specified only as "the same projection format as the superseded directory", so the reader has to open that historical directory to find its format. The Studio `summary.json` is "the same shape ... without the qualification fields", but "qualification fields" is not listed. It could mean only `qualificationId`, or `qualificationId` plus the three digests.
- **Why it matters:** this bundle is the acceptance evidence for RV-T004 and STV-T004. Two implementers, or an implementer and a later reviewer, could build different but equally reasonable `summary.json` files from this text. Earlier rounds (C-02, I-02) addressed names and order but not these values.
- **Recommendation:** for each of the three digest fields, give the definition or a link to the contract that defines it, and say whether it covers the original or the retained bytes. Add a source column: retained path ← original path under `build/rtl-verification/...`. List the exact keys of the Studio `summary.json`.

### C2R3-C-02 — Nit — `<child-env>/<runId>` notation in the post-launch witness tests
- **Location:** A-001.md line 37.
- **Evidence:** the contract uses `<child-env>` to mean the run directory itself (`<build-dir>/child-env/<runId>`), and lines 33-36 write `<build-dir>/child-env/<runId>`. Line 37 instead writes "`<child-env>/<runId>` absent afterwards". Read literally, that is `<build-dir>/child-env/<runId>/<runId>`.
- **Recommendation:** write `<build-dir>/child-env/<runId>` (or `<child-env>`) there.

### C2R3-C-03 — Nit — repository prefix rule not followed under the Studio heading
- **Location:** A-001.md line 3 (rule), lines 44-48 and 50.
- **Evidence:** line 3 says paths "are in `xverse-platform` unless prefixed `xverse-studio:`". Only the heading carries the prefix. The paths below it (`services/studio-api/...`, `tests/contract/...`, `tests/integration/...`) are unprefixed, so the literal rule assigns them to the platform repository. The context resolves this, but the stated rule contradicts it.
- **Recommendation:** state that the rule also covers paths under a prefixed heading, or prefix each path.

### C2R3-C-04 — Nit — the environment file's `TMPDIR` and the identity of `$PLATFORM_WT` are assumed
- **Location:** A-001.md line 12 (Terms), line 54, line 59 and line 61.
- **Evidence:** the prefix replacement uses "the environment file's `$TMPDIR` → `<TMP>`". The Terms entry lists only `RENODE_ROOT`, `RVI_ROOT`, `PLATFORM_WT`, `STUDIO_WT` and "pinned tool paths" as exports, not `TMPDIR`, and nothing says what to do if `TMPDIR` is unset. The Studio step sets `RTL_BUNDLE=$PLATFORM_WT/build/...`, but the platform step says only "from the platform repository root". Nothing states that this root is `$PLATFORM_WT` checked out at the provenance commit. The phrase "longest first" is given as a rationale for a fixed order. It is unclear whether it is the rule or only a description of it.
- **Recommendation:** add `TMPDIR` to the Terms exports, or define the unset case. State that the platform root is `$PLATFORM_WT` and the Studio root is `$STUDIO_WT`. Say which governs if the fixed order and "longest first" ever disagree.

### C2R3-C-05 — Nit — Studio stand-in "mode" and JSON file are undefined
- **Location:** A-001.md lines 45-46.
- **Evidence:** "the stand-in reads its mode from a JSON file written next to the stand-in executable" and "reads its delay from that JSON file". The terms "stand-in" and its "mode" are not defined, and "mode" could be confused with trace mode or file mode `0700`. The file name, keys and writer are not given. The reason for the change (the closed environment removes the channel the stand-in used for its configuration) is only implied by "Compatibility impact".
- **Recommendation:** add one sentence. Say what the stand-in is, that the closed environment can no longer carry its configuration, and give the JSON file name and keys (`mode`, `delay`).

### C2R3-C-06 — Nit — unlinked project references
- **Location:** A-001.md title ("successor 7"), line 3 ("allowlist", "84 paths", "this successor's commit"), line 17 (M0-R1-01), line 63 (STV-T010/RV-T006), line 67 ("operator-selected trust record for M1"), line 77 ("Windows hold", "M2/M3 gates").
- **Evidence:** none of these is defined or linked within the read scope. RV-T004 and STV-T004 are tied to `design_draft.md` §11, but STV-T010 and RV-T006 are not. The trigger finding M0-R1-01 has no path. The commit that carries the applied contract text has no SHA. None of this blocks understanding of the change itself.
- **Recommendation:** add paths for M0-R1-01 and the allowlist. Point STV-T010/RV-T006 to `design_draft.md` §11. Name the contract-edit commit, or say it is identified in `status.md`.

### C2R3-C-07 — Nit — "Roster tests" is defined but used only implicitly
- **Location:** A-001.md line 10, lines 30 and 33.
- **Evidence:** the term is defined, but the text never says that `test_positive_two_phase_and_stop` and `test_negative_two_phase_and_stop` (line 33) are roster tests whose names stay in `REQUIRED_CASE_IDS`. The figure of 15 names implies 8 existing regression cases without stating it.
- **Recommendation:** say "the two roster tests ..." on line 33 and "8 existing + 7 new = 15" on line 30.

### C2R3-C-08 — Nit — cross-section "above" in the contract's cleanup rule
- **Location:** `runtime-and-evidence.md` line 92 ("records the `TMPDIR` observation above").
- **Evidence:** the observation is defined in the tool-closure sentence on line 33, a different section, and in the `tmpFiles`/`extractedLibraryMatchesMeasured` fields of "Retained record" below. "Above" makes the reader search for it.
- **Recommendation:** write "the `tmpFiles` and `extractedLibraryMatchesMeasured` observation (see Retained record and the tool-closure Limit)".

## Counts

Blocker: 0. Major: 1. Nit: 7.
