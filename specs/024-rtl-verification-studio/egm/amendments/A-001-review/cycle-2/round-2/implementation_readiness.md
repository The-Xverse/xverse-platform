# A-001 cycle 2 round 2 — Implementation Readiness (Goldfish)

**Mode:** REVIEW. **Target:** frozen `reviews/A-001/cycle-2/round-2/target/` (A-001.md successor 6, A-001-evidence.json, contracts/runtime-and-evidence.md "Closed child environment (amendment A-001)", verification-receipt.md, rtl-source-identity.md, implementation-files.json, design_draft.md SHA-256 `e048f362…797e` (matches the amendment's statement), process.py, permissions.py). **Read-only context:** platform-024 `examples/rtl-cosim/m55-apb3/` (run.py, tests/test_direct_capture.py, reference-provenance.json) and studio-002 provider/tests. **Rule applied:** Zero-Decision Rule from implementation-readiness-standard.md.

## Verified (no finding)

These names, literals and paths match the sources:
- `REQUIRED_CASE_IDS["direct-capture"]` holds the seven `DirectCaptureTests` names. `DIRECT_REGRESSION_CASES` holds 8 names, so adding 7 gives the stated 15. `check_unittest_result` compares sorted names, so the check is order-insensitive as stated.
- `DIRECT_ENVIRONMENT` and `{**os.environ, **DIRECT_ENVIRONMENT}` are at run.py:407 and :1352.
- `terminate_for` is a closure in `run_direct_case`. It keeps the first recorded failure through `result.fail`, so recording `RTL_INSTALLATION_CHANGED` before calling `terminate_for("result-invalid")` gives that failure code and `stop_reason == "result-invalid"`.
- These exist with the stated meaning: `result.stop_reason`, `result.cleanup`, `result.inspections`, module-level `own_children()`, `summary()` emitting `"environmentAdditions"`, and `identity["runId"]` from `derive_identities`.
- The limitation text to replace is `BUILD_LIMITATIONS[2]`. The new text is 1024 characters or fewer.
- `package` writes `output.with_name(output.name + ".trust-candidate.json")`, which is `bundles/m0-final.trust-candidate.json`. `package` refuses a missing output parent, so the `mkdir -p` step is needed.
- `parse_args` requires `--build-dir build/rtl-verification`, and the CLI options match. The verification receipt path `build/rtl-verification/evidence/<qid>/verification-receipt.json` matches `main()`.
- Studio functions:
  - `create_child_env_directory(cpu_anchor, cpu_directory)` and `closed_child_environment(child_env, trace_mode, run_id, nonce)` exist as `NotImplementedError` gates.
  - The `except NotImplementedError: _fail("RTL_ARTIFACT_UNAVAILABLE", "CHILD_ENVIRONMENT_PENDING_A001")` handler is at execution.py:570–575.
  - The cpu-prepare construction `FixedProcessInstallation(..., tuple(sorted(dict(environment).items())), ...)` exists.
  - `FixedProcessInstallation.environment` and `installation_digest` match target process.py.
- The provenance rule holds: only `run.py` and the test file differ in the fixture between the current `successorRevision` c28d9b3 and HEAD apart from the provenance file. `validate_provenance` requires the origin to be a distinct ancestor of the containing commit, and the code/provenance split satisfies this.
- `generatedOutputGlobs` covers `build/rtl-verification/**` (and so `child-env`), the platform `evidence/**`, and the Studio `002-hardware-verification/**`.

## Findings

### C2R2-I-01 — Major — Re-verification step 1 refuses on the current worktree, and step 3 recreates the cause
- **Location:** A-001.md "Re-verification and retained evidence", Platform steps 1 and 3; "The final exact-candidate verification (STV-T010/RV-T006) reruns both."
- **Evidence:**
  - `qualify` builds a strict `Measurement`, which calls `require_clean_source` (run.py:722–728, :963). That function refuses any git-ignored entry under the fixture: "Ignored files inside the fixture could be build/test inputs".
  - The platform-024 worktree has such an entry now. `git status --ignored` shows `!! examples/rtl-cosim/m55-apb3/tests/__pycache__/`, which holds `test_*.cpython-313-pytest-8.4.2.pyc` files from earlier pytest runs.
  - Step 3 (`.venv/bin/python -m pytest -q -p no:cacheprovider …`) writes those caches again. `-p no:cacheprovider` does not disable bytecode or assertion-rewrite caches, and the environment file does not set `PYTHONDONTWRITEBYTECODE`.
  - A-001's "clean tree" is git-clean, which does not cover ignored entries.
- **Effect:** As written, step 1 fails on the first attempt. Any later rerun of steps 1–3 also fails at step 1 because step 3 recreated the caches. The implementer has to decide whether and how to remove caches, and whether to record that in evidence.
- **Recommendation:**
  - Add a precondition before step 1: `git status --porcelain --ignored=matching -- examples/rtl-cosim/m55-apb3` prints nothing; remove `examples/rtl-cosim/m55-apb3/tests/__pycache__` if present.
  - Run step 3 with `PYTHONDONTWRITEBYTECODE=1` (export it after sourcing the environment file).
  - State the same for the STV-T010/RV-T006 rerun.

### C2R2-I-02 — Major — Retained-evidence transformation and layout are not deterministic
- **Location:** A-001.md "Re-verification and retained evidence" (platform list, prefix list, `summary.json`); Studio paragraph.
- **Evidence:**
  1. **Prefix order is unspecified for nested prefixes.** Per env.sh:
     - `<VSDX>` (`…/virtual-silicon-dx-20261127`) contains the platform root (`$PLATFORM_WT`), `$RENODE_ROOT`, `$RVI_ROOT` and the env file's `TMPDIR` (`$VSDX_ROOT/scratch/tmp`).
     - The platform root contains the build directory.
     - Applied in listed order, `<REPO>` consumes the build directory, so `<BUILD>` never matches. Applied with `<VSDX>` first, `<REPO>`, `<RENODE_ROOT>` and `<RVI_ROOT>` never match.
     - The existing `QualificationCommands.portable` sorts by prefix length (longest first), but A-001 does not say to do so.
  2. **"The system temporary directory" is ambiguous.** It could mean `/tmp`, `tempfile.gettempdir()`, or the env file's `TMPDIR` (which is under `<VSDX>`).
  3. **Retained filenames collide or are unnamed.**
     - The two native cases' `harness-observations.json` (source `build/rtl-verification/evidence/<qid>/direct/<case>/harness-observations.json`) cannot share one flat name, and no retained layout is given.
     - "The qualification command logs" does not say whether the `supplementary/` (direct-regression) logs are included alongside `commands/`.
     - The captured stdout/stderr of the three top-level commands and "the pytest output" have no filenames.
  4. **`summary.json` is underspecified.**
     - The shape of `"files"` (object keyed by retained path, or list of `{path, originalSha256, retainedSha256}`) and the digest spelling (`sha256:` prefix or not) are unspecified.
     - Whether argv retains `<RENODE_ROOT>` or the prior evidence's `${RENODE_ROOT}` is unspecified.
     - The three digests' basis is unstated: file bytes or `object_digest` (they coincide only for canonical files).
  5. **"The trust candidate's existing portable projection" points at no code.** It is a hand-made file in the prior evidence directory (`rv-t004-m0-native-qualification/trust-candidate-projection.json`, with `notice`, `fullCandidate{path,sizeBytes,sha256}`, `renode.files` omitted). A-001 does not name that file as the template or give the new filename.
  6. **The Studio evidence has no filenames, format or commit step.** "Retain argv, exit status, the Studio commit and the output in `…/stv-t004/`" names no files or JSON shape, and the Studio side has no evidence commit step (the platform has a four-step sequence).
- **Effect:** Two implementers produce different retained bytes and SHA-256 values, and a reviewer cannot check conformance to "replace these host prefixes literally".
- **Recommendation:**
  - State the replacement order: longest prefix first.
  - Name the temporary directory as an exact value.
  - Give the retained tree explicitly, for example `harness-observations/<case>.json`, `logs/commands/*.log`, `logs/supplementary/*.log`, `logs/{qualify,package,pytest}.{stdout,stderr}.log` and `trust-candidate-projection.json` in the prior file's shape.
  - Give `"files"` as a literal schema.
  - Give the same for Studio (for example `stv-t004/summary.json` with `{schemaVersion, studioCommit, platformProvenanceCommit, commands[{argv,cwdRole,exitStatus}], files}`) plus a Studio evidence-commit step.

### C2R2-I-03 — Major — Studio test changes leave existing gate tests, fixtures and new test names to the implementer
- **Location:** A-001.md, STV-T004 items 2, 3, 4 and 5.
- **Evidence:**
  - **Item 5 targets assertions that do not exist.** It says to "replace the interim assertions that expected `CHILD_ENVIRONMENT_PENDING_A001`", but neither test file contains that literal.
  - **Three existing gate tests have no stated disposition:**
    - `test_child_environment_is_gated_pending_a001` (owner test file, line 261) asserts `NotImplementedError` and will fail once the functions are implemented. No deletion is stated.
    - `test_pending_a001_cpu_prepare_refuses_before_any_launch` (line 443) monkeypatches `subprocess.Popen` to raise and expects `RTL_ARTIFACT_UNAVAILABLE`. With a working environment it would launch real Renode, so "native outcomes" for a test that forbids launch is undefined: delete it, convert it, or re-assert something else.
    - The skipped placeholder `test_closed_child_environment_matches_the_amendment_table` (line 268) has a different name from item 3's `test_child_environment_table`. Rename or delete plus add is not stated.
  - **Item 2 refers to a test that does not exist.** It says "no test replaces `closed_child_environment` except the refusal test below", but no listed test needs to replace `closed_child_environment`: `test_child_env_precondition_failure_launches_nothing` tampers the directory.
  - **Item 2 does not cover the `create_child_env_directory` stub.** Both `fake_child` fixtures also stub `create_child_env_directory` to return an uncreated `directory / "child-env"`. If only the `closed_child_environment` stub is removed, the new `verify_child_env_directory` refuses every fake-child run.
  - **Item 4's new tests are unnamed.** The relation to the existing parametrized `test_native_direct_renode_run_retains_actual_two_phase_capture` (extend it, or add new tests) is not stated. "Every listed test" therefore cannot be checked by name.
- **Recommendation:** Give an explicit Studio test roster delta:
  - Delete `test_child_environment_is_gated_pending_a001`.
  - Replace `test_pending_a001_cpu_prepare_refuses_before_any_launch` with `test_child_env_precondition_failure_launches_nothing`, or state its new assertions.
  - Rename the placeholder to `test_child_environment_table`.
  - Remove both stubs (`create_child_env_directory` and `closed_child_environment`) from both `fake_child` fixtures.
  - Name the item-4 tests, or state that they extend the existing parametrized native test.
  - Correct or drop the "except the refusal test below" clause.

### C2R2-I-04 — Major — The Studio live-child inspection rule may not be satisfiable and leaves mechanism and boundary to the implementer
- **Location:** A-001.md STV-T004 item 4. The contract "Studio" paragraph defers proof to these tests.
- **Evidence:**
  - **The window may be too short for 10 samples.** The prior native harness run's own files (`build/rtl-verification/evidence/20261127T094550Z-d28b30ac/direct/poll-and-irq/`) have mtimes `ready.json` 09:46:48.941, `capture.json` 49.182 and `stop.json` 49.197, so the ready→stop window was about 256 ms. Studio polls markers every 10 ms (`MARKER_POLL_SECONDS = 0.01`) and publishes stop right after a valid capture, so its window is likely similar. "At most every 50 ms and at least 10 times" needs at least 450 ms at the stated maximum interval. In about 256 ms, the implementer must choose a much faster rate, and each sample (environ read, `fd` readlinks, children check) must fit in roughly 20 ms. No measurement supports this, and the amendment gives no rule for a window that ends before 10 samples.
  - **The children check mechanism is open.** It could be a scan of all `/proc/*/stat` or `/proc/<pid>/task/*/children`. A full scan makes "any unreadable `/proc` file during the window fails the test" flaky, because unrelated processes exit between listing and read.
  - **The stop boundary races.** The test can observe `stop.json` after the child has begun exiting. An exited child reads an empty `environ`, so the sample fails "equals the table", or `/proc/<pid>` disappears and the sample counts as "unreadable".
  - **The child's `run.resc` path is not given.** The test needs it to identify the child; it is under the provider's staging root (`staging_root/<runId>/<cpu unit>/run.resc`), not `runs.directory(runId)`.
- **Recommendation:**
  - Start the window at child discovery (first `/proc` sighting after launch) instead of `ready.json`, or require a minimum sample count justified by a measurement.
  - Fix the interval, for example 10 ms.
  - Define the children check as `/proc/<pid>/task/*/children` being empty.
  - Scope "unreadable" to the child's own `/proc/<pid>/{environ,fd,task}`.
  - Define the end rule: check `stop.json` before and after each sample, and discard a sample if the stop marker exists after it.
  - Say how the test obtains the staging `run.resc` path.

### C2R2-I-05 — Nit — `qualify` does not print a `qualificationId` line
- **Location:** Platform step 1, "it prints qualificationId `<qid>`".
- **Evidence:** `qualify` prints `Verification receipt: <build>/evidence/<qid>/verification-receipt.json`, `verificationReceiptDigest: …`, `qualify: PASS (…)` and `Evidence: …/result.json`. There is no `qualificationId` line.
- **Recommendation:** Say to take `<qid>` from the `Verification receipt:` path.

### C2R2-I-06 — Nit — Inconsistent path notation in the witness tests
- **Location:** A-001.md, harness witness tests.
- **Evidence:** "`<child-env>/<runId>` absent afterwards" conflicts with the contract, which defines `<child-env>` as `<build-dir>/child-env/<runId>`.
- **Recommendation:** Use `<build-dir>/child-env/<runId>`.

### C2R2-I-07 — Nit — The runId is not deterministic before the test calls `run_case`
- **Location:** A-001.md, regression-test setup.
- **Evidence:** "use the case's deterministic `identity["runId"]`" does not fit the code: `_NativeCases.run_case` derives identity inside the helper from a random `context.fresh_nonce()`. `test_child_environment_refuses_preexisting_child_env` must know the runId before the call.
- **Recommendation:** State: take `nonce = context.fresh_nonce()`, compute `runner.derive_identities(context.inputs, context.qualification_id, case_id, nonce)`, create the directory, then call `run_case` with the same nonce. Name the case ID used by the seven tests.

### C2R2-I-08 — Nit — Retained record content is not given as literals
- **Location:** A-001.md and the contract "Retained record".
- **Evidence:** The `perRun` list for `none` is not given as a literal. The contract makes mode a per-run value, which implies `["HOME","TMPDIR","XVERSE_TRACE_MODE"]`. It is also unspecified whether, on refusal paths, `names` and `perRun` come from the mode's table or from the overridden dict.
- **Recommendation:** Give the full `none` record literal, and state that the record is derived from the mode's table on every path.

### C2R2-I-09 — Nit — Environ comparison edge cases are unspecified
- **Location:** Contract "Harness witness".
- **Evidence:** The rule does not say how to classify an `environ` entry without `=`, or whether to compare bytes or decoded strings (and with which decoding).
- **Recommendation:** Compare as bytes against `name.encode() + b"=" + value.encode()`, and classify any entry without `=` as `mismatched`.

### C2R2-I-10 — Nit — The directory-rule checklist and check order are scattered
- **Location:** Contract "`<child-env>` directory", `verify_closed_child_environment` and `verify_child_env_directory`.
- **Evidence:**
  - The checked rules are spread across sentences: real directory via `lstat`, owner equals euid, mode exactly 0700 (stated as a check only for the parent, but Studio's 0755 test needs it for `<child-env>`), `<child-env>` holding exactly `{home, tmp}`, and `home`/`tmp` empty.
  - The expected `RTL_INSTALLATION_CHANGED` outcome of `test_child_environment_refuses_wrong_home` depends on equality being checked before directory rules, which is not stated.
- **Recommendation:** Give one ordered checklist for both validators.

### C2R2-I-11 — Nit — Studio failure mapping and reason strings for `<child-env>` failures
- **Location:** STV-T004 item 1.
- **Evidence:**
  - In `_prepare_cpu`, `create_child_env_directory` runs inside `with create_directory(...)`, whose `except SafeIOError` maps to `RTL_SOURCE_CHANGED`. If the new function uses `managed_io` helpers that raise `SafeIOError`, the code is wrong.
  - The `_fail` reason detail strings that replace `CHILD_ENVIRONMENT_PENDING_A001` are unnamed.
- **Recommendation:** State that both Studio functions raise `RunFailure("RTL_ARTIFACT_UNAVAILABLE", "<named reason>")` themselves and never let `SafeIOError` or `OSError` escape. Name the reason strings.

### C2R2-I-12 — Nit — `test_child_env_precondition_failure_launches_nothing` is under-specified
- **Location:** STV-T004 item 3.
- **Evidence:**
  - "an extra file, or with mode 0755" does not say whether one test covers both (parametrized) or covers either.
  - The tampering point is not stated. The existing `test_generated_script_change_before_launch_refuses_acquisition` wraps `RenodeRun._start_cpu`, which is a usable pattern.
  - The expected report, facts and cleanup fields are not stated.
- **Recommendation:** Parametrize over both cases, name the injection pattern, and list the report assertions (for example those of the removed gate test).

### C2R2-I-13 — Nit — The provenance regeneration sentence omits two fields
- **Location:** A-001.md `reference-provenance.json`.
- **Evidence:** "every entry's source revision names the code commit and the byte hashes … are recomputed" omits that top-level `successorRevision` must also become the code commit and that `sizeBytes` of the two files change. `validate_provenance` requires `item["sourceRevision"] == successorRevision`. The contract implies both.
- **Recommendation:** Add both explicitly.

### C2R2-I-14 — Nit — Stand-in settings file is not specified
- **Location:** STV-T004 item 2.
- **Evidence:** The contract-test fixture returns a mutable `settings` dict that tests change after setup (`FAKE_MODE`, `FAKE_DELAY`, `FAKE_COPY`). A-001 gives no JSON filename, no reader path rule, and no point at which the file is (re)written.
- **Recommendation:** Name the file (for example `<script>.settings.json`). State that the fixture writes it whenever a setting changes, or immediately before dispatch, and that the stand-in reads it relative to `sys.argv[0]`.

### C2R2-I-15 — Nit — Leftover documentation
- **Location:** Contract references to the path count; Studio docstrings.
- **Evidence:**
  - `contracts/rtl-source-identity.md` line 3 still says "the existing 84-path allocation", but A-001 says the literal 84 was replaced. It changed only verification-receipt.md and runtime-and-evidence.md.
  - The Studio execution.py and test-module docstrings, and the `fake_child` docstring, still describe "pending A-001".
- **Recommendation:** Include these text updates in the change list, or say they are deliberately left.

### C2R2-I-16 — Nit — The task-local `summary.json` drops facts the prior summary recorded
- **Location:** `summary.json` shape.
- **Evidence:** The shape drops tool versions, host and timestamps that the prior RV-T004 `summary.json` recorded. Design §11 lists these for the candidate-level manifest. That manifest is a separate record, but a reader may expect parity.
- **Recommendation:** Either add `tools`/`host`/`startedAt`/`finishedAt`, or state that the task-local summary intentionally omits them.

## Counts

Blocker: 0. Major: 4 (C2R2-I-01, C2R2-I-02, C2R2-I-03, C2R2-I-04). Nit: 12 (C2R2-I-05 to C2R2-I-16).
