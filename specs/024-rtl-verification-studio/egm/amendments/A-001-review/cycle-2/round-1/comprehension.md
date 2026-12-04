# Comprehension Goldfish — A-001, cycle 2, round 1

Mode: REVIEW. Target: `target/specs/024-rtl-verification-studio/egm/amendments/A-001.md` (frozen), with the parts it points to in `A-001-evidence.json` and `contracts/runtime-and-evidence.md` ("Closed child environment (amendment A-001)", line 71–102; the "Exception (amendment A-001)" sentence, line 33). Nothing else was read.

## What this proposes

The direct Renode process currently inherits the whole host environment plus `DOTNET_EnableDiagnostics=0`, so nothing records what environment it ran with. The amendment replaces this with a complete, fixed environment: four variables in mode `none` (`DOTNET_EnableDiagnostics=0`, a private `HOME`, a private `TMPDIR`, `XVERSE_TRACE_MODE`) and six in mode `vcd`. The private directories live in a fresh per-run `<child-env>` directory that is checked, then deleted after the run. The platform native harness (`run.py`, task RV-T004) builds and validates this dict, launches with it, reads `/proc/<pid>/environ` once to confirm the child received it, checks that exactly one known library was extracted into `TMPDIR`, and records the result under a new observation key `childEnvironment`. New regression tests cover the refusals and witness failures. Studio (`xverse-studio`, task STV-T004) builds the same tuple for its `FixedProcessInstallation` and proves it with contract and native tests. RV-T004 is then re-qualified and repackaged on a new final successor commit, and the old evidence is marked superseded.

## How the existing system works, per this document

`run_direct_case` in `examples/rtl-cosim/m55-apb3/run.py` launches Renode with `{**os.environ, ...DIRECT_ENVIRONMENT}` and records `environmentAdditions` in `harness-observations.json`. The no-listener property (no .NET diagnostics socket) was shown by measurement E1, but only with the inherited environment. Studio's `renode.verilator` provider launches through the SDK's `FixedProcessInstallation`, whose `installation_digest` (called launchDigest) hashes the environment tuple. Qualification produces a verification receipt and an eight-member package bound to a source-origin commit through `reference-provenance.json`.

My paraphrase matches the document on change, rationale, ownership and the RV-T004 commands. The findings below are the places where I had to guess.

## Findings

### C2R1-C-01 — Major — Closure check and cleanup on the never-launched, early-exit and witness-kill paths

- **Location:** contract line 33 ("Exception (amendment A-001)"), contract "Harness cleanup" and "Harness order and refusal"; A-001 §Implementation regression tests (lines 36–38).
- **Evidence:** Line 33 says the harness hashes `TMPDIR` "after the child is released" and requires exactly one file with the pinned digest; "any other count or digest fails the case". "Harness cleanup" says this hashing happens "whenever the harness knows the child is no longer running (never launched, observed exited, or killed...)". The document does not say:
  1. Whether the closure check runs on paths where the library can never be present, so the count is 0. These are the pre-launch refusals, a child that exited early, and a child killed at once by the witness `terminate_for("result-invalid")`.
  2. Which reason code a closure-check failure records. The subsection says it "adds ... no reason code", and "Unchanged" freezes the vocabulary, so a reader has no code to use.
  3. Which failure wins when a closure failure and another failure both occur. The tests assert `result.failure == "RTL_INSTALLATION_CHANGED"` (refusals, witness tests), and the witness paragraph says `RTL_READY_MISSING`/`RTL_PROCESS_EXITED_UNEXPECTEDLY` "stands" on early exit. Either can be overwritten by a 0-file closure failure.
  4. "Harness cleanup" removes `<child-env>` for any "never launched" case, without the qualifier "only if this call created it". The refusal paragraph and `test_child_environment_refuses_preexisting_child_env` require the opposite for a pre-existing directory.
  5. What `result.child_environment["tmpFiles"]` contains on pre-launch refusals. The tests read `witness` from this record, but the record's other contents on those paths are not stated.
- **Recommendation:** State which outcomes the closure check applies to (for example, only `matched` witness plus normal release). Name the reason code for a closure failure, or state the existing code it reuses. State the precedence rule. Add "only a `<child-env>` this call created" to the cleanup paragraph. Specify `tmpFiles` on refusal paths (for example, `[]` and no closure evaluation). Consider adding one regression test for a closure-check failure; none of the seven covers it.

### C2R1-C-02 — Major — Retained evidence and `SUPERSEDED.md` have no commit step, and their admission is unclear

- **Location:** A-001 lines 3 ("every file named below is among the reviewed 84 paths"), 12 (Final successor), 40 (Commit sequence), 51 (retained files, `SUPERSEDED.md`), 53 (Studio evidence).
- **Evidence:** The commit sequence ends with "(3) on its clean tree run the commands below". Line 51 then requires new files under `specs/024-rtl-verification-studio/evidence/rv-t004-m0-final-qualification/` and a new `SUPERSEDED.md`. Line 53 requires Studio evidence under `xverse-studio:evidence/...`. The document does not say:
  - which commit adds these files;
  - whether that commit comes after the "final successor" (which is then no longer the tip) or changes what "final successor" refers to;
  - whether these new evidence paths really are among the "reviewed 84 paths" that line 3 claims cover "every file named below";
  - how the Studio evidence is bound to a Studio commit.

  A reader cannot tell where the evidence ends up or which revision it attests.
- **Recommendation:** Add a commit (4) for retained evidence and `SUPERSEDED.md`. State that it records but does not change the qualified tree, and that the receipt binds commit (2). Narrow the allowlist sentence to the source files, or list the evidence paths as admitted. Add the matching Studio step.

### C2R1-C-03 — Major — STV-T004 re-verification is not executable without guessing

- **Location:** A-001 line 53; line 42.
- **Evidence:** RV-T004 gets exact argv, cwd, environment setup and pass criteria. STV-T004 gets only "run its two test files above, natively". The document gives none of the following:
  - the interpreter or test command;
  - the working directory in `xverse-studio`;
  - whether the environment file must be sourced, and which Renode/RVI roots the integration test uses;
  - what "natively" means as a pass criterion (for example, "no case skipped", as RV-T004 step 3 says);
  - which Studio commit is the candidate.

  The document also never says whether STV-T004's three "create files" exist yet, or whether A-001 only adds requirements to a task not yet implemented. This decides whether STV-T004 is "re-verification" or first verification. "Both native cases" (line 42) is not defined.
- **Recommendation:** Give the exact pytest argv, cwd, prerequisites and "no skip" criterion, and name the Studio candidate commit or its rule. State STV-T004's current status. Name the two native cases.

### C2R1-C-04 — Nit — "Successor" means two things

- **Location:** title ("successor 5"), line 3 ("this successor's commit"), line 12 ("Final successor"), line 40.
- **Evidence:** "Successor 5" seems to be the amendment/spec candidate revision. "Final successor" is a later platform commit (2). The relation between them is not stated.
- **Recommendation:** Define "successor N" once, or rename one of the two.

### C2R1-C-05 — Nit — Is `DirectRecipeRegressionTests` new or existing?

- **Location:** line 9 (Terms) vs line 35 ("New `DirectRecipeRegressionTests`") and line 31 ("15 names").
- **Evidence:** Terms define the class as already existing, and 8 names already exist. Line 35 reads as if the class itself is new.
- **Recommendation:** Write "New tests in the existing `DirectRecipeRegressionTests` class".

### C2R1-C-06 — Nit — Retained file list is not fully named

- **Location:** line 51.
- **Evidence:**
  - "the trust-candidate projection" has no filename or source path.
  - "the qualification command logs" are not named.
  - The source location of "each direct case's `harness-observations.json`" is not given.
  - The sanitization map covers `<REPO>`, `<BUILD>` and `<RENODE_ROOT>`, but not `$RVI_ROOT`, which appears in the retained argv arrays.
- **Recommendation:** List the exact source → destination filenames, and add an `<RVI_ROOT>` placeholder or state that it lies under `<REPO>`.

### C2R1-C-07 — Nit — Project terms used without a definition or link

- **Location:** throughout A-001 and the contract subsection.
- **Evidence:** These terms are used but not defined or linked:
  - finding "M0-R1-01" (no link);
  - "allowlist" / "reviewed 84 paths" (no file named);
  - `cpu-prepare` / `cpu-start`, "CPU unit", "unknown-release fencing", "reverse cleanup";
  - "eight-member package", "Windows hold", "operator-selected trust record";
  - RV-T005 and STV-T010/RV-T006;
  - "run ID/nonce grammar" (vcd);
  - "loop29" in the evidence `source` fields.

  Most of these are likely defined in `design_draft.md` or other contracts, but A-001 does not point there for them.
- **Recommendation:** Add a one-line pointer ("other terms: `design_draft.md` §…, `contracts/…`"), and link M0-R1-01 and the allowlist file.

### C2R1-C-08 — Nit — Similar digest names

- **Location:** line 8; contract "Exact environment".
- **Evidence:** The SDK field `installation_digest` is launchDigest, while "installationDigest" is a different, stable provider identity. Both are defined, but the near-identical names invite confusion.
- **Recommendation:** Add "(not installationDigest)" after the launchDigest definition.

### C2R1-C-09 — Nit — Round-4 disposition section is unreadable without the cycle-1 reports

- **Location:** §Disposition of round-4 findings.
- **Evidence:** Entries such as "regression setup wording" and "typo fixed" cannot be checked without the retained reports. The section also does not say where each fix landed (amendment vs contract).
- **Recommendation:** Keep it, but add the location of each fix (section name).

## Counts

- Blocker: 0
- Major: 3 (C2R1-C-01, C2R1-C-02, C2R1-C-03)
- Nit: 6 (C2R1-C-04 … C2R1-C-09)
