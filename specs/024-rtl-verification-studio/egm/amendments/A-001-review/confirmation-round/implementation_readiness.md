# A-001 confirmation round: implementation readiness (Goldfish)

**Role:** Implementation Readiness Goldfish, Mode REVIEW, Zero-Decision Rule.
**Target:** frozen `reviews/A-001/confirmation/target/` (A-001.md, A-001-evidence.json, contracts/runtime-and-evidence.md "Closed child environment (amendment A-001)", verification-receipt.md, rtl-source-identity.md, implementation-files.json, design_draft.md §11/§12, m0-review-round1.md, SDK `process.py`/`permissions.py`).
**Read-only context:** platform `worktrees/platform-024/examples/rtl-cosim/m55-apb3/` (run.py, tests/test_direct_capture.py, reference-provenance.json), `env.sh`, and Studio `worktrees/studio-002/` (renode_verilator provider, `security/managed_io.py`, the four named test files, plus `tests/e2e/hardware-verification.spec.ts`, which I found through a grep for the gate marker).
**Scratch probes:** I ran two timing probes. Each launched `/bin/true` or `python3` and then created and removed a directory under `/tmp` (results in CF-I-01). Neither probe launched Renode.

## Verified as stated (no finding)

- `design_draft.md` SHA-256 matches `e048f362…797e`. `implementation-files.json` has 84 entries. Every path A-001 names is present. The generated-output globs cover `specs/024-…/evidence/**`, `xverse-studio/evidence/studio/002-hardware-verification/**` and `build/rtl-verification/**`. The "84 reviewed paths plus the paths added by recorded amendments" wording appears in verification-receipt.md:103 and runtime-and-evidence.md:133.
- run.py: `DIRECT_ENVIRONMENT` (l.407) and its comment, `{**os.environ, **DIRECT_ENVIRONMENT}` (l.1352), the `environmentAdditions` summary key (l.1293), the `DOTNET_EnableDiagnostics` build-limitation line (l.430), `REQUIRED_CASE_IDS["direct-capture"]` (seven names, equal to the seven `DirectCaptureTests`), `DIRECT_REGRESSION_CASES` (eight names, equal to the eight `DirectRecipeRegressionTests`), the order-insensitive `check_unittest_result`, `terminate_for`, `INTENT_FAILURES["result-invalid"]`, `RTL_INSPECTION_UNAVAILABLE`, the `RunFailure` "CODE:" convention, and `identity["runId"]`. The new limitation text is 213 characters, within the 1024-character build-receipt bound. `runner.own_children`, `result.inspections`, `result.cleanup` and `result.stop_reason` all exist.
- CLI: `qualify --trace-mode none --timeout-seconds 600` (range 1–900). `--build-dir` must be `build/rtl-verification`. `qualify` prints `Verification receipt: <build>/evidence/<qid>/verification-receipt.json`, and the qid is the directory name. `package` requires an existing output parent, which `mkdir -p bundles` creates, and writes `<output>.trust-candidate.json`. `build/` is git-ignored, so `<build-dir>/child-env` does not dirty the tree. Both `.venv`s exist and have pytest.
- `env.sh` exports `RENODE_ROOT`, `RVI_ROOT`, `PLATFORM_WT` and `STUDIO_WT`, and unsets `PYTHONPATH`. It also exports a stale `RTL_BUNDLE`/`RTL_TRUST_CANDIDATE`, which A-001's later exports correctly override.
- Provenance: `reference-provenance.json` has the closed root shape. rtl-source-identity.md §2 makes every `sourceRevision` equal `successorRevision`, so naming the code commit in both is determined.
- SDK: `FixedProcessInstallation.launch` uses `env=dict(environment)`, and `installation_digest` hashes the tuple in order. The table's names are in ASCII order (`…MODE` < `…NONCE` < `…RUN_ID`).
- Studio: `closed_child_environment(child_env, trace_mode, run_id, nonce)` and `create_child_env_directory(cpu_anchor, cpu_directory)` exist with the stated signatures and gate. `make_directory(AnchoredDirectory, …, exclusive=True)` provides the anchored 0700 creation. All interim-gate test names listed in A-001 exist in the four named files. `FAKE_MODE`, `FAKE_COPY` and `FAKE_DELAY` are passed through the monkeypatched `closed_child_environment` exactly as A-001 describes.

## Findings

### CF-I-01 (Major): the shared-temporary escape check compares a coarse filesystem timestamp with a fine wall-clock "launch", so the specified test fails about half the time

- **Location:** runtime-and-evidence.md, "Harness cleanup" ("if `/tmp/renode-<child pid>` exists and its status-change time is not earlier than the launch"). A-001.md:44, `test_child_environment_shared_tmp_escape_detected`.
- **Evidence:** The contract does not define "the launch". The only existing wall-clock launch value in `run_direct_case` is `launch_wall_ns = time.time_ns()`, taken just before `Popen`; `markers_fresh` already uses it the same way. Linux stamps inode times from the coarse realtime clock, which lags `time.time_ns()` by up to a tick (this host: `CONFIG_HZ=1000`). The test creates the directory inside `environ_reader`, which runs immediately after `Popen`. I measured this exact sequence on this host: Popen of `python3`, read `/proc/<pid>/environ`, then `mkdir` under `/tmp`. `st_ctime_ns < launch_wall_ns` in 27 of 50 runs. With `/bin/true` it happened in 300 of 300 runs. In each such run the harness concludes "no escape", records no `RTL_INSTALLATION_CHANGED`, and the test fails. This test is one of the 17 `DIRECT_REGRESSION_CASES` that `qualify` requires, so re-verification step 1 cannot exit 0 reliably. The implementer would have to invent a clock or tolerance policy, and that choice also changes false-positive behavior after PID reuse.
- **Recommendation:** Fix the reference in the contract. One option is the coarse realtime clock: `time.clock_gettime_ns(5)` (`CLOCK_REALTIME_COARSE`, which Python does not expose as a named constant), sampled immediately before `Popen`. In 300 of 300 probe runs it produced no inversion. The other option is a filesystem-derived reference: the `st_ctime_ns` of `renode-output.log`, which the harness creates just before `Popen`. Then state the condition as `st_ctime_ns >= <that reference>`.

### CF-I-02 (Major): the interim-gate inventory omits the STV-T005 browser spec, which asserts the gate that item 1 removes

- **Location:** A-001.md:16 ("Interim A-001 gate": tests written against it), A-001.md:56 (item 4), A-001.md:72 ("Studio tests stop relying on the interim gate"). The Studio re-verification command is at A-001.md:68.
- **Evidence:** `xverse-studio:tests/e2e/hardware-verification.spec.ts` (commit `8a2d038d`, STV-T005, allowlisted for STV-T005 only) says at l.26–28 "Native execution through Studio is gated by amendment A-001… The start case below asserts that real gated outcome." Its two parametrized cases at l.606, "…shows the A-001 gated failure honestly", assert `run.reason == "RTL_ARTIFACT_UNAVAILABLE"`, `childState`/`launchDigest` null, `components.cpu == "not-started"`, and the "Reported startup"/lifecycle text `RTL_ARTIFACT_UNAVAILABLE`. Five live native cases (l.713–803) call `test.skip(true, "pending A-001")`. Once STV-T004 item 1 removes the gate, the two gated cases fail against the real backend. A-001 does not list this file, does not say what replaces those assertions or skips, does not name the task that edits it, and leaves it out of the re-verification. The compatibility statement on line 72 is therefore incorrect, and the implementer has to decide the file's fate and attribution.
- **Recommendation:** Add the spec to "Interim A-001 gate" and item 4. Say that the two gated cases become the native positive/negative outcome, or that they are deliberately left for STV-T005 rework with an explicit NOT_RUN or blocked record. Name the owning task (STV-T005). Say whether the browser spec joins the Studio verification or is deferred to STV-T005/STV-T010.

### CF-I-03 (Nit): the "child could not be reaped" branch does not fit the existing `finally`

- **Location:** runtime-and-evidence.md, "Harness cleanup" ("the wait raised or did not return in the existing bound").
- **Evidence:** In run.py l.1516–1528, `process.wait(timeout=3)` after SIGKILL raises `TimeoutExpired` out of the `finally`. That skips the orphan scan and the `harness-observations.json` write. The following `process.wait()` has no bound. To record the TMPDIR observation, leave `<child-env>` in place and still write the record, the implementer must catch that exception and skip the unbounded wait, and A-001 does not say so. `sharedTmpEscape` for this branch is also unspecified; the contract defines `null` only for "nothing launched".
- **Recommendation:** Specify: catch `TimeoutExpired` from the post-SIGKILL wait, skip the final unbounded `wait()`, set `sharedTmpEscape: null`, keep `RTL_CLEANUP_UNKNOWN`, and still write `harness-observations.json`.

### CF-I-04 (Nit): the two Studio admission tests need restructuring that item 4 leaves implicit

- **Location:** A-001.md:56 (item 4). Studio `tests/contract/test_renode_verilator_admission.py:823` and `:1035`.
- **Evidence:** `test_enrolled_tuple_preflights_ready_and_dispatch_refuses_before_acquisition` installs `forbid_processes` (patching `subprocess.Popen` and others) before preflight and keeps it active through `_start`. After the gate is removed, the native launch hits the patched `Popen`. The test's name also asserts a refusal that no longer happens. In `test_dispatch_admission_refuses_changed_or_stale_requests`, `forbid_processes` is installed before `owner.task.wait(30)`, so the retained native run's launch can land on the patch. "Assert the native outcome" does not state the expected `(state, reason, cleanup)`, `childState` or `launchDigest`, whether `forbid_processes` is lifted before `_start`, or whether the test name is kept.
- **Recommendation:** Name the expected tuple, for example the native test's `("stopped", …, "complete")` with `stopReason == "completed"` and a non-null `launchDigest`. Restore process creation before `_start` in the first test, and install `forbid_processes` after the run settles in the second. State whether the test keeps its name.

### CF-I-05 (Nit): the STV-T004 obligation file list does not cover the files item 4 edits

- **Location:** A-001.md:52 ("files … all allowlisted for STV-T004") and A-001.md:56/68.
- **Evidence:** Item 4 and the real-capture fixture update modify `tests/contract/test_renode_verilator_admission.py` (allowlisted for STV-T002/STV-T003) and `tests/integration/test_hardware_verification_evidence.py` (STV-T002/STV-T006). A-001.md:68 runs verification on "the Studio commit implementing STV-T004 items 1–5", which therefore spans other tasks' files. design_draft §11 requires committing by stable task.
- **Recommendation:** List all five Studio files with their task attribution, or state that the path-level allowlist governs and name the commit or commits that carry the STV-T003/STV-T006 edits.

### CF-I-06 (Nit): the evidence-test fixture update is only partly specified

- **Location:** A-001.md:68 ("read the final qualification's direct captures from `RTL_QUALIFICATION_DIR` and pin their digests").
- **Evidence:** In `test_hardware_verification_evidence.py:260–261`, `QUALIFICATION = BUNDLE.parent / "qualification"` and the literal `QUALIFICATION_ID = "20261127T094550Z-d28b30ac"`. `qualification_identity()` asserts the context's qualificationId against that literal. A-001 does not say whether the literal becomes the new `<qid>` or is derived from the directory name. It also does not say whether an unset `RTL_QUALIFICATION_DIR` joins the module's `skipif` ENV tuple or fails. No file in either repository refers to `RTL_QUALIFICATION_DIR` yet.
- **Recommendation:** Add one sentence: pin `QUALIFICATION_ID` to `<qid>`, and treat a missing `RTL_QUALIFICATION_DIR` the same way as the other ENV inputs, or as a hard failure.

### CF-I-07 (Nit): the harness validator's `vcd` grammar check has no defined grammar or failure code

- **Location:** runtime-and-evidence.md, "Harness order and refusal" ("first requires valid run ID/nonce grammar in `vcd`").
- **Evidence:** run.py has `NONCE` but no run-ID grammar, and harness run IDs are `nq-run-<64 hex>`. The contract defines the `RTL_INSTALLATION_CHANGED:` and `RTL_ARTIFACT_UNAVAILABLE:` prefixes only for a tuple mismatch and a directory-rule failure. A grammar failure gets neither. M0 never takes this branch (`qualify` refuses `vcd`), but the function must still be written.
- **Recommendation:** Name the regexes (`NONCE`, plus the harness run-ID pattern) and the prefix, presumably `RTL_INSTALLATION_CHANGED:`. Alternatively, have the harness functions raise for `vcd` until RV-T005.

### CF-I-08 (Nit): no Studio reason token for a child-env failure

- **Location:** runtime-and-evidence.md, "Studio" ("mapped to reason code `RTL_ARTIFACT_UNAVAILABLE`").
- **Evidence:** Every Studio refusal uses `_fail(code, reason)` with a stable, path-free token. The interim gate used `CHILD_ENVIRONMENT_PENDING_A001`, which goes away. The token that replaces it in `cpu-prepare`/`cpu-start` is not named.
- **Recommendation:** Name the token or tokens, for example `CHILD_ENV_UNAVAILABLE` for creation and `CHILD_ENV_CHANGED` for the `cpu-start` re-check.

### CF-I-09 (Nit): the Studio native inspection does not say where the expected `<child-env>` comes from

- **Location:** A-001.md:55 (item 3, "`/proc/<pid>/environ` … equals the table for the run").
- **Evidence:** The table contains the absolute `<CPU staging directory>/child-env/{home,tmp}`. The test has no public handle on that path. The `FixedProcessInstallation` cwd is the CPU staging directory, so `/proc/<pid>/cwd` provides it, but A-001 does not say so.
- **Recommendation:** State the source, for example `os.readlink(f"/proc/{pid}/cwd") + "/child-env"`, and that the expected dict comes from the literal table rather than from `closed_child_environment`.

### CF-I-10 (Nit): small retained-record ambiguities

- **Location:** runtime-and-evidence.md, "Retained record".
- **Evidence:** `tmpFiles[].sha256` is written as `"<hex>"`, while the harness's `bytes_digest` convention produces `sha256:<hex>`. It is also unstated whether the `tmp` root itself counts toward the 64-entry limit.
- **Recommendation:** Say "64 lowercase hex characters, no prefix" (or `sha256:`-prefixed), and "entries below `tmp`".

### CF-I-11 (Nit): the "nothing was launched" wording conflicts with pre-launch refusal returning before the `try`

- **Location:** runtime-and-evidence.md, "Harness cleanup" ("If nothing was launched, or the existing `finally` has reaped the child…") versus "Harness order and refusal" ("the result is returned without writing `harness-observations.json`").
- **Evidence:** The witness paragraph places the `try` immediately after a successful `Popen`, so a pre-launch refusal never reaches the `finally`. The `finally` also uses `process`. The cleanup sentence's "nothing was launched" case is therefore dead, or it implies a different structure. The placement of the existing `log` open and `launch_wall_ns` relative to `<child-env>` creation is also unstated; a refusal must close `log`.
- **Recommendation:** Delete "If nothing was launched" from the cleanup paragraph. Then state that `<child-env>` creation, validation and `Popen` follow the `log` open, and that a refusal closes `log`.

### CF-I-12 (Nit): setup of the parent directory in the pre-existing-child-env test

- **Location:** A-001.md:40/42.
- **Evidence:** The setup says `<build-dir>/child-env` "exists … mode 0700 (created by the contract rule if absent)". In `test_child_environment_refuses_preexisting_child_env` the test must create `<runId>` itself, and therefore the parent, before calling the harness. If it creates the parent with the default umask (0755), it still gets `RTL_ARTIFACT_UNAVAILABLE`, but from the parent-mode rule. That is the same code for a different reason, so the test cannot tell the two apart.
- **Recommendation:** Say that the test creates any missing parent with `os.mkdir(p, 0o700); os.chmod(p, 0o700)` and asserts its mode before creating `<runId>`.

## Counts

- Blocker: 0
- Major: 2 (CF-I-01, CF-I-02)
- Nit: 10 (CF-I-03 … CF-I-12)
