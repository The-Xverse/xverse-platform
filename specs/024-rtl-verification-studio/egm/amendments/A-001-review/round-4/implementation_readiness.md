# A-001 round 4 — Implementation Readiness Goldfish

Mode: REVIEW. Persona: `egm-implementation-readiness`. Standard: implementation-readiness-standard.md, Zero-Decision Rule.
Target: frozen `reviews/A-001/round-4/target/` (A-001.md, A-001-evidence.json, contracts/runtime-and-evidence.md, contracts/verification-receipt.md, implementation-files.json, design_draft.md, process.py, permissions.py). Read-only context: platform-024 harness (`run.py`, `tests/test_direct_capture.py`, `reference-provenance.json`) and the Studio `renode_verilator` package. I also used git metadata (branch name, whether commit `d05ef0fc2` exists, and the commit log of the evidence directory) only to check literals.

## Consistency checks that passed

- `design_draft.md` SHA-256 is `e048f362…797e`, which matches the amendment header.
- The allowlist has 84 entries. It includes `run.py` (RV-T004), `tests/test_direct_capture.py`, `reference-provenance.json` and the Studio files `services/studio-api/src/xverse_studio/providers/renode_verilator/execution.py` (create, STV-T004/T009) and `tests/contract/test_renode_verilator_owner.py` (create, STV-T004). The evidence paths fall under the generated glob `specs/024-rtl-verification-studio/evidence/**`, and `<build-dir>/child-env` falls under `build/rtl-verification/**`.
- Existing names and values in `run.py` match the amendment:
  - `REQUIRED_CASE_IDS["direct-capture"]` has 7 names, matching the seven `DirectCaptureTests`.
  - `DIRECT_REGRESSION_CASES` has 8 names, so appending 7 gives 15. `check_unittest_result` compares sorted names, so the append order does not matter.
  - `own_children()` exists, and the test module imports `run.py` as `runner`, so `runner.own_children()` is correct.
  - `DirectCaseResult.inspections`, `.cleanup`, `.failure` and `summary()` exist, as does `identity["runId"]`.
  - `"environmentAdditions": DIRECT_ENVIRONMENT` is at L1293, and `{**os.environ, **DIRECT_ENVIRONMENT}` is at L1352. `DIRECT_ENVIRONMENT` is used nowhere else in the harness.
  - The old limitation string is at L430, and `measured_limitations` keeps its position. The new limitation text is 213 characters, under the 256-character provenance and receipt bound.
  - `run_direct_case` parameters are already keyword-only.
- Invalid-capture handling (L1474–1504) records a coded failure, keeps going to `owner.select("completed")` with `stopReason="completed"`, then runs `cleanup()`. `fail()` keeps the first failure. So "proceeds exactly like an invalid capture" is well defined, and the witness tests' `failure == RTL_INSTALLATION_CHANGED` and `cleanup == "released"` assertions can hold.
- `FixedProcessInstallation` (process.py) has `environment: tuple[tuple[str,str],...]`. `installation_digest` is a property that hashes `environment` in order, and `launch()` passes `env=dict(self.environment)`. This matches the contract statement.
- `qualify` requires `--trace-mode`, and `--build-dir` must resolve to `REPO/build/rtl-verification` (L2287). The stated qualify argv satisfies `parse_args`. Because `build_dir` is resolved, the `HOME` and `TMPDIR` paths derived from it are absolute.
- `reference-provenance.json` must name an earlier clean commit that is distinct from the containing commit (`validate_provenance` L744). The two-commit sequence satisfies this.

## Findings

### R4-I-01 — Major — Where the pre-launch child-env steps go in `run_direct_case`, and how far refusal cleanup reaches
- **Location:** A-001.md Implementation step 3 and the pre-launch refusal test bullet. runtime-and-evidence.md "Harness refusal before launch". `run.py` `run_direct_case` L1322–1353.
- **Evidence:**
  - The function already creates directories and files before launch: `work_dir.mkdir()`, then `staging.mkdir()`, then `copy_verified` of firmware.elf and libVtop.so (up to 16 MiB), then the rendered scripts and preseed markers.
  - Neither the amendment nor the contract says where to put the new steps relative to these: create the parent, check the parent rules, `mkdir` `<runId>`, `home` and `tmp`, build the dict, apply `environment_override`, validate.
  - The tests require that "no directory created by the call remains". The contract says "the directories this call created are removed".
  - If the steps go next to `Popen`, where the environment is used, `work_dir` and `staging` are directories this call created. The implementer then has to decide whether to delete them, including their copied binaries, and whether that destroys the per-case work directory the caller expects.
  - The contract also does not say whether a parent `<build-dir>/child-env` created by this call is removed on refusal. Removing it is the literal reading, but it conflicts with the test requirement "leaving `<build-dir>/child-env` as a mode-0700 directory".
  - Failures after child-env creation but before launch have no cleanup rule: `copy_verified` digest mismatch (`RunFailure`), `Popen` raising `OSError`, or a preseed rejection. These would leave `<runId>` behind, and later calls would be refused.
- **Recommendation:** State the exact sequence:
  1. After `need(not own_children(), …)` and before `work_dir.mkdir()`: ensure the parent exists (create it with mode 0700 if absent, never remove it), check the parent rules, create `<runId>`, `home` and `tmp`, build, override, validate.
  2. On refusal, remove only the `<runId>` this call created and return before `work_dir` exists.
  3. Wrap the remaining pre-launch steps through `Popen` so that any exception removes `<runId>` before it propagates.
  4. Say whether the refusal tests call `self.native()`. They need the real build only if the copies happen before validation.

### R4-I-02 — Major — The "empty" directory rule contradicts itself, and the Studio precondition test depends on it
- **Location:** runtime-and-evidence.md "`<child-env>` directory" ("creates all three … they are … empty when the child starts"). The A-001 Studio test `test_child_env_precondition_failure_launches_nothing` ("a non-empty or mode-0755 `<child-env>`"). The harness validator ("`HOME`/`TMPDIR` … meeting the directory rules above").
- **Evidence:**
  - `<child-env>` always contains `home` and `tmp`, so the rule that "all three" are empty can never hold for `<child-env>` itself.
  - The implementer has to invent the real predicate. One option: `<child-env>` contains exactly `{home, tmp}` and both are empty. Another: only `home` and `tmp` must be empty.
  - The implementer also has to decide what "non-empty `<child-env>`" means in the Studio test: an extra entry beside `home`/`tmp`, or content inside `home`?
  - The Studio and harness checks must agree, because Studio relies on native qualification of "the identical table".
- **Recommendation:** Replace "empty" with an exact predicate. For example: `<child-env>` is a real directory (lstat, not a symlink), its owner is `os.geteuid()`, `S_IMODE == 0o700`, its entries are exactly `{home, tmp}`, and `home` and `tmp` meet the same type, owner and mode checks with no entries. Name which perturbation(s) the Studio test applies, as subcases.

### R4-I-03 — Major — The validator's directory checks overlap two different reason codes
- **Location:** A-001.md step 1 (`verify_closed_child_environment(...) -> None`, raises `RunFailure`). runtime-and-evidence.md "Harness refusal before launch".
- **Evidence:**
  - The validator must check that `HOME`/`TMPDIR` are the expected paths "meeting the directory rules above".
  - The same paragraph says "a validator refusal records `RTL_INSTALLATION_CHANGED`" and "a … `<child-env>` directory rule … failure records `RTL_ARTIFACT_UNAVAILABLE`".
  - The validator raises a single exception type. For example, `HOME` might be the expected path but the directory is now mode 0755 or non-empty. The implementer has to decide both which code applies and how the caller tells the cases apart.
  - The existing harness already uses `"RTL_X: …"` message prefixes (`_coded`, `str(error).split(":", 1)[0]`), but the amendment does not use them.
- **Recommendation:** Pick one of two fixes:
  - Have the validator raise `RunFailure("RTL_ARTIFACT_UNAVAILABLE: …")` for filesystem-rule failures and `RunFailure("RTL_INSTALLATION_CHANGED: …")` for name, value, enum and grammar failures. The caller records the prefix, as in the existing ready/capture pattern.
  - Or remove the directory rules from the validator, so it only compares paths, and do the directory checks in a separate step mapped to `RTL_ARTIFACT_UNAVAILABLE`.

### R4-I-04 — Major — The re-verification `package` command and the retained evidence set are not executable as written
- **Location:** A-001.md "Required re-verification and retained evidence", first bullet.
- **Evidence:**
  - "the corresponding `package`" gives no argv. `parse_args` and `package()` require `--verification-receipt` and `--output`. `--output` must be a new path outside the fixture and the Renode root, and it also produces a sibling `.trust-candidate.json`.
  - The output location is a decision with downstream effect: "Its `qualify`/`package` result is the only M0 build used downstream", and the M1 trust record is generated from it.
  - The amendment does not say whether the bundle, trust candidate, `verification-receipt.json` and `build-receipt.json` are retained in `rv-t004-m0-final-qualification/`.
  - "sanitized logs" is not defined. The harness already uses the placeholders `${QUALIFICATION}`, `${BUILD}`, `${REPO}`, and the amendment does not refer to them.
  - "the `childEnvironment` records" could mean whole `harness-observations.json` files, from `direct/<case>/` only or also from the regression work directories, or extracted objects.
  - The output of the pytest run is not covered either.
- **Recommendation:**
  - Give the exact command: `python3 examples/rtl-cosim/m55-apb3/run.py package --renode-root "$RENODE_ROOT" --rvi-root "$RVI_ROOT" --build-dir build/rtl-verification --verification-receipt build/rtl-verification/evidence/<qualificationId>/verification-receipt.json --output <fixed path>`.
  - List the retained files by name. A simple rule would be to mirror the existing `rv-t004-m0-native-qualification/` layout (`build-receipt.json`, `bundle-manifest.json`, `summary.json`, …) and add the per-case `harness-observations.json` files and the pytest log.
  - Define "sanitized" as the existing placeholder substitution.

### R4-I-05 — Nit — Cleanup predicate when `result.cleanup` is `None`
- **Location:** runtime-and-evidence.md "Harness cleanup" ("If cleanup is `unknown`, the directory is left in place").
- **Evidence:** On the unexpected-exit paths (L1436–1458, L1478–1482), the `publish_stop=False` watchdog path, and the `finally` safety net (L1510–1522, which records `RTL_CLEANUP_UNKNOWN` but may leave `result.cleanup` as `None`), `cleanup()` is never called. It is unclear whether "cleanup is unknown" means `result.cleanup == "unknown"` or "failure `RTL_CLEANUP_UNKNOWN` recorded".
- **Recommendation:** State the predicate exactly. For example: remove unless `result.cleanup == "unknown"`. The `finally` block's `process.wait()` guarantees the child has exited.

### R4-I-06 — Nit — Where the witness lives and what `summary()` returns on refusal
- **Location:** A-001.md step 4 and the pre-launch test bullet ("witness `unread`").
- **Evidence:** No `DirectCaseResult` attribute is named for the mode or the witness, and the tests do not say how they read "witness". The amendment also does not say whether `summary()["childEnvironment"]` is present and well formed after a refusal. It should be, because `names` and `fixed` derive only from the mode.
- **Recommendation:** Name the attributes, for example `self.trace_mode = "none"` and `self.witness = "unread"` initialized in `__init__`. Make the tests assert `result.summary()["childEnvironment"]["witness"]`.

### R4-I-07 — Nit — Roster assertions refer to a non-existent `summary` variable
- **Location:** A-001.md roster-test bullet (`summary["childEnvironment"]…`).
- **Evidence:** `assert_normal_case` returns `result`, and neither test has a `summary` variable.
- **Recommendation:** Write `result.summary()["childEnvironment"]`, and say whether the assertions go into the shared `assert_normal_case` or into the two tests.

### R4-I-08 — Nit — Parent-directory precondition of `test_child_environment_refuses_preexisting_child_env`
- **Location:** A-001.md pre-existing-directory test.
- **Evidence:** "creates only `<build-dir>/child-env/<runId>`" assumes the parent already exists. The parent only exists if an earlier native test created it, which depends on test order when the regression class runs alone. If the test uses `mkdir(parents=True)`, the parent gets mode 0755 under the usual umask. The test still passes, through the parent-rule path, but every later run is refused.
- **Recommendation:** "If `<build-dir>/child-env` is absent, the test creates it with `mkdir(mode=0o700)`; it never changes an existing parent."

### R4-I-09 — Nit — Details of parsing `/proc/<pid>/environ`
- **Location:** runtime-and-evidence.md "Harness witness after launch".
- **Evidence:** The amendment does not say how to handle the trailing NUL (which leaves an empty final element), an entry without `=`, or the decoding.
- **Recommendation:** Split on `b"\0"` and drop exactly one trailing empty element. Split each entry with `partition(b"=")`; a missing `=` or an empty name counts as `mismatched`. Decode strictly as ASCII; a decode failure counts as `mismatched`.

### R4-I-10 — Nit — `. <env.sh>` is a placeholder
- **Location:** A-001.md re-verification bullet.
- **Evidence:** The command depends on a file whose location is not named, which leaves the selection of the "pinned tools" to the implementer.
- **Recommendation:** Reference where the previous RV-T004 qualification recorded its environment setup, or state the required variables and PATH contents.

### R4-I-11 — Nit — How to regenerate the provenance file
- **Location:** A-001.md commit sequence ("regenerate `reference-provenance.json` … (existing provenance rule)").
- **Evidence:** `run.py` has no generator, only `validate_provenance`. The amendment does not say whether the `limitations` strings ("…RV-T004 qualification sources.") change.
- **Recommendation:** List the edits:
  - Set `successorRevision` and every `files[].sourceRevision` to the code commit.
  - Update `sizeBytes` and `sha256` for `run.py` and `tests/test_direct_capture.py`.
  - Keep `limitations` unchanged.
  - Use `validate_provenance` (run through `qualify`) as the check.

### R4-I-12 — Nit — STV-T004 test observation points and `none`-mode arguments
- **Location:** A-001.md STV-T004 paragraph.
- **Evidence:**
  - `test_fixed_installation_uses_exact_child_environment` needs to reach the constructed `FixedProcessInstallation`. `test_child_env_precondition_failure_launches_nothing` needs places to observe "null launchDigest" and "no child".
  - "non-empty or mode-0755" does not say whether both variants are tested.
  - For mode `none`, the amendment does not say whether Studio passes `run_id=None, nonce=None`, or whether a non-`None` value in `none` mode is ignored or rejected.
  - The amendment does not say that `<child-env>` is created in `cpu-prepare` (it is only implied by "follows the CPU staging directory's existing creation"). The test depends on perturbing `<child-env>` between `cpu-prepare` and `cpu-start`.
- **Recommendation:**
  - Name the run attribute or SDK seam the test reads, for example `launch_binding` captured by patching `FixedProcessInstallation`.
  - Test both perturbations.
  - State `None`/`None` for `none` mode and say whether other values are rejected.
  - State that `<child-env>` is created in `cpu-prepare`.

### R4-I-13 — Nit — Typo in the A-001-edited sentence
- **Location:** contracts/verification-receipt.md L103.
- **Evidence:** "The package member count andallowlist (84 reviewed paths …".
- **Recommendation:** Change it to "and allowlist".

## Counts

Blocker: 0. Major: 4 (R4-I-01, R4-I-02, R4-I-03, R4-I-04). Nit: 9 (R4-I-05 … R4-I-13).
