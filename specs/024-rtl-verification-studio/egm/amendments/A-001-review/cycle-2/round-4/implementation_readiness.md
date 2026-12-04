# A-001 cycle 2 round 4 — Implementation Readiness Goldfish

Mode: REVIEW. Target: frozen copy under `reviews/A-001/cycle-2/round-4/target/` (A-001.md, A-001-evidence.json, runtime-and-evidence.md §"Closed child environment (amendment A-001)" lines 71–102 and line 33, verification-receipt.md, rtl-source-identity.md, implementation-files.json, design_draft.md §11/§12 (SHA-256 `e048f362…797e`, matches the stated hash), m0-review-round1.md, Maestro `process.py`/`permissions.py`). Read-only context: platform-024 `examples/rtl-cosim/m55-apb3/` (run.py, tests/test_direct_capture.py, reference-provenance.json) and studio-002 (renode_verilator provider, managed_io.py, the two named tests).

Standard: Zero-Decision Rule. Scope note applied: Studio test-fixture specifics and evidence formatting are deferred to `design_draft.md` §11 (STV-T004/STV-T006) and §12. The findings below concern only decisions that A-001 itself creates or that its own text leaves open.

## Verified (no finding)

- Names, literals and paths that match the sources: `DIRECT_ENVIRONMENT` (run.py:407), the `{**os.environ, **DIRECT_ENVIRONMENT}` merge (run.py:1352), `"environmentAdditions"` (run.py:1293), the build-limitation string (run.py:430) and its use through `measured_limitations` (run.py:1873). The new limitation is 213 characters, under the 1024 bound at run.py:1957.
- `REQUIRED_CASE_IDS["direct-capture"]` has 7 entries, which equal the 7 methods of `DirectCaptureTests`. `DIRECT_REGRESSION_CASES` has 8 entries, which equal the 8 methods of `DirectRecipeRegressionTests`. A-001 adds 8 new names, which are distinct from the existing ones (16 in total). `check_unittest_result` compares sorted lists (run.py:1620), so the check is order-insensitive, as stated.
- Existing names used by the harness seams: `terminate_for`, `result-invalid`→`RTL_RESULT_INVALID`, `RTL_INSPECTION_UNAVAILABLE` (run.py:1363), `RTL_CLEANUP_UNKNOWN`/`RTL_CLEANUP_FAILED`, `result.fail` first-wins, `runner.own_children()`, `result.inspections`, `result.cleanup`, `result.stop_reason`, and the coded-message convention `str(error).split(":",1)[0]` (run.py:1443).
- In the test file, `runner` is the module alias of run.py, `identity["runId"]` is fresh for each run (it is derived from a fresh nonce), and `context.build_dir` is the resolved `build/rtl-verification` (run.py:2278, 2287).
- `FixedProcessInstallation.launch` uses `env=dict(self.environment)`, and `installation_digest` hashes the tuple (process.py). Python `sorted()` over ASCII names gives the table order.
- Studio: `create_child_env_directory(cpu_anchor, cpu_directory)` and `closed_child_environment(child_env, trace_mode, run_id, nonce)` exist as interim stubs (execution.py:128–145). The interim gate is at execution.py:569–575. `tuple(sorted(dict(environment).items()))` is used at :584. Anchored `make_directory(..., exclusive=True)` with `0o700` plus `fchmod` exists (managed_io.py:292). The enrolled apphost is `renodeRoot/renode` (enrollment.py:774).
- Allowlist: run.py, test_direct_capture.py, reference-provenance.json, execution.py, test_renode_verilator_owner.py and test_renode_verilator_execution.py are all among the 84 `files`. Evidence and `build/rtl-verification/child-env` fall under `generatedOutputGlobs`. `build/` is git-ignored.
- CLI flags `--trace-mode none`, `--timeout-seconds 600` (≤900), `--verification-receipt`, `--output` and `<output>.trust-candidate.json` match run.py:2203–2290. `.venv/bin/python -m pytest` is available (pytest 8.4.2).
- `validate_provenance` (run.py:736–776) enforces the rtl-source-identity §2 rule. The code → provenance → evidence commit order satisfies the acyclic rule (the successor differs from the containing commit, and the successor is an ancestor).

## Findings

### C2R4-I-01 — Major — The cleanup branch for `RTL_CLEANUP_UNKNOWN` contradicts the "killed and reaped" branch for the same harness state

- **Location:** runtime-and-evidence.md:96 ("Harness cleanup"), :100 ("Retained record"); A-001.md:31 (RV-T004 step 3).
- **Evidence:** The contract says to remove `<child-env>` when the child is "known not to be running (never launched, observed exited, or killed and reaped by the existing cleanup)", and to leave it in place "if the existing cleanup reports that the child may still be running (`RTL_CLEANUP_UNKNOWN`)". In the actual `finally` (run.py:1514–1538), the existing safety net calls `result.fail("RTL_CLEANUP_UNKNOWN")` and then SIGTERM/SIGKILLs and reaps the child. The finally then always calls `process.wait()` before the orphan inspection. The new step runs after that inspection. At that point the child has always been reaped, but `RTL_CLEANUP_UNKNOWN` may have been recorded, either by the safety net or by `cleanup()` setting `result.cleanup = "unknown"` (run.py:1396/1405, followed by a kill and reap in the finally). Because `result.fail` keeps only the first code, `result.failure` may not even show `RTL_CLEANUP_UNKNOWN`.
- **Unresolved decisions:**
  - The implementer must choose the predicate, for example `result.cleanup == "unknown"`, "`RTL_CLEANUP_UNKNOWN` was ever recorded", or `process.poll() is None` (which is always false at that point). Each choice gives a different result for the same run (directory removed vs. left).
  - The "never launched" case cannot reach this `finally`: the refusal path returns before the `try`.
  - The retained record does not define `tmpFiles`/`tmpOther`/`tmpTruncated`/`extractedLibraryMatchesMeasured` for a launched run whose directory is left in place, because only "When nothing was launched" is specified.
  - No listed test exercises this branch, so tests will not reveal a wrong choice.
- **Recommendation:** State one predicate tied to an existing field. For example: "the left-in-place branch applies iff `process.poll()` is `None` after the existing `finally` kill/reap (unreachable in the current harness); otherwise the directory is observed and removed, whatever `result.cleanup` says". Alternatively, "iff `result.cleanup == "unknown"`". Then give the record values for the left-in-place case, for example the walk is not performed: `tmpFiles: []`, `tmpOther: 0`, `tmpTruncated: false`, `extractedLibraryMatchesMeasured: null`. Drop "never launched" from the list in the `finally`.

### C2R4-I-02 — Major — Item 4 removes the only configuration channel of the Studio fake child, and the deferral target does not supply a replacement

- **Location:** A-001.md:53 (STV-T004 item 4), and A-001.md:7 (the deferral to §11 STV-T004).
- **Evidence:**
  - `tests/contract/test_renode_verilator_owner.py:156–166` (fixture `fake_child`) monkeypatches `create_child_env_directory` and `closed_child_environment` to return `dict(settings)`, which is `{"FAKE_MODE": ..., "FAKE_COPY": ...}`. Tests mutate this dict to select the fake child's deviation.
  - `tests/integration/test_renode_verilator_execution.py:106–116` does the same with `{"FAKE_DELAY": delay}`. Its `FAKE_CHILD` reads `os.environ.get("FAKE_DELAY")` (line 60).
  - Item 4 forbids replacing either function except in refusal tests, and the closed table (contract :75–86) admits no other name. These fixtures therefore cannot pass their mode, copy path or delay to the child any more.
  - The governing §11 STV-T004 exit condition ("startup/control/cleanup/unknown-owner and claim-capacity tests pass") does not specify a replacement channel. This is a test-architecture decision that A-001 itself creates, not one that §11/§12 resolves. It was also raised in round 3 (I-04, stand-in settings) and answered only by deferral.
  - The risk is not cosmetic. An implementer looking for a channel could add a test hook to product `execution.py`, or patch `FixedProcessInstallation`, which would weaken the "complete replacement environment" property that the native evidence relies on.
- **Recommendation:** Add one sentence to item 4. For example: "Fake-child deviations (`FAKE_MODE`, `FAKE_COPY`, `FAKE_DELAY`) are read by the fake script from a JSON sidecar file at `<script path>.json` written by the fixture, never from the child environment; product code gains no test hook". Equivalent wording would also work: "the fixture rewrites the fake script with the selected constants before each launch".

### C2R4-I-03 — Nit — The TMPDIR walk bounds and the edge cases of `extractedLibraryMatchesMeasured` are open

- **Location:** runtime-and-evidence.md:33, :100.
- **Evidence:** "stops after 64 entries or 32 MiB hashed" leaves several points open:
  - whether directories and `tmpOther` entries count toward 64;
  - whether a file that would cross 32 MiB is hashed, skipped or partially hashed;
  - the value of `extractedLibraryMatchesMeasured` when `tmpTruncated` is true;
  - what happens on a walk `OSError` (for example an unreadable entry): whether a failure code is recorded, it counts as truncated, or the error propagates.
- **Recommendation:**
  - "Every visited entry (directory, regular, other) counts toward 64".
  - "A regular file is hashed only if the running total plus its size is ≤ 32 MiB; otherwise stop and set `tmpTruncated`".
  - "When truncated, `extractedLibraryMatchesMeasured` is computed over the listed files".
  - "A walk error sets `tmpTruncated` and records no failure (non-gating)".

### C2R4-I-04 — Nit — The validator check order and the meaning of "coded RunFailure" are implicit

- **Location:** runtime-and-evidence.md:92; A-001.md:39.
- **Evidence:**
  - `test_child_environment_refuses_missing_entry` (TMPDIR removed) expects `RTL_INSTALLATION_CHANGED`. That holds only if the equality check runs before the directory rules: checking `environment["TMPDIR"]` first raises `KeyError`, which maps to `RTL_ARTIFACT_UNAVAILABLE`. The contract says "requires `environment == expected` … it also requires … directory rules" but never states the order.
  - "a coded `RunFailure` records its code" is undefined for an uncoded `RunFailure` raised by `need(...)` (run.py raises many uncoded messages), for example when checking the parent `<build-dir>/child-env`.
- **Recommendation:** Add three statements:
  - "The validator checks equality first; the directory rules are then checked on the expected `HOME`/`TMPDIR`".
  - "A `RunFailure` is coded iff its message matches `^RTL_[A-Z_]+:`; any other exception, including an uncoded `RunFailure`, records `RTL_ARTIFACT_UNAVAILABLE`".
  - "`<child-env>` creation follows `launch_wall_ns`/log opening; the log handle is closed on refusal".

### C2R4-I-05 — Nit — The sampling semantics of the Studio native live-child inspection are open

- **Location:** A-001.md:52 (STV-T004 item 3).
- **Evidence:**
  - "sampled at intervals of at most 10 ms" can mean a sleep of ≤10 ms or an asserted measured gap of ≤10 ms. The latter would be flaky: the Studio backend runs in-process (`serving` + `TestClient`), so the sampler competes for the GIL.
  - "a read failure while alive fails the test" does not say how the test decides "alive", since it has no `Popen` handle and the SDK reaps the child.
  - "equals the table for the run" requires the test to compute absolute `HOME`/`TMPDIR`. These are derivable as `binding._owner.staging_root / runId / "cpu" / "child-env"` (execution.py:395/474), but A-001 does not name the source.
- **Recommendation:**
  - "Sleep 10 ms between samples; do not assert gaps".
  - "Alive means `/proc/<pid>/stat` exists and its state is not `Z`".
  - "Expected paths are `<owner staging_root>/<runId>/cpu/child-env/{home,tmp}`".

### C2R4-I-06 — Nit — The disposition of the interim Studio placeholder tests and the reason token for child-env failures are unnamed

- **Location:** A-001.md:50–53.
- **Evidence:**
  - Three existing tests are tied to the interim gate, and A-001 does not say whether each is deleted, renamed or rewritten: `test_child_environment_is_gated_pending_a001`, `test_pending_a001_cpu_prepare_refuses_before_any_launch`, and the skipped placeholder `test_closed_child_environment_matches_the_amendment_table` (owner test :261–271, :443). The new `test_child_environment_table` has a different name from the placeholder. If the placeholder stays, it remains a skip, and §12 treats a skip as NOT_RUN.
  - The Studio `RunFailure` carries a path-free reason token (execution.py:111–117). The token for the new child-env failures (replacing `CHILD_ENVIRONMENT_PENDING_A001`) is not given.
- **Recommendation:**
  - "Delete the two gate tests and the skipped placeholder; `test_child_environment_table` replaces the placeholder".
  - Name the token, for example `CHILD_ENV_PRECONDITION`.

### C2R4-I-07 — Nit — The platform re-verification preconditions and outputs are slightly inaccurate

- **Location:** A-001.md:57–60.
- **Evidence:**
  - (a) The precondition is scoped to the fixture subtree. `require_clean_source` (run.py:722–728) also refuses any modified or untracked file anywhere in the repository (`git status --porcelain=v1 --untracked-files=all`). The current platform worktree has an untracked `specs/024-rtl-verification-studio/egm/amendments/A-001-review/cycle-2/round-4/`, and the fixture-scoped check currently prints `!! examples/rtl-cosim/m55-apb3/tests/__pycache__/`. The commit sequence does not say in which commit such review records land, since the code, provenance and evidence commits are each restricted.
  - (b) qualify does not print a qualificationId line. It prints `Verification receipt: <build>/evidence/<qid>/verification-receipt.json` and `verificationReceiptDigest: …` (run.py:2195–2196).
  - (c) On this host, `.venv/bin/python -m pytest` fails with `ModuleNotFoundError: yaml` from the inherited `PYTHONPATH=/opt/ros/iron/...` and succeeds with `env -u PYTHONPATH`. Whether the environment file clears it was not inspected (outside the allowed read).
- **Recommendation:**
  - State "the whole repository has no modified/untracked file and the fixture has no ignored file; review records are committed before the code commit".
  - Say "printing `Verification receipt: …/evidence/<qid>/verification-receipt.json`".
  - Either prefix command 3 with `env -u PYTHONPATH` or state that the environment file unsets it.

### C2R4-I-08 — Nit — Studio's native verification inputs are not bound to variables

- **Location:** A-001.md:14 (environment file), :62.
- **Evidence:** Both Studio test files skip unless `RTL_BUNDLE` and `RTL_TRUST_CANDIDATE` are set (owner test :40–41; integration :29–30). A-001's environment file exports only `RENODE_ROOT`, `RVI_ROOT`, `PLATFORM_WT` and `STUDIO_WT`. A-001 names the `m0-final` package, but it does not bind these two variables to that package, and it gives no Studio command.
- **Recommendation:** Add `RTL_BUNDLE=$PLATFORM_WT/build/rtl-verification/bundles/m0-final` and `RTL_TRUST_CANDIDATE=$PLATFORM_WT/build/rtl-verification/bundles/m0-final.trust-candidate.json`.

### C2R4-I-09 — Nit — Provenance and supersession wording

- **Location:** A-001.md:45, :62; run.py:402–406.
- **Evidence:**
  - "inventory entries carry the recomputed sizes and SHA-256 of the changed files" omits that all 26 entries' `sourceRevision` must change to the code commit. `validate_provenance` enforces this (run.py:756), so the error would be caught, but the step is incomplete.
  - "earlier evidence (commit d05ef0fc2)": d05ef0fc2 is the source revision that the earlier receipts qualified (`sourceRevision` in `evidence/rv-t004-m0-native-qualification/verification-receipt.json`). The evidence itself was committed in a372ae839.
  - Step 1 removes `DIRECT_ENVIRONMENT` but does not mention its explanatory comment at run.py:402–406, which would become stale.
- **Recommendation:**
  - "…and every entry's `sourceRevision` becomes the code commit".
  - "evidence for source revision d05ef0fc2 (committed in a372ae839)".
  - "remove the comment block above `DIRECT_ENVIRONMENT`".

## Counts

- Blocker: 0
- Major: 2 (C2R4-I-01, C2R4-I-02)
- Nit: 7 (C2R4-I-03 … C2R4-I-09)
