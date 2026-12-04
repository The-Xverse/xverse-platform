# A-001 cycle 2 round 1: implementation readiness (Goldfish)

**Mode:** REVIEW. **Standard:** implementation-readiness-standard.md (Zero-Decision Rule).
**Target:** `reviews/A-001/cycle-2/round-1/target/` (A-001.md, A-001-evidence.json, contracts/runtime-and-evidence.md §"Closed child environment (amendment A-001)" plus the tool-closure sentence and the M2 trace paragraph, verification-receipt.md, rtl-source-identity.md, implementation-files.json, design_draft.md for context, process.py, permissions.py).
**Read-only context:** platform-024 `examples/rtl-cosim/m55-apb3/` (run.py, tests/test_direct_capture.py, reference-provenance.json); studio-002 `renode_verilator/` package and the two STV-T004 test files.

## Verified as stated (no finding)

- `design_draft.md` SHA-256 is `e048f362…797e`, matching the amendment.
- All names cited in run.py exist with the stated meaning: `DIRECT_ENVIRONMENT` (line 407) and the `{**os.environ, **DIRECT_ENVIRONMENT}` merge (line 1352); `REQUIRED_CASE_IDS["direct-capture"]` has 7 names matching the seven `DirectCaptureTests` methods; `DIRECT_REGRESSION_CASES` has 8 names, so adding 7 gives 15, and `check_unittest_result` compares sorted lists, so order is ignored. Also present: `DirectCaseResult.stop_reason`, `.cleanup`, `.inspections`, `.summary()` with the `"environmentAdditions": DIRECT_ENVIRONMENT` entry, the module-level `own_children()`, the nested `terminate_for(reason)` closure, `INTENT_FAILURES["result-invalid"]`, `identity["runId"]` from `derive_identities`, the coded-message convention `result.fail(str(error).split(":", 1)[0])`, and the `BUILD_LIMITATIONS` entry about `DOTNET_EnableDiagnostics=0`. No other reader uses `environmentAdditions` or `DIRECT_ENVIRONMENT`.
- The CLI matches commands 1 and 2. `qualify` needs `--trace-mode none`. `qualify` and `package` need `--build-dir` to resolve to `build/rtl-verification`. `package` needs `--verification-receipt` at `<build>/evidence/<qid>/verification-receipt.json`, an existing output parent (hence the `mkdir -p`), and an output that does not exist yet. It writes `<output>.trust-candidate.json` next to the bundle.
- Standalone pytest uses `RENODE_ROOT`/`RVI_ROOT` and the default build dir `REPO/build/rtl-verification`, so command 3 can run native cases after command 1.
- The allowlist (84 files plus `generatedOutputGlobs`) covers run.py, test_direct_capture.py, reference-provenance.json, the three Studio files, and both evidence trees.
- `FixedProcessInstallation.launch` passes `env=dict(self.environment)`, and `installation_digest` hashes the environment tuple in order, as the contract says.

## Findings

### C2R1-I-01: Major. The TMPDIR closure-check failure has no reason code and no test
- **Location:** runtime-and-evidence.md, tool-closure sentence ("any other count or digest fails the case"); A-001.md Implementation steps 3 and 5; test list.
- **Evidence:** The contract and amendment say a wrong file count or digest "fails the case" but never name the `RunFailure`/`result.fail` code. run.py has no matching code today; its vocabulary is `RTL_CLEANUP_*`, `RTL_DIRECT_CHILD_OR_LISTENER`, `RTL_RESULT_*` and others. The amendment adds `RTL_INSTALLATION_CHANGED` and `RTL_ARTIFACT_UNAVAILABLE` for other purposes. It also leaves two questions open:
  - Is the check applied (first-wins) on every path, including never-launched and early-stopped children, where 0 files is expected?
  - Is it skipped on those paths?

  No regression test covers a count or digest mismatch, and no seam exists to inject one. The positive tests only cover the success value.
- **Recommendation:**
  - Name the code (for example `RTL_INSTALLATION_CHANGED`).
  - State that it is recorded with `result.fail` (first-wins) after release on every path where a child was launched, and that it is skipped when none was launched.
  - Add a regression test with its seam, for example a `tmp_inventory` override or a monkeypatched `EXTRACTED_RUNTIME_LIBRARY_SHA256`, that asserts the code. Add the test to `DIRECT_REGRESSION_CASES`.

### C2R1-I-02: Major. "Any exception before the child exists records that code" has no defined code or scope
- **Location:** runtime-and-evidence.md "Harness order and refusal"; A-001.md step 3.
- **Evidence:**
  - For a non-refusal exception, "that code" has no referent. Examples: `subprocess.Popen` raising `OSError`, the `renode-output.log` open failing, or a `RunFailure` without a code prefix such as `need(...)` "already has child processes".
  - Today every pre-`Popen` exception in `run_direct_case` propagates to the caller. That includes `work_dir.mkdir()`, `copy_verified`, and `render_template` grammar failures. The text could mean only the window from `<child-env>` creation to `Popen` is now converted into a returned result, or that the whole pre-launch region is. The two readings change test behaviour, because existing callers expect exceptions.
- **Recommendation:**
  - Bound the window explicitly, for example from the `<child-env>` creation call to `Popen` returning.
  - Give the mapping: a coded `RunFailure` keeps its prefix; `OSError` from `Popen` or the log open maps to `RTL_ARTIFACT_UNAVAILABLE`, or is re-raised after `<child-env>` removal. Pick one.
  - State that exceptions before `<child-env>` creation still propagate unchanged.

### C2R1-I-03: Major. STV-T004 re-verification cannot be run as written
- **Location:** A-001.md "Required re-verification", STV-T004 paragraph; Terms "Environment file".
- **Evidence:**
  - Both Studio test files skip unless `RENODE_ROOT`, `RTL_BUNDLE`, `RTL_TRUST_CANDIDATE` and `PLATFORM_WT` are all set (`ENV`/`pytestmark`/`REQUIRES`). The Terms say env.sh exports only `RENODE_ROOT`, `RVI_ROOT`, `PLATFORM_WT` and tool paths.
  - The amendment gives no exact argv: no interpreter, no cwd, no pytest options.
  - It does not bind `RTL_BUNDLE`/`RTL_TRUST_CANDIDATE` to the final successor's `build/rtl-verification/bundles/m0-final` and `m0-final.trust-candidate.json`. Without that binding, a stale pre-A-001 bundle may be used, which contradicts "trust record … generated from the final successor only".
  - It does not say STV-T004 must run after RV-T004 step 2.
  - It gives no no-skip pass criterion; RV-T004 command 3 has one.
  - It does not name the evidence files to write under `evidence/studio/002-hardware-verification/stv-t004/`.
- **Recommendation:** Give the exact command, cwd and environment bindings, including `RTL_BUNDLE`, `RTL_TRUST_CANDIDATE` and any operator trust-record selection step. Add the dependency on RV-T004 step 2, "all pass, no test skipped", and the retained file names and summary fields.

### C2R1-I-04: Major. Studio seam changes are not reconciled with the existing STV-T004 code and fixtures
- **Location:** A-001.md STV-T004 paragraph; contract "Studio" rules ("cpu-start re-checks … immediately before constructing FixedProcessInstallation"; null launchDigest on failure).
- **Evidence (studio-002):**
  - The existing A-001 seam is `create_child_env_directory(cpu_anchor, cpu_directory)`, which uses descriptor anchoring under `create_directory(self.runtime_root, …)`. The amendment instead names `prepare_child_env(cpu_staging: Path) -> Path` and `check_child_env(child_env: Path) -> None`. It does not say whether the stub is replaced or renamed, or whether the new functions keep the anchor.
  - `_prepare_cpu` constructs `FixedProcessInstallation` in cpu-prepare and puts `launchDigest` in the cpu-prepare `PhaseReceipt`. `facts()["launchDigest"]` is non-null as soon as `launch_binding` is set. The required "cpu-start failure → null launchDigest" therefore means moving construction (and `launch_binding`) to cpu-start and dropping `launchDigest` from the cpu-prepare observation bytes. The amendment does not instruct either change.
  - Both `fake_child` fixtures (contract and integration) monkeypatch `execution.create_child_env_directory` and `execution.closed_child_environment`, and pass `FAKE_MODE`/`FAKE_DELAY`/`FAKE_COPY` to the child through its environment. After A-001:
    - The renamed seam makes `monkeypatch.setattr` raise.
    - A `check_child_env` in cpu-start would reject the never-created `directory / "child-env"`.
    - The closed environment cannot carry the `FAKE_*` settings unless the test keeps overriding `closed_child_environment`. That override also makes `test_fixed_installation_uses_exact_child_environment` tautological if the test uses the fixture.

    About 20 fake-child tests depend on this. The amendment also leaves the gate artifacts unaddressed: `test_child_environment_is_gated_pending_a001`, `test_pending_a001_cpu_prepare_refuses_before_any_launch`, and the `PENDING_A001` skips on the three native integration tests.
- **Recommendation:** State the following:
  1. The replacement of the stub and its anchor or no-anchor creation method.
  2. That `FixedProcessInstallation` construction moves to cpu-start after `check_child_env`, and the resulting cpu-prepare and cpu-start receipt contents.
  3. The fake-child fixture rule. For example: keep patching `closed_child_environment` to append `FAKE_*` to the real table, or pass the mode through a file. Also say whether `prepare_child_env` and `check_child_env` stay real in fixtures.
  4. How the new exact-environment test avoids the fixture override.
  5. Removal or conversion of the gate tests and the `PENDING_A001` marks.

### C2R1-I-05: Major. The sanitization rule for retained evidence is incomplete
- **Location:** A-001.md "Retain in … rv-t004-m0-final-qualification/".
- **Evidence:**
  - Only `<REPO>`, `<BUILD>` and `<RENODE_ROOT>` are defined.
  - Retained files will also contain other host paths:
    - `RVI_ROOT`: it appears in the summary.json argv arrays (`--rvi-root "$RVI_ROOT"` expanded), in command logs and possibly in build-receipt.json.
    - The Python interpreter and tool paths: qualify itself uses `${PYTHON}` and `${TOOL:*}` placeholders.
    - pytest output from command 3, which can show `/tmp/direct-capture-*` tempdirs and the `.venv` path.
  - qualify already writes `${REPO}`/`${BUILD}`/`${RVI_ROOT}` placeholders in its own records, and the amendment does not say whether those stay or are rewritten to `<…>`.
  - The implementer must decide each of these. That conflicts with the public-safety rule.
- **Recommendation:** Give a complete prefix list, at least adding `<RVI_ROOT>`, the interpreter and `.venv`, and the temp dir. State that existing `${…}` placeholders stay untouched. Say whether argv arrays are recorded with the literal `"$RENODE_ROOT"` variables or expanded and sanitized.

### C2R1-I-06: Nit. Witness for a child that has already exited but is not yet reaped
- **Location:** contract "Harness witness".
- **Evidence:** For a zombie, `/proc/<pid>/environ` reads as `b""` and does not raise. The literal parse yields `[]`, so the witness is "readable but different", giving `mismatched` and `RTL_INSTALLATION_CHANGED`. The contract wants `unread` without an environment failure for an exited child.
- **Recommendation:** After the read, if `process.poll() is not None`, classify as `unread` without failure, whatever the bytes are.

### C2R1-I-07: Nit. Provenance update wording is narrower than the contract rule
- **Location:** A-001.md commit sequence (2).
- **Evidence:** "per-file entries for the two changed files" can be read as updating only those two entries. rtl-source-identity.md requires every `files[].sourceRevision` to equal `successorRevision`, so all 26 entries change. Only two change `sizeBytes`/`sha256`.
- **Recommendation:** Say so explicitly.

### C2R1-I-08: Nit. "New `DirectRecipeRegressionTests`"
- **Evidence:** The class already exists in test_direct_capture.py, with the 8 current regression tests.
- **Recommendation:** Say "add seven methods to the existing `DirectRecipeRegressionTests`". Also say the work-dir name for each test is free but unique.

### C2R1-I-09: Nit. Retained record details
- **Evidence:** The following are unspecified:
  - The order of `tmpFiles`; sorting by `(sha256, sizeBytes)` is one option.
  - Whether the enumeration is recursive. It must be, given `renode-<pid>/<uuid>.tmp`.
  - How non-regular entries are treated.
  - The initial value of `DirectCaseResult.child_environment`, and what `summary()` emits before creation.
  - Whether `names` and `perRun` hold the table names for the mode or the refused tuple's names on a pre-launch refusal.
- **Recommendation:** State each choice.

### C2R1-I-10: Nit. Ordering with `terminate_for`
- **Evidence:** `terminate_for("result-invalid")` calls `result.fail("RTL_RESULT_INVALID")`. The tests expect `RTL_INSTALLATION_CHANGED`, which works only if `result.fail("RTL_INSTALLATION_CHANGED")` runs first, as in the `validate_ready` path. The witness must also sit inside the existing `try`, after `terminate_for` is defined, so that `finally` runs.
- **Recommendation:** State both.

### C2R1-I-11: Nit. `vcd` and input-validation details
- **Evidence:** The harness and Studio `closed_child_environment`/validator must implement `vcd` now, but the run-ID grammar ("`<Id>`") is not given as a regex here. The behaviour for a non-`None` `run_id`/`nonce` in `none` mode, or an invalid mode, is unspecified. So is the exception type for Studio's pure function and the `_fail(code, reason)` reason strings for Studio's `RTL_ARTIFACT_UNAVAILABLE`.
- **Recommendation:** Give the regex, the refusal behaviour and the reason literals.

### C2R1-I-12: Nit. Evidence packaging details
- **Evidence:**
  - qualify prints `Verification receipt: <path>`, not a qualificationId line; `<qid>` must be parsed from that path.
  - The `summary.json` key names are undefined, and so is where the original and sanitized SHA-256 values are recorded.
  - "qualification command logs" does not say whether it means the `evidence/<qid>/` command logs, the console output of commands 1 and 2, or both.
  - "each direct case's harness-observations.json" does not say whether it means only `direct/{poll-and-irq,irq-disconnected}` or every work dir.
  - The commit sequence has no step (4) committing the retained evidence and `SUPERSEDED.md`.
- **Recommendation:** Specify each.

### C2R1-I-13: Nit. Studio native test mechanics
- **Evidence:** The amendment does not say how the test reliably catches the live child: the window between "running" and owner stop is short, and the existing `_native_run` samples once. It also does not define the "listening" test for `/proc/net/unix`; the harness uses the `0x10000` flag, and TCP uses state `0A`. The expected table path must be derived from `binding._owner.staging_root / <runId> / "cpu" / "child-env"`.
- **Recommendation:** State a polling thread from launch (or a hold), the exact listening predicates, and the expected-path derivation.

## Counts

Blocker: 0. Major: 5 (C2R1-I-01 to C2R1-I-05). Nit: 8 (C2R1-I-06 to C2R1-I-13).
