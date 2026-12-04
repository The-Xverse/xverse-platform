# A-001 round 2 — Implementation Readiness Goldfish

**Mode:** REVIEW. **Target:** `reviews/A-001/round-2/target/` (A-001.md successor 2, A-001-evidence.json, contracts/runtime-and-evidence.md, contracts/verification-receipt.md, implementation-files.json, design_draft.md as context, src/xverse/maestro/execution/process.py).
**Read-only context:** platform worktree `platform-024` committed `HEAD a104d90bf` (run.py and tests/test_direct_capture.py; the uncommitted working-tree edits by another author were consulted only to understand dependencies, not judged). Studio worktree `studio-002` committed `HEAD 213616ca` (STV-T002). Its uncommitted STV-T003 files were ignored. Studio tests were run read-only against a `git archive` of HEAD in a scratch directory.
**Standard:** Zero-Decision Rule (implementation-readiness-standard.md).

## Literals verified consistent

- `design_draft.md` SHA-256 = `e048f362…bcb3797e` (matches the stated value).
- The installed SDK `xverse_xdl/profiles/rtl-verification-v1.schema.json` SHA-256 = `44837f31…0cd08abcc2`, and `$id` = `https://xverse.io/profiles/rtl-verification/v1/schema.json`. Both match the config record and test case 1.
- `examples()` order is `reference-process-control … m55-rtl-reference, reference-live-target`. The `m55-rtl-reference` example has name `M55 + RTL reference`, provider `renode.verilator`, and six JSON documents with no `sha256:` text. This matches test case 2.
- Studio and the pinned CLI both report `valid=False` with exactly the six `(code, xdl/deployment.xdl.json, /spec/artifacts/{0,1,2}/{sourceRef→FORMAT, digest→INVALID})` tuples. Studio uses `location.documentId`; the CLI uses an absolute `location.source`. This matches the `test_model_roundtrip.py` edit.
- `test_profiles.py` line 19 (`== 7`), the `sources` dict and the `expected_maturity` expression are exactly as quoted, and the registry already maps the rtl namespace to `prototype`.
- `implementation-files.json` has 89 entries: 84 plus five `amendment: "A-001"` Studio rows, and the config row is tagged.
- Checker: the seventh record's `scope` follows the existing `index != 3` rule. The five selected XDL file hashes at the installed `ba3439a7` equal the baseline table. `ba3439a7` descends from `7e6f91e3`, and only `xdl/profiles/rtl-verification-v1.*` differ under `src`/`xdl`.
- At HEAD, run.py contains `DIRECT_ENVIRONMENT`, `"environmentAdditions"` in `DirectCaseResult.summary()`, and the quoted limitation sentence. The roster tests `test_positive_two_phase_and_stop` and `test_negative_two_phase_and_stop` exist in `DirectCaptureTests`.
- `FixedProcessInstallation.launch` uses `env=dict(self.environment)`, and `installation_digest` hashes the environment tuple, as the contract states.

## Findings

### A001-R2-I-01 — Blocker — Studio edit scope and allowlist omit further existing tests that STV-T001 already breaks
- **Location:** A-001.md Trigger 3 ("three existing Studio checks"), §4 ("allowlist becomes 89 paths"), and Required re-verification (RV-T001/STV-T010/RV-T006 "unchanged Linux regression ledger").
- **Evidence:** I ran these read-only at Studio HEAD `213616ca`, with the committed STV-T001 and the interim SDK `ba3439a7` installed. The following existing tests fail. They pass at the pre-STV-T001 commit `d1bfbe04`, and none of them is allowlisted:
  - `tests/integration/test_project_import.py::test_prepared_examples_preserve_bytes_scope_and_provider_admission[m55-rtl-reference]` fails with `KeyError: 'renode.verilator'`. Its hard-coded `declared` provider map has no entry for the new example.
  - `tests/integration/test_project_inspection.py::test_explicit_dependency_import_verifies_declared_locks_and_sidecars` (line 117) fails because the lock map has the extra item `io.xverse.verification.rtl: admitted`.
  - `tests/integration/test_deployment_variants.py::test_http_profile_locks_and_catalog_are_revisioned_and_inert` (line 117) fails because the profile-id set has the extra item `io.xverse.verification.rtl`.
  - Latent: `tests/integration/test_communication_projections.py::test_resolution_uses_its_own_flow_list_and_evidence_refs_stay_unchanged` runs `assert compiled["valid"]` for every example, so `m55-rtl-reference` (valid=False) will fail it. Today a failure that predates STV-T001 masks this (`autoverse-fault-assessments` returns `PROFILE_UNRESOLVED`, which also happens at `d1bfbe04`).
  - The e2e catalog specs (`tests/e2e/catalog-wizard.spec.ts` and others) were not run; they may encode catalog counts as well.
- **Impact:** The final-candidate regression ledger cannot pass inside the 89-path allowlist. The implementer would have to decide alone which assertions to change and how, which is exactly what this amendment exists to settle for the other three checks.
- **Recommendation:** Add these test paths to the allowlist with exact edits:
  - `test_project_import.py`: the `renode.verilator` row of `declared`, with its scope/maturity literals.
  - `test_project_inspection.py` and `test_deployment_variants.py`: add the rtl namespace to the expected literals, with its expected lock status.
  - `test_communication_projections.py`: decide whether to skip `m55-rtl-reference` by id, or assert invalid plus the expected refusal.

  Then re-run the complete Studio Python and e2e ledger against the interim pin, and record that the set is closed.

### A001-R2-I-02 — Major — `run_direct_case` lacks the inputs the amendment requires; `caseRunId` and parent directories are undefined
- **Location:** A-001.md §2 bullet 2; runtime-and-evidence.md "Private child-env directory" (harness path `<build-dir>/child-env/<qualificationId>/<caseRunId>/`).
- **Evidence:**
  - At HEAD, `run_direct_case(*, renode_root, build_dir, case_id, identity, work_dir, templates, publish_stop, after_capture, watchdog_wait_seconds)` receives no qualificationId and no trace mode.
  - `identity` holds `runId` (`nq-run-<64hex>`) but not qualificationId. The trace mode lives in `inputs["traceCapability"]` / `args.trace_mode`.
  - `caseRunId` is defined nowhere: not in the Terms, not in the contract, not in the code.
  - The tests call `run_direct_case` directly (`DirectCaptureTests._run`), so any signature change affects them.
- **Impact:** The implementer must invent:
  - new keyword parameters, or a way to derive the values;
  - which string `caseRunId` is (`identity["runId"]`? the case id? a fresh value?);
  - how `<build-dir>/child-env/` and `<build-dir>/child-env/<qualificationId>/` are created (mode, `exist_ok`, lstat checks) and whether they are removed afterwards. As written, empty per-qualification directories accumulate.
- **Recommendation:** Give the exact new signature (for example `qualification_id: str, trace_mode: str` keyword-only), define `caseRunId := identity["runId"]` (or whatever is intended), specify parent creation (mode `0700`, `exist_ok=True`, no symlink) and the parent-removal policy, and list the test call sites to update.

### A001-R2-I-03 — Major — Harness refusal, creation-failure and witness-mismatch outcomes are not concrete, and the refusal tests have no defined seam
- **Location:** A-001.md §2 (`test_child_environment_refuses_*`, "each asserting no process was launched"); runtime-and-evidence.md "Validation and refusal" ("the harness fails the case with the same reason text") and "Runtime witness" ("fails the case unless…").
- **Evidence:**
  - Harness failures are recorded as a bare code in `DirectCaseResult.failure`, parsed from `RunFailure` text with `split(":",1)[0]`. "Same reason text" could mean `failure == "RTL_INSTALLATION_UNAVAILABLE"`, a raised `RunFailure("RTL_INSTALLATION_UNAVAILABLE: child-environment")`, or something else. The detail would be lost in the first case.
  - Exclusive creation of an already existing `<child-env>` (the "pre-existing non-empty" case) fails before the validator runs, and no code is given for that failure.
  - No failure code is given for a `/proc/<pid>/environ` mismatch, or for a failed read (OSError or early exit). The child has already launched at that point, so `RTL_INSTALLATION_UNAVAILABLE` ("before acquisition") does not obviously apply.
  - The single builder can never produce extra, missing or wrong entries, and creation always yields mode `0700`. The four refusal tests therefore need one of the following, and the amendment does not choose:
    - a seam that injects a bad environment or directory between build and validate, for example monkeypatching `runner.closed_child_environment` or `subprocess.Popen`, or a new parameter;
    - or calling `verify_closed_child_environment` directly, which makes "no process was launched" vacuous.
  - These tests also launch nothing, yet the class they are placed in (`DirectRecipeRegressionTests`, see I-05) is a native-context class that skips without Renode.
- **Recommendation:**
  - State the exact harness outcome for each failure point:
    - validator refusal: for example `result.failure == "RTL_INSTALLATION_UNAVAILABLE"`, with a retained detail field name and value;
    - creation failure;
    - witness mismatch: a code from the existing vocabulary;
    - witness read failure.
  - State whether the cleanup and removal path runs in each case.
  - Name the injection seam the tests use and the exact assertion for "no process launched" (for example a patched `subprocess.Popen` that records zero calls).
  - Say whether these tests run without the native context.

### A001-R2-I-04 — Major — `childEnvironment` record shape and the roster-test witness observable are unspecified
- **Location:** A-001.md §2 bullets 3 and 5; runtime-and-evidence.md "Runtime witness".
- **Evidence:**
  - "The sorted names with the fixed value, the trace mode, and the literal placeholders" can be a JSON object `{name: value|placeholder}`, a list of `[name, value]` pairs, or `{names, fixed, traceMode, home, tmp}`.
  - For `vcd`, it is unclear whether `XVERSE_TRACE_RUN_ID` and `XVERSE_TRACE_NONCE` appear (with which placeholder) or are omitted because they are "retained elsewhere".
  - The roster tests must "assert that witness", but nothing says where the witness result is exposed: a new `DirectCaseResult` attribute, a `childEnvironment`/`environWitness` key in `summary()`, or a boolean.
  - Nothing says whether the `/proc` comparison is order-sensitive (the environ block order follows dict insertion) or compares mappings.
- **Recommendation:**
  - Give the exact `harness-observations.json` fragment for `none` and for `vcd`, for example `"childEnvironment": {"DOTNET_EnableDiagnostics":"0","HOME":"<child-env>/home","TMPDIR":"<child-env>/tmp","XVERSE_TRACE_MODE":"none"}`.
  - Name the result attribute and key that the roster tests assert, with literal expected values.
  - State the comparison semantics: parse NUL-separated `K=V` entries into a mapping, require no duplicates, and require equality with the validated dict.

### A001-R2-I-05 — Major — The amendment depends on `DirectRecipeRegressionTests` and separate regression execution, which are absent from the committed base
- **Location:** A-001.md §2 ("add non-roster regression tests in `DirectRecipeRegressionTests`"), Required re-verification RV-T004 ("roster plus regression tests").
- **Evidence:**
  - At committed platform HEAD `a104d90bf`, `test_direct_capture.py` has only `DirectCaptureTests`.
  - `qualify` runs `test_direct_capture.py` as a whole module (`unittest_main` → `loadTestsFromModule`), and `check_unittest_result` requires `sorted(names) == sorted(REQUIRED_CASE_IDS["direct-capture"])`.
  - Adding any test class to that module at HEAD therefore makes `qualify` fail.
  - The `--test-class` selection and the separate regression command exist only as uncommitted working-tree edits by another author.
  - The amendment names neither the base it applies to nor this prerequisite. It also says nothing about the command id or retention location of the separate regression run (verification-receipt.md only says regression tests "may be run and retained separately").
- **Recommendation:** Either declare the base precisely (the successor that introduces `DirectRecipeRegressionTests` and `--test-class`, by commit or allowlisted change), or specify those changes here. That means the `unittest_main --test-class` option, the qualify invocation of `DirectCaptureTests` only, and the separate regression command's id, argv, and retained path under `specs/024-rtl-verification-studio/evidence/`.

### A001-R2-I-06 — Major — The `reference-provenance.json` regeneration step is omitted
- **Location:** A-001.md §2 ("existing RV-T004 allowlisted files only": run.py and tests), Required re-verification RV-T004.
- **Evidence:**
  - `validate_provenance` requires that the `files` inventory of `examples/rtl-cosim/m55-apb3/reference-provenance.json` equals the current committed fixture inventory, with each entry's sha256 matching the blob at `successorRevision`.
  - `successorRevision` must be an earlier clean ancestor commit, distinct from the containing commit.
  - Editing run.py and tests/test_direct_capture.py therefore requires a two-commit sequence: commit the source changes, then update the provenance inventory and `successorRevision` in a following commit. Otherwise `qualify` and `package` refuse.
  - The amendment's Terms acknowledge that constants are "bound by" this inventory, but no step or file names the update.
- **Recommendation:** Add `reference-provenance.json` (already allowlisted for RV-T004) to §2, together with the exact commit sequence and the fields to regenerate.

### A001-R2-I-07 — Major — The Studio refusal has no defined carrier for "detail `child-environment`", and the Studio tests have no defined path to `cpu-start`
- **Location:** A-001.md §3; runtime-and-evidence.md "Validation and refusal" and "Basis and limits" ("adds no receipt, manifest, schema or HTTP field and no reason code").
- **Evidence:**
  - Studio's `Problem(code, message, status, **details)` takes arbitrary detail keys, and the refusal happens inside a Maestro lifecycle phase. Per the contract, runtime reasons go to "retained run outcomes", not to an HTTP Problem.
  - Nothing names the key (`detail`? `reason`? `diagnostic`?) or the retained-outcome field that carries `child-environment`. Since the amendment forbids new fields, the existing field must be named.
  - The tests in `tests/contract/test_renode_verilator_preparation.py` must assert "null launchDigest and no child". That requires driving `cpu-prepare` → `cpu-start`, with a real enrolled installation or a fake, plus a seam to inject an extra, missing or wrong entry (same problem as I-03).
- **Recommendation:** Name the exact existing field and value that carry `RTL_INSTALLATION_UNAVAILABLE` + `child-environment` in both the run outcome and any Problem. Specify the test fixture (fake installation or real enrollment), the injection seam, and the exact assertions (`provenance.launchDigest is None`, zero `FixedProcessInstallation.launch` calls).

### A001-R2-I-08 — Major — Studio `<provider staging root>`, cleanup ownership and task/file mapping are undefined
- **Location:** A-001.md §3; runtime-and-evidence.md line 90; implementation-files.json rows for `execution.py` (STV-T004/T009), `preparation.py` (STV-T003) and `tests/contract/test_renode_verilator_preparation.py` (STV-T002/T003).
- **Evidence:**
  - `<provider staging root>` appears only in the A-001 text. Its location relative to the "fresh private command staging directory" (the cwd that contains `capture.py`/`run.resc` and, in vcd, the trace files) and to the Studio data root that STV-T007 retention, backup and recovery enumerate is never defined.
  - It is unspecified which phase's cleanup callback removes `child-env`: `cpu-start` after `OwnedChild.stop` returns released, or `cpu-prepare` staging cleanup. The ordering against staging removal is also unspecified.
  - §3 places the builder and validator in `execution.py` (STV-T004), the directory creation in `cpu-prepare` (STV-T003, `preparation.py`?), and all five tests in a file assigned only STV-T002/T003. None of those rows carries the A-001 tag.
  - The STV-T007 assertion names no test file or test name.
- **Recommendation:**
  - Define `<provider staging root>` as an exact path and its relation to the command cwd and to the retention/backup inventories.
  - Name the cleanup callback and the order of removal.
  - Assign each §3 item to one task and file.
  - Add STV-T004 and the A-001 tag to the affected allowlist rows.
  - Name the STV-T007 test(s). Consider also asserting exclusion while the directory is retained after a release `unknown`, since after a normal run it is already removed.

### A001-R2-I-09 — Major — Several `test_rtl_blueprint.py` cases need inputs the implementer must design
- **Location:** A-001.md §4, `test_rtl_blueprint.py` cases 3, 5, 6, 8.
- **Evidence:**
  - Case 5 depends on "the contract's `m1-one-synthetic-build` example tuple". That contract is not in the target, and the amendment does not name it or give the values. The case does not say which trace mode applies to "both cases", or which "two packaged profile schemas" are passed to the CLI (the Studio adapter passes seven).
  - Case 6 does not give the Deployment and Scenario PUT bodies, or what "a description edit" changes.
  - Case 3 does not say whether the project is created through HTTP (`blueprintRef`) or the service, or which inspection and preflight endpoints are used.
  - Case 8 gives no edit mechanism (semantic-edit API? document PUT?) and no expected refusal code or status.
- **Recommendation:** Inline the literal tuple or give its exact file and pointer, and fix the trace mode and the CLI schema arguments. Give the PUT bodies, endpoints and expected status/code for cases 3, 6 and 8.

### A001-R2-I-10 — Nit — The `diagnostic_sites` helper does not fit the existing `identities()`/`cli()` structure
- **Location:** A-001.md §4, `test_model_roundtrip.py`.
- **Evidence:** `identities()` discards both reports, keeping only `codes`. `cli()` does not return its `mkdtemp` root, which is needed to relativize `location.source`.
- **Recommendation:** State the helper signature (for example `diagnostic_sites(report, root=None)`) and how the reports and root are obtained.

### A001-R2-I-11 — Nit — The `baseline.md` "same commit" rule is already violated for the interim pin, and two retained sentences are no longer clearly true
- **Location:** A-001.md §4, `baseline.md`.
- **Evidence:**
  - Studio commit `613fed7c` moved `PLATFORM_REVISION` to `ba3439a7` without `baseline.md`; the checker currently fails `XDL_LOCK_ADAPTER_REVISION_DRIFT`. The rule as written can only be met for the interim pin by a follow-up commit or a history rewrite.
  - After replacement, "Platform library source, schemas, protocols and CMake are unchanged from 12615d4" and "ADR-0034 records this successor admission" sit beside a candidate that adds a schema and that ADR-0034 does not cover.
  - The target sentence is line-wrapped across three lines.
- **Recommendation:** Say "a follow-up commit for the already-committed interim pin", and either reword those two sentences or state why they remain true.

### A001-R2-I-12 — Nit — Builder contract details are left implicit
- **Location:** A-001.md §2 and §3 signatures.
- **Evidence:**
  - It is unspecified whether `closed_child_environment` and `verify_closed_child_environment` must reject, or ignore, a non-None `run_id`/`nonce` in mode `none`.
  - The harness signature returns `dict[str, str]`, but `FixedProcessInstallation.environment` must be a sorted `tuple[tuple[str, str], ...]`. The place where the Studio conversion happens is not stated.
- **Recommendation:** State the `none`-mode argument rule and the conversion point.

### A001-R2-I-13 — Nit — Truncated digests and contract typos
- **Location:** A-001.md §4 case 4; runtime-and-evidence.md line 128 ("theproduction allowlist"); verification-receipt.md line 103 ("andallowlist").
- **Evidence:** Two truncated suffixes have 5 hex characters (`…1bda0`, `…eb30a`) while the others have 6. The full values live in `contracts/reference-xdl/static-validation.json`, which is outside this target, so they could not be checked here.
- **Recommendation:** Inline the full 64-hex values or truncate consistently, and fix the spacing.

## Counts

Blocker: 1 · Major: 8 · Nit: 4 (total 13)
