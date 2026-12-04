# A-001 cycle 2 round 3: implementation readiness (Goldfish)

**Persona:** Implementation Readiness Goldfish (Mode: REVIEW).
**Standard:** implementation-readiness-standard.md (Zero-Decision Rule).
**Target:** frozen `reviews/A-001/cycle-2/round-3/target/` (A-001.md, A-001-evidence.json, contracts, implementation-files.json, design_draft.md, process.py, permissions.py).
**Read-only context:** platform-024 `examples/rtl-cosim/m55-apb3/` (run.py, tests, reference-provenance.json, prior evidence) and studio-002 (renode_verilator provider, managed_io.py, and the four named test files).

## What I checked

- `design_draft.md` SHA-256 matches the stated `e048f362…797e`.
- All named source and test paths are among the 84 allowlisted paths. Both evidence globs exist in `generatedOutputGlobs`.
- Existing names exist as stated:
  - `DIRECT_ENVIRONMENT`, `DirectCaseResult.summary()`, `"environmentAdditions"` and `terminate_for`.
  - The `"result-invalid"` → `RTL_RESULT_INVALID` mapping, with the first-failure-wins rule in `result.fail`.
  - `own_children`, imported in the test file as `runner`.
  - `DirectCaptureTests`, which has 7 tests and equals `REQUIRED_CASE_IDS["direct-capture"]`.
  - `DirectRecipeRegressionTests` and `DIRECT_REGRESSION_CASES`, which has 8 names, so 15 after the change. `check_unittest_result` compares sorted names, so the check is order-insensitive.
  - The `BUILD_LIMITATIONS` string being replaced.
  - Studio: `A001_PENDING`, `CHILD_ENVIRONMENT_PENDING_A001`, both gated functions, the `SafeIOError` → `RTL_SOURCE_CHANGED` mapping in `_prepare_cpu`, `FixedProcessInstallation.environment`, and `launch(env=dict(environment))`.
  - Every Studio test named for deletion, replacement or skip removal.
  - `package` writing `<output>.trust-candidate.json`, and the `--build-dir build/rtl-verification` restriction.
- No reader consumes `environmentAdditions` or the old limitation text, so the compatibility claim holds.
- The harness changes in `run.py`/`test_direct_capture.py` are mostly actionable. The remaining gaps are on the Studio verification side and in the evidence mechanics.

## Findings

### C2R3-I-01 — Blocker — Studio verification command cannot pass: the evidence test reads `$RTL_BUNDLE/../qualification` and pins the old qualification's bytes

- **Location:** A-001.md line 61 (Studio run: `export RTL_BUNDLE=$PLATFORM_WT/build/rtl-verification/bundles/m0-final …`, then the four-file pytest command, "all pass, none skipped"). A-001.md line 48 (the only change listed for `tests/integration/test_hardware_verification_evidence.py`).
- **Evidence:**
  - `xverse-studio:tests/integration/test_hardware_verification_evidence.py:259-285` defines `QUALIFICATION = BUNDLE.parent / "qualification"` and `QUALIFICATION_ID = "20261127T094550Z-d28b30ac"`. It pins `REAL_CAPTURES` to `sha256:72cf5227…` and `sha256:b8df4770…`, and reads `QUALIFICATION/direct/context.json`.
  - Nine call sites use `real_capture(...)` / `qualification_identity(...)`, for example `test_real_native_capture_reduces_to_the_fixed_case_oracle` and the line-972 writer test.
  - Today this works only because `env.sh` points `RTL_BUNDLE` at the staged layout `artifacts/m0-reference-20261127T094550Z-d28b30ac/{bundle,qualification,…}`.
  - With the amendment's export, `BUNDLE.parent / "qualification"` resolves to `$PLATFORM_WT/build/rtl-verification/bundles/qualification`. No step creates that path, because `qualify` writes `build/rtl-verification/evidence/<qid>/direct/…`. These tests would fail with `FileNotFoundError`.
  - If the new qualification were staged there, the pinned hashes and `QUALIFICATION_ID` would still differ, because fresh nonces give new capture bytes.
  - Using the old bytes also conflicts with the "Compatibility impact" statement that earlier receipts "are not used".
- **Decision left to the implementer:** pick one of these:
  - stage a `bundles/qualification` directory (a copy or symlink of which qualification?);
  - point a different variable at the old artifacts;
  - re-pin `REAL_CAPTURES`/`QUALIFICATION_ID` to the new qualification, which is a change to an allowlisted file that A-001 does not list;
  - or change the path derivation.
- **Recommendation:** State the exact staging. For example: after package, `mkdir -p "$VSDX/artifacts/m0-final-<qid>"`, then copy `bundles/m0-final` → `bundle`, `evidence/<qid>` → `qualification` and the trust candidate. Export `RTL_BUNDLE`/`RTL_TRUST_CANDIDATE` from that directory. Then either list the exact edits to `QUALIFICATION_ID`/`REAL_CAPTURES` (values taken from the new qualification, with docstring line 12 updated), or state that these tests stay on the historical `d28b30ac` artifacts through a separately named variable. Add whichever is chosen to the Studio change list.

### C2R3-I-02 — Major — Removing the skip from `test_fresh_native_studio_run_writes_and_reads_both_sources` gives a vacuous pass

- **Location:** A-001.md line 48 (item 5). Line 61 relies on "all pass, none skipped" as Studio native evidence.
- **Evidence:** In `xverse-studio:tests/integration/test_hardware_verification_evidence.py:1064-1067`, the test body is only a docstring ("Fresh native Renode Studio run -> hardware Argus -> typed result; requires A-001 convergence."). It ends the file and has no statements. Removing `@PENDING_A001` makes both parametrized cases pass with no native run and no assertion, so the retained `pytest.log` would count two passes that verify nothing.
- **Decision left to the implementer:** whether to write the test and, if so, what it asserts. Candidates: run through `_native_run`; `hardwareEvidence` status; both sources `valid`; `GET /hardware-result` 200; `caseAssessment`; `firmwareVerdict` per case; capture equal to `ORACLE`.
- **Recommendation:** Either specify the test body (setup helper, the HTTP/route calls, and exact expected values per case: `poll-and-irq` → firmware `pass`/case `pass`; `irq-disconnected` → firmware `fail`/case `pass`; source integrity values), or delete the placeholder and say which other test supplies the Studio native-to-Argus evidence.

### C2R3-I-03 — Major — The admission-test rewrite contradicts the existing test flow and leaves process-forbidding and post-run assertions undecided

- **Location:** A-001.md line 47 (item 4).
- **Evidence:**
  - (a) In `test_enrolled_tuple_preflights_ready_and_dispatch_refuses_before_acquisition` (`xverse-studio:tests/contract/test_renode_verilator_admission.py:823-917`), the loop `for case_id in rtl_cosim.CASE_IDS` runs with `CASE_IDS = ("poll-and-irq", "irq-disconnected")`. The `ready` that is started is therefore `irq-disconnected`, but the amendment says to assert "the `poll-and-irq` run completes".
  - (b) `forbid_processes(monkeypatch)` (lines 692-698 patch `subprocess.Popen`, `os.fork`/`posix_spawn`/`execv*` and `socket.create_connection`) is armed at the top of `body`. "Permits the launch" does not say where or how to lift it. `monkeypatch.undo()` would also undo the `_serving` patches of `sys.argv` and `uvicorn.run`.
  - (c) After the start, the test asserts:
    - `owner.task.wait(30) == 1`;
    - `run["state"], run["reason"] == ("failed", "RTL_ARTIFACT_UNAVAILABLE")`;
    - `childState`/`launchDigest` `None`;
    - a host-permit block that re-admits the retained run directory and issues a single-use permit.

    The amendment keeps only "the preflight and idempotency assertions". It does not say whether the admission/permit block stays, nor which exact completion facts replace the gate assertions. Examples: return code, `state == "stopped"`, `cleanup == "complete"`, `platformStatus.cleanup == "released"`, `stopReason == "completed"`.
  - (d) In `test_dispatch_admission_refuses_changed_or_stale_requests` (lines 1035-1077), `forbid_processes(monkeypatch)` is armed after `_start` returns 202 and before `owner.task.wait(30)`. Once the gate is gone, the background owner thread reaches `FixedProcessInstallation.launch` → patched `subprocess.Popen` → `AssertionError`. `_start_cpu` catches only `ProcessOwnershipError`/`ExecutionInputError`/`OSError`. The retained run therefore cannot "complete natively" unless `forbid_processes` moves after the wait, and the amendment does not say to move it.
- **Recommendation:**
  - Name the case to start (for example, re-preflight `poll-and-irq` after the loop, or assert `irq-disconnected`).
  - Specify the scoping: call `forbid_processes` inside `with pytest.MonkeyPatch.context()` around preflight only, and in the dispatch test move the call to after `owner.task.wait(30)`.
  - List the exact post-run assertions and state whether the admission/host-permit block is kept or removed.

### C2R3-I-04 — Major — Owner-test stand-in fixture: the new configuration channel is specified only for "mode"

- **Location:** A-001.md line 45 (end of item 2) and line 46 (item 3).
- **Evidence:**
  - The owner stand-in (`test_renode_verilator_owner.py:52-118`) reads three environment values: `FAKE_MODE`, `FAKE_DELAY` and `FAKE_COPY`.
  - Tests mutate the fixture's returned dict after the fixture yields, for example `fake_child["FAKE_MODE"] = …` and `fake_child.update(FAKE_MODE="delay-ready", FAKE_DELAY="1.5")` (lines 503, 522, 609, 635, …).
  - `FAKE_COPY` drives the `copy.ready.json`/`copy.capture.json` assertions (lines 480, 485, 629).
  - Under the closed environment none of these reach the child. The amendment says only that "the stand-in reads its mode from a JSON file written next to the stand-in executable".
  - Left unspecified: delay and copy for the owner fixture, the file name, the key names, and when the file is written. Because the dict is mutated after the fixture returns, the file must be written at launch time (for example inside the monkeypatched `apphost` lambda, which runs in cpu-prepare) or on every mutation.
  - A literal implementation silently defaults delay to 0 and copy to none, which changes the delayed-startup and exit-after-capture cases and breaks the copy assertions.
  - The integration fixture (`fake_child(tmp, patch, delay=...)`) is also imported by `test_hardware_verification_evidence.py:560`, so its signature must stay unchanged.
- **Recommendation:**
  - State the file path (for example `<script>.json`) and its closed shape (for example `{"mode": str, "delay": str, "copy": str|null}`).
  - State the write point (for example, written by the `apphost` monkeypatch from the current `settings` dict on each call) and the stand-in's read (`json.load(open(sys.argv[0] + ".json"))`).
  - For the integration fixture, state that it writes `{"delay": delay}` at call time and keeps its signature.

### C2R3-I-05 — Nit — Wrong path literal in the post-launch witness tests

- **Location:** A-001.md line 37 ("and `<child-env>/<runId>` absent afterwards").
- **Evidence:** The contract defines `<child-env>` as `<build-dir>/child-env/<runId>`. Taken literally, `<child-env>/<runId>` is `<build-dir>/child-env/<runId>/<runId>`, which never exists, so the assertion would be vacuous. Lines 33, 35 and 36 use `<build-dir>/child-env/<runId>`.
- **Recommendation:** Replace it with `<build-dir>/child-env/<runId>`.

### C2R3-I-06 — Nit — The directory-rule checks for `<child-env>`/`home`/`tmp` do not say mode 0700, yet the Studio test requires 0755 to be refused

- **Location:** runtime-and-evidence.md, "`<child-env>` directory" and "Harness order and refusal". A-001.md line 45 (`test_child_env_precondition_failure_launches_nothing`, "or with mode 0755").
- **Evidence:** The rules say the three directories are created with 0700 and "must be real directories (checked with `lstat`) owned by the current user". Only the parent states "with mode `0700`" as a check. `verify_closed_child_environment` checks "the directory rules", so whether the harness rejects a 0755 `home` is undecided. Studio's `verify_child_env_directory(child_env)` takes only a path, so the anchored-versus-path-based `lstat` choice is also implicit.
- **Recommendation:** List the check set explicitly:
  - `S_ISDIR(lstat)`;
  - `st_uid == os.geteuid()`;
  - `S_IMODE == 0o700` for all three directories;
  - `os.listdir(child_env)` sorted equals `["home", "tmp"]`;
  - `home` and `tmp` are empty.

  State that Studio's verification uses path-based `os.lstat`/`os.listdir`.

### C2R3-I-07 — Nit — Qualify argv departs from the superseded run, and one stated output does not match the code

- **Location:** A-001.md line 55.
- **Evidence:** The superseded `rv-t004-m0-native-qualification/summary.json` argv used `--timeout-seconds 600`. Step 1 omits it, so the default per-command timeout of 120 s applies to `direct-capture` (39 s measured) and to the now 15-test `direct-regression`, whose duration has no measurement. Also, `qualify` does not print a labelled qualificationId. It prints `Verification receipt: <path>`, `verificationReceiptDigest: …` and `qualify: PASS (…)`, and the qid is the receipt's parent directory name.
- **Recommendation:** Either fix `--timeout-seconds 600` (or justify 120), and say "the qid is the directory name in the printed receipt path".

### C2R3-I-08 — Nit — The clean-tree precondition is narrower than what `qualify` enforces, and log capture paths are not stated

- **Location:** A-001.md lines 41, 54 and 59.
- **Evidence:**
  - `run.py require_clean_source` refuses any `git status --porcelain --untracked-files=all` entry repository-wide, not only ignored fixture files. The platform worktree currently has an untracked `specs/024-rtl-verification-studio/egm/amendments/A-001-review/cycle-2/round-3/target-manifest.json`.
  - Capturing step logs straight into the retained path `specs/.../rv-t004-m0-final-qualification/commands/*.log` (for example with `tee`) would make the tree dirty and `qualify` would refuse.
  - Studio has no clean-tree precondition. studio-002 currently has modified `apps/studio-web/...` files and an untracked `tests/e2e/hardware-verification.spec.ts`, so "on S1's tree" is not exact.
- **Recommendation:** Add these preconditions:
  - `git status --porcelain --untracked-files=all` prints nothing, in both repositories;
  - logs are captured outside the repository (for example `$TMPDIR/a001-logs/`), or under the ignored `build/`, and copied into the evidence directory only for the evidence commit.

### C2R3-I-09 — Nit — Retained `summary.json` details left open

- **Location:** A-001.md lines 59 and 61.
- **Evidence:**
  - It is not stated whether `files` excludes `summary.json` itself.
  - It is not stated how step 3's `PYTHONDONTWRITEBYTECODE=1` prefix is recorded, since it is not argv.
  - The digest spelling is not fixed (`sha256:<hex>` as in the superseded summary and trust record?).
  - `bundleManifestDigest` is not stated to be the byte digest of `bundle-manifest.json`.
  - It is not stated whether each `commands/*.log` is merged stdout+stderr (`2>&1`).
  - Which keys count as "the qualification fields" omitted from the Studio summary is not stated: `qualificationId` only, or also the three receipt/manifest digests.
  - The superseded `trust-candidate-projection.json` uses `${REPO}` in `fullCandidate.path`, while the new rule produces `<REPO>`.
- **Recommendation:** Fix each of these in one sentence apiece.

### C2R3-I-10 — Nit — Provenance regeneration under-specified

- **Location:** A-001.md line 39.
- **Evidence:** rtl-source-identity.md §2 also requires `successorRevision` to equal every `sourceRevision`. The two changed files' `sizeBytes` also change. The amendment mentions only entry source revisions and "byte hashes".
- **Recommendation:** State: set `successorRevision` and every `files[].sourceRevision` to the code commit; recompute `sizeBytes` and `sha256` for `run.py` and `tests/test_direct_capture.py`; keep formatting and `limitations` unchanged.

### C2R3-I-11 — Nit — Live-child inspection mechanics not bound to the test code

- **Location:** A-001.md line 50; line 46 (item 3).
- **Evidence:**
  - The test body runs inside `_native_run(...)`'s blocking `body`, so the sampler must be a thread started inside `_native_run` before `start(...)`. The parameter or flag to add is not named.
  - "The table for the run" requires the run's `HOME`/`TMPDIR`, that is, `binding._owner.staging_root / <runId> / "cpu" / "child-env"/{home,tmp}`. How the test obtains this is not stated.
  - "Alive" on a read failure is undefined. A child that has exited but not been reaped by the owner thread still has `/proc/<pid>`.
- **Recommendation:**
  - Name the `_native_run` keyword (for example `inspect_child=True`) and the expected-dict derivation.
  - Define alive as: `/proc/<pid>/stat` exists and its state field is not `Z`.

### C2R3-I-12 — Nit — Small literals left to choose

- **Location:** A-001.md lines 28, 34-37, 44 and 45-48.
- **Evidence:**
  - The initial value of `DirectCaseResult.child_environment` is not given. `test_inspection_fails_closed` builds a bare `DirectCaseResult()`.
  - The seven new tests need unique `work_name` values, because `work_dir.mkdir()` fails on reuse within the shared `direct/` output.
  - The Studio `RunFailure` reason token for child-env failures replacing `CHILD_ENVIRONMENT_PENDING_A001` is not given.
  - The module docstrings still say "pending A-001" (owner test lines 10-11, execution test lines 7-9, evidence test line 18), and the `PENDING_A001` constants become unused.
- **Recommendation:** State: `child_environment = None` initially. Use work names equal to the test name without the `test_` prefix and with hyphens. Use reason token `CHILD_ENV_UNAVAILABLE`. Update or remove the stale docstrings and constants.

### C2R3-I-13 — Nit — `tmpFiles` traversal is ambiguous for directories

- **Location:** runtime-and-evidence.md, "Retained record".
- **Evidence:** "recursive, with `kind` `other` and null size/digest for non-regular entries". E3 shows `TMPDIR/renode-<pid>/<uuid>.tmp`. It is unclear whether directories such as `renode-<pid>` are listed as `other` entries or only traversed. It is also unclear whether symlinked directories are descended; "without following symlinks" is stated only for removal.
- **Recommendation:** State: "list only non-directory entries; descend real directories; never follow symlinks (a symlink is `other`)", or the opposite rule.

## Counts

- Blocker: 1 (C2R3-I-01)
- Major: 3 (C2R3-I-02, C2R3-I-03, C2R3-I-04)
- Nit: 9 (C2R3-I-05 … C2R3-I-13)
