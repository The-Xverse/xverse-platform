# Comprehension Goldfish — A-001 cycle 2 round 4

Mode: REVIEW. Target: `target/specs/024-rtl-verification-studio/egm/amendments/A-001.md` (frozen). Read alongside it, as the target points to them: `A-001-evidence.json`; finding M0-R1-01 in `evidence/reviews/m0-review-round1.md`; in `contracts/runtime-and-evidence.md`, the "Closed child environment (amendment A-001)" subsection and the tool-closure sentence that contains "Limit (amendment A-001)"; and `design_draft.md` §11 (the STV-T004 and STV-T006 rows plus the surrounding task text) and §12.

## What this proposes

A-001 replaces the environment of the Renode apphost child. Today that child inherits the host environment plus one added variable. After A-001 it gets a fixed, complete set of environment variables (the "closed" environment): four in trace mode `none` and six in `vcd`. The set includes a private, run-specific `HOME` and `TMPDIR` under a mode-0700 `<child-env>` directory. Two launchers must use it: the platform's native harness (`run_direct_case` in `run.py`) and Studio's `renode.verilator` provider.

On the platform side (task RV-T004), the harness:

- builds the environment and validates it before launch;
- after launch, reads `/proc/<pid>/environ` once and records a witness value (`matched`, `mismatched` or `unread`);
- stops the run with owner intent `result-invalid` if that check fails;
- records the sizes and hashes of the `TMPDIR` files without gating on them;
- removes `<child-env>`;
- renames the observation key `environmentAdditions` to `childEnvironment`.

Two roster tests get extra assertions, and eight new regression tests are added. The work lands as three ordered commits (code, provenance, evidence). The platform is then re-qualified and re-packaged as `m0-final`, and the earlier evidence is marked superseded.

On the Studio side (task STV-T004), Studio creates and re-checks the directory, builds the same table, and removes an "interim A-001 gate". Studio adds two contract tests and one live `/proc` inspection in its native integration test. Studio test-writing details and evidence formats are deferred to `design_draft.md` §11 and §12.

## How the existing system works, per this document

The M0 native harness launches Renode with `{**os.environ, "DOTNET_EnableDiagnostics": "0"}`. That variable suppresses a .NET diagnostics listener socket (E1), but no reviewed contract names it. Review finding M0-R1-01 flagged this inherited and unbound environment as a Major defect.

The reviewed contract's M2 trace clause allowed only trace "additions" on an unspecified base environment. Measurements E2 and E3 show that Renode needs a writable `HOME`. Without a private `TMPDIR`, Renode extracts and loads a native library under the shared `/tmp`, and that file persists after exit.

Studio launches through the SDK's `FixedProcessInstallation`, which takes the environment as an explicit tuple and includes it in a per-run digest (launchDigest). Studio already contains `create_child_env_directory` and `closed_child_environment`, behind an interim gate.

RV-T004 was previously qualified; that evidence sits at commit `d05ef0fc2`.

## Findings

### C2R4-C-01 — Major — the Studio re-verification set cannot be identified

- **Location:** A-001 "Re-verification and retained evidence", last paragraph ("Studio's native verification (STV-T004 item 3 and the STV-T006 native evidence test) …"); STV-T004 item 4; `design_draft.md` §11 STV-T006 row and §12.
- **Evidence:**
  - The platform re-verification is exact: three commands, a precondition and the expected exit statuses. The Studio re-verification names only "STV-T004 item 3 and the STV-T006 native evidence test".
  - The STV-T006 native evidence test is not identified by file or test name anywhere I am allowed to read. The STV-T004 obligation list names three files and states they are "all allowlisted for STV-T004". The §11 STV-T006 row says only "Public writer/reader/reducer/API tests pass, including real captures from STV-T004". Item 4 says this evidence test may be adjusted under STV-T006's done condition, but never says where it is.
  - The paragraph also does not say whether these are part of the Studio re-verification:
    - the two new contract tests (item 2);
    - the adjusted existing Studio tests and fixtures (item 4);
    - the rest of the STV-T004 suite.
  - §12's general rule ("selected existing tests named in `sources.md` plus the new files in the allowlist") covers everything. That does not tell a reader which subset A-001 requires as its own re-verification, or which tests go into the Studio §12 manifest at `xverse-studio:evidence/studio/002-hardware-verification/`.
  - No Studio command, working directory or precondition is given. One example is how the `m0-final` package and trust candidate from the platform build directory reach Studio's enrollment.
- **Recommendation:**
  - Name the STV-T006 evidence test by file and test ID, and state its repository and allowlist status.
  - Add one sentence listing the Studio tests whose passing re-verifies A-001: items 2, 3 and 4 plus any named suite. Alternatively, state explicitly that the full STV-T004/STV-T006 done-condition set is re-run.
  - State how the `m0-final` package and trust candidate are supplied to the Studio run, or point to the §11 or STV-T002 step that does it.

### C2R4-C-02 — Major — "interim A-001 gate" and the current implementation state are undefined, and §11 contradicts them

- **Location:** STV-T004 items 1 and 4 ("removing the interim A-001 gate", "written against the interim gate"); "Compatibility impact" ("Studio tests stop relying on the interim gate"); `design_draft.md` §11 ("All tasks currently remain unstarted and every new case remains NOT_RUN").
- **Evidence:**
  - The main Studio behavior change is the removal of the interim gate, but A-001 never says:
    - what the gate is: a refusal, a feature flag or a fixture stand-in;
    - where it is in the code;
    - what it does today: whether Studio launches are refused, or launched with some other environment.
  - A-001 also calls `create_child_env_directory` and `closed_child_environment` "existing", and treats RV-T004 as already qualified (it supersedes `d05ef0fc2` and re-runs qualification). So both RV-T004 and part of STV-T004 have apparently been implemented.
  - The governing §11, whose hash A-001 pins as unchanged, says all tasks are unstarted.
  - A fresh reader cannot tell what Studio does today. So they cannot tell what "removing the gate" changes, or which tests count as "written against the interim gate" and therefore need adjusting.
- **Recommendation:**
  - Add a short "Current state" paragraph covering:
    - RV-T004 status, with the evidence commit;
    - which Studio functions exist and in which commit;
    - what the interim gate does and where it is, by function or reason code;
    - which existing Studio tests depend on the gate.
  - Note that §11's "unstarted" sentence is historical, or explain why it does not apply.

### C2R4-C-03 — Major — no statement on whether xverse-studio's platform pin changes

- **Location:** "Implementation", "RV-T004 — provenance and commits", "STV-T004", "Unchanged", "Compatibility impact"; `design_draft.md` §11 file-boundary paragraph ("update the existing pyproject/lock/compatibility/PLATFORM_REVISION together only when the successor SDK includes the profile/fixture required by Studio").
- **Evidence:**
  - A-001 changes the platform fixture `run.py`. It creates new code and provenance commits, and Studio's native tests consume the resulting `m0-final` package.
  - The contract says the environment names are "bound by the fixture source inventory and Studio implementationDigest".
  - "No platform `src/` change" suggests the SDK is unchanged. But §11 ties Studio's pyproject, lock, compatibility and `PLATFORM_REVISION` update to whether the SDK includes the fixture Studio requires.
  - A-001 does not say whether `xverse-studio` must move its recorded platform revision to the provenance commit, keep it as is, or record the new revision only in evidence.
  - The reader has to guess a cross-repository change. That falls under "who implements what in which repository", and it affects what the Studio evidence binds.
- **Recommendation:** Add one sentence stating whether STV-T004 updates Studio's pinned platform revision, lock or compatibility files to the provenance commit. If not, state which platform SHA the Studio evidence records and why the pin stays.

### C2R4-C-04 — Nit — harness test API names used without introduction

- **Location:** RV-T004 test bullets: `runner.own_children()`, `result.inspections`, `result.failure`, `result.cleanup`, `result.stop_reason`.
- **Evidence:** `runner` is not defined: it could be a fixture, a module or a class instance. The `result` attributes are only implicitly existing `DirectCaseResult` fields.
- **Recommendation:** Add a parenthetical: "existing `DirectCaseResult` fields; `runner` is the test's existing … object".

### C2R4-C-05 — Nit — setup ownership in the refusal tests is ambiguous

- **Location:** RV-T004 test bullets ("Setup: … (created by the contract rule if absent)"; `test_child_environment_refuses_wrong_home`).
- **Evidence:**
  - It is unclear whether the test or the harness creates `<build-dir>/child-env`.
  - For `wrong_home`, it is unstated who creates and removes the "separate empty mode-0700 directory".
  - It is also unstated that the validator's tuple-equality check (`RTL_INSTALLATION_CHANGED`) wins over the directory-rule check. Because the separate directory meets the directory rules, the stated code still follows, but the reader has to work that out.
- **Recommendation:** State "the test creates … and removes it afterwards". Optionally state the validator's check order.

### C2R4-C-06 — Nit — Studio test wording "an extra file, or with mode 0755" is ambiguous

- **Location:** STV-T004 item 2.
- **Evidence:** It is unclear whether one test must cover both conditions or whether either one is enough.
- **Recommendation:** Change "or" to "and, separately," if both are required.

### C2R4-C-07 — Nit — the interpreter and venv prerequisite are not stated

- **Location:** Re-verification steps 1–3.
- **Evidence:** Steps 1 and 2 use `python3`; step 3 uses `.venv/bin/python`. The existence and provenance of `$PLATFORM_WT/.venv` are assumed but not stated, and neither is why the interpreters differ.
- **Recommendation:** State that the venv is the platform's existing pinned environment, and say whether `qualify` and `package` must also run under it.

### C2R4-C-08 — Nit — the source path of the retained `harness-observations.json` files is missing

- **Location:** "Re-verification and retained evidence", first paragraph.
- **Evidence:** "both native cases' `harness-observations.json`" does not say where under `build/rtl-verification` these files are produced, so the copy step relies on assumed layout knowledge.
- **Recommendation:** Give the build-relative source path, or state that `qualify` reports it.

### C2R4-C-09 — Nit — where the record lives for a refused launch is unclear

- **Location:** RV-T004 item 3; contract "Harness order and refusal" and "Retained record".
- **Evidence:** The contract says a refused launch returns "without writing `harness-observations.json`", yet the "Retained record" says the lists describe the table "also for a refused launch". A reader has to infer that the refused-launch record exists only in `result.summary()`, not in a retained file.
- **Recommendation:** Add "(available in the result summary only)" to the refused-launch case.

### C2R4-C-10 — Nit — terms used without definition or link

- **Location:** "Compatibility impact" ("operator-selected trust record for M1"); "Unchanged" ("the formal single-apphost ownership rule"); "Alternatives" (`HostExecutionPermit`).
- **Evidence:** None of these is defined in A-001. The reader cannot tell whether the "trust record" is the `m0-final.trust-candidate.json` written in step 2 or a separate Studio enrollment record.
- **Recommendation:** Add a short link or gloss for each, for example "the trust record the operator selects at STV-T002 enrollment from `m0-final.trust-candidate.json`".

### C2R4-C-11 — Nit — "successor" is overloaded

- **Location:**
  - Title and Status ("successor 8", "this successor's commit");
  - Scope ("Successors 1–7");
  - Provenance ("its successor revision names the code commit").
- **Evidence:** In the same document, "successor" means both a revision of the amendment and a revision of `reference-provenance.json`. The governing workflow also uses "successor candidate" for a repaired software candidate.
- **Recommendation:** Use "A-001 revision 8" for the document, and keep "successor" for provenance and candidates.

### C2R4-C-12 — Nit — a host-specific absolute path in the normative text

- **Location:** "Terms", "Environment file".
- **Evidence:** The path names a specific mount and user directory. §11 says "Do not commit … absolute host installation paths". A reader cannot tell whether this path is normative or illustrative, or whether the evidence manifest's host-prefix transformation applies to it.
- **Recommendation:** Describe the file by its role, for example "the qualifying host's environment file (exports …)", and keep the concrete path out of the committed text.

### C2R4-C-13 — Nit — the disposition section cannot be read on its own

- **Location:** "Disposition of cycle-2 round-3 findings".
- **Evidence:** It lists terse IDs and phrases ("unnamed walk details", "stand-in settings") that refer to reports a fresh reader is told not to need. The section is not required to understand the change, but parts of it, such as "stand-in settings", hint at Studio specifics that are not explained elsewhere (compare C-02).
- **Recommendation:** Either point to the retained reports under `A-001-review/` for each item, or label the section as history that is not normative.

## Counts

- Blocker: 0
- Major: 3 (C2R4-C-01, C2R4-C-02, C2R4-C-03)
- Nit: 10 (C2R4-C-04 … C2R4-C-13)
