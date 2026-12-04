# Implementation Readiness Review: A-001 (successor 3) and A-002, round 3

**Reviewer:** Implementation Readiness Goldfish (fresh context; REVIEW mode).
**Standard:** `implementation-readiness-standard.md` (Zero-Decision Rule, file boundary, actionable steps, test plan).
**Frozen target:** `reviews/A-001/round-3/target/` (A-001.md, A-002.md, A-001-evidence.json, the three contracts, implementation-files.json, design_draft.md, SDK `process.py`).
**Read-only sources:** platform harness `worktrees/platform-024/examples/rtl-cosim/m55-apb3/` at `065376f85`; Studio worktree `worktrees/studio-002` at HEAD `01b0794d` (clean). The amendment says its measurements were taken at `213616ca`; the only commit after that is STV-T003 (`01b0794d`).

**Method.** I read both amendments and the contract subsection against `run.py`, `tests/test_direct_capture.py` and the SDK `FixedProcessInstallation`/`HostExecutionPermit`. For A-002 I extracted Studio HEAD with `git archive` into `scratch/r3-ir-studio-a002/`, applied E1–E9 exactly as written, wrote E10 as specified, and ran the result with the Studio venv. `PYTHONPATH` pointed at the scratch source so the editable install in the worktree was not used, and bytecode writing was off. The worktrees were not modified.

Measured results:
- E1, E2, E3, E5 and E6 behave as stated. E6's test still fails, but for the pre-existing `PROFILE_UNRESOLVED` reason the amendment already names.
- E7 reproduces records 1–6 byte-identically. Its seventh record matches the E8 literal exactly, including `sha256:44837f31…`.
- All 16 E10 cases pass with every stated literal: schema digest, schema `$id`, catalog order and names, the six error pointers, the preflight code set, and the four plan/semantic digests from both Studio and the pinned CLI.
- E9's precondition `git diff --quiet 7e6f91e3 ba3439a7 -- src cmake CMakeLists.txt proto` exits 0, and `7e6f91e3` is an ancestor of `ba3439a7`.
- Two defects remain after the literal edits: E4's test still fails (R3-I-12), and the checker still fails (R3-I-13).

---

## Findings

### R3-I-01 — A-001 — Major — the regression roster in `run.py` is not updated, so `qualify` fails
- **Location:** A-001 "Implementation" items 1–5 and its `test_direct_capture.py` bullets (five new `DirectRecipeRegressionTests`); `run.py` lines 416–418 (`DIRECT_REGRESSION_CASES`) and 2160–2164.
- **Evidence:** `qualify` runs `--test-class DirectRecipeRegressionTests` and then calls `check_unittest_result(results / "direct-regression.json", DIRECT_REGRESSION_CASES)`. `check_unittest_result` requires `sorted(names) == sorted(roster)`, and otherwise raises "executed tests … differ from the fixed roster". `DIRECT_REGRESSION_CASES` is a closed list of the eight current names. A-001 adds five tests to the class but no step adds them to that list. Following A-001 literally, `qualify --trace-mode none` fails, so the required re-verification and the "final successor" cannot be produced.
- **Recommendation:** Add a sixth `run.py` step that appends exactly the five new test names to `DIRECT_REGRESSION_CASES` (state the resulting 13-name list). Also state that the receipt roster (`REQUIRED_CASE_IDS["direct-capture"]`) stays unchanged.

### R3-I-02 — A-001 — Major — the control flow after a failed `/proc/<pid>/environ` check is a design choice, and no test covers it
- **Location:** A-001 Implementation item 3 ("on mismatch or read error call `result.fail(...)`, set witness `mismatched`/`unread`, and continue through the existing owner stop and cleanup"); contract "Native harness behavior".
- **Evidence:** `run_direct_case` has two existing patterns, and the amendment picks neither:
  - (a) `terminate_for(reason)`, which needs a reason key from `INTENT_FAILURES`. None of the existing keys (`result-invalid`, `ownership-unknown`, …) describes an environment mismatch, and the choice fixes the retained `stopReason`.
  - (b) Record the failure and let the case run to `capture.json` and the normal `completed` stop. This is the pattern used for an invalid capture.

  The two choices produce different `stopReason`, `stop` facts, run time and retained evidence. The witness values `mismatched` and read-error `unread` are not exercised by any listed test. The `environment_override` seam acts before validation, so it cannot reach this branch. A natural injection point would be patching the `/proc` read, as `test_inspection_fails_closed` already does with `Path.read_text`.
- **Recommendation:** State the exact action, for example "call `terminate_for("result-invalid")`; `stopReason` is `result-invalid`; failure stays `RTL_INSTALLATION_UNAVAILABLE`", or name a new reason key. Add one regression test per branch (mismatch, read error) that patches the read and asserts failure, witness, `stopReason` and release. Add both names to the roster from R3-I-01.

### R3-I-03 — A-001 — Major — binding the Studio tuple "into the `HostExecutionPermit`" has no defined mechanism and may need files outside STV-T004
- **Location:** A-001 STV-T004 paragraph ("the tuple bound into the `HostExecutionPermit` and `FixedProcessInstallation`"); contract "`<child-env>` directory", Studio bullet.
- **Evidence:**
  - The installed SDK `HostExecutionPermit` (`xverse/maestro/execution/permissions.py`) has these fields: `permit_id`, `host_binding_digest`, `preparation_digest`, `lifecycle_digest`, `environment_id`, `approval_reference`, `not_before`, `expires_at`, `scope`, `runtime_binding_digest`. None of them holds a per-run environment tuple.
  - `runtime_binding_digest` is compared with the service's `runtime_binding_digest` in `validate`/recovery, so it is service-scoped, not per-run.
  - `preparation_digest` covers `EffectiveConfiguration(private_config_bytes(mapped.private_config), installation_digest)`, built from the XDL mapping in `preparation.py`. It contains no staging path and no environment, and its `installation_digest` is the stable identity, which by contract excludes per-run values.
  - The permit is built in `adapter.py::host_permit`, which is allowlisted for STV-T003 only. `preparation.py` is also STV-T003 only.

  The implementer would have to invent the binding (which field, which preimage), and may have to edit files that are not allowlisted for this task. Only the `FixedProcessInstallation.environment` binding (launchDigest) is concrete.
- **Recommendation:** Either name the exact permit field and the preimage that carries the tuple or `<child-env>`, plus the file and task that change it (and update the allowlist `tasks` if needed), or remove "HostExecutionPermit" from A-001 and the contract. In the second case, state that the tuple is bound only through `FixedProcessInstallation.environment`, so launchDigest is retained in provenance.

### R3-I-04 — A-001 — Nit — cleanup after a pre-launch refusal is unspecified
- **Location:** A-001 item 3; contract "removes `<build-dir>/child-env/<runId>` … after the child is observed exited".
- **Evidence:** If validation refuses after the harness has created `<build-dir>/child-env/<runId>/{home,tmp}` (the extra-entry, missing-entry, wrong-value and wrong-home tests), no child ever exits. Read literally, nothing removes the directory, and it is unclear whether `RTL_CLEANUP_FAILED` applies. The preexisting-path test must not remove a directory the harness did not create. Leftovers sit in `build/rtl-verification/child-env/`. They are harmless because run IDs are unique, but the behavior is still undecided.
- **Recommendation:** State "on refusal after creation, remove the created directory (same rule); never remove a path the harness did not create", or state that it is deliberately left in place.

### R3-I-05 — A-001 — Nit — the stated pytest command does not resolve from the repository root
- **Location:** A-001 "Required re-verification": `pytest examples/rtl-cosim/m55-apb3/tests/test_runner.py tests/test_package.py tests/test_direct_capture.py`.
- **Evidence:** The platform root has `tests/` but no `tests/test_package.py` or `tests/test_direct_capture.py`, so pytest reports "file or directory not found" for the last two. The retained argv is evidence, so it needs to be exact.
- **Recommendation:** Use all three full paths under `examples/rtl-cosim/m55-apb3/tests/`, and state the cwd and the environment (`RENODE_ROOT`/`RVI_ROOT`, or the qualify context) under which the native cases must not skip.

### R3-I-06 — A-001 — Nit — the regression-test oracle names a "direct-children list" that does not exist
- **Location:** A-001 regression-test bullet ("the harness's direct-children list stays empty").
- **Evidence:** `run.py` has `own_children()`, `result.orphans` and `result.inspections[*].childPids`, but no "direct-children list". On a pre-launch refusal, `run_direct_case` returns before the `try/finally`, so `harness-observations.json` is not written and `result.orphans`/`inspections` are never populated.
- **Recommendation:** Say "`runner.own_children() == []` after the call and `result.inspections == []`". State whether `harness-observations.json` must be written on refusal.

### R3-I-07 — A-001 — Nit — the `environment_override` calling convention is open
- **Location:** A-001 Implementation item 2.
- **Evidence:** "a callable applied to the built dict" does not say whether it returns a new dict or mutates the one it receives. The five tests depend on this.
- **Recommendation:** Specify, for example, `environment_override(environment: dict[str, str]) -> dict[str, str]`, with the return value validated and launched.

### R3-I-08 — A-001 — Nit — preconditions for `test_child_environment_refuses_preexisting_child_env`
- **Location:** A-001 regression-test bullet ("the case path is created before the call").
- **Evidence:** If the test creates the path with `mkdir(parents=True)` under the default umask, the parent `<build-dir>/child-env` is mode 0755. The harness then refuses because of the parent's mode, not because the path pre-exists, so the test passes for the wrong reason. The run ID is `derive_identities(...)["runId"]`, which is deterministic, so the test can compute the path.
- **Recommendation:** State that the test creates or keeps `<build-dir>/child-env` as mode 0700, creates only `<runId>`, and removes it afterwards.

### R3-I-09 — A-001 — Nit — table order versus the "sorted" claim, and the `mode` literal in the record
- **Location:** `contracts/runtime-and-evidence.md` "Exact environment" table and "Retained record".
- **Evidence:** The text says the entries are "sorted by name in ASCII byte order", but the table lists `XVERSE_TRACE_MODE`, `XVERSE_TRACE_RUN_ID`, `XVERSE_TRACE_NONCE`; sorted order puts `NONCE` before `RUN_ID`. Studio's tuple order feeds `installation_digest` (launchDigest), so the M2 order matters. The record shape shows `"mode": "none"` as a literal rather than `"<mode>"`.
- **Recommendation:** Reorder the table rows to match the sort, and write `"mode": "<mode>"`.

### R3-I-10 — A-001 — Nit — the STV-T004 function is unnamed, and "existing allowlisted file" is misleading
- **Location:** A-001 STV-T004 paragraph.
- **Evidence:** The pure function has no name or signature: inputs such as `child_env: Path`, `trace_mode`, `run_id`, `nonce`, and a return type of `tuple[tuple[str, str], ...]` are not stated. `providers/renode_verilator/execution.py` and `tests/contract/test_renode_verilator_owner.py` do not exist at Studio HEAD; their allowlist action is `create`.
- **Recommendation:** Name the function and its signature, mirroring the `run.py` builder. Write "allowlisted (create) file".

### R3-I-11 — A-001 — Nit — where the evidence goes and how it is superseded
- **Location:** A-001 "Required re-verification and retained evidence".
- **Evidence:** No new evidence directory name is given under `specs/024-rtl-verification-studio/evidence/` (the existing one is `rv-t004-m0-native-qualification/`). "Mark … superseded" has no stated mechanism: a new file, an edited `summary.json`, or a record in `tasks.md`.
- **Recommendation:** Name the directory and the exact supersession record.

### R3-I-12 — A-002 — Blocker — E4 is incomplete: the edited test still fails, and the amendment forbids the needed extra line
- **Location:** A-002 E4; `tests/integration/test_project_inspection.py::test_explicit_dependency_import_verifies_declared_locks_and_sidecars`, lines 135–139.
- **Evidence:** The test checks the lock map (E4's edit) and then a second literal, the post-tamper `statuses` list, which lists every bound lock in registry order plus the duplicate. With E4 applied exactly, the test fails:
  `At index 5 diff: ('io.xverse.verification.rtl', 'admitted') != ('io.xverse.studio.domain.process-control', 'admitted')` (measured in the scratch copy). A-002 says "Edits below are complete; no other line of these files changes", and the allowlist reason allows "exactly the io.xverse.verification.rtl admitted lock to the expected lock map". The implementer can either follow the amendment or make the test pass, not both.
- **Recommendation:** Extend E4 to insert `("io.xverse.verification.rtl", "admitted")` into the `statuses` list immediately after `("io.xverse.studio.native-runtime", "admitted")` (index 5, the measured registry order), and update the allowlist reason to match.

### R3-I-13 — A-002 — Major — the checker still fails after E7–E9: the `studio.reference` `implementationDigest` in `providerDescriptorSnapshots` is stale
- **Location:** A-002 E7/E8 and the "Re-verification" requirement that the checker run; allowlist reason for `config/platform-compatibility.json` ("recompute only the fields the existing checker derives from it").
- **Evidence:**
  - With E7, the literal E8 record and E9 (`<SHA>` = `ba3439a7…`) applied, the checker reports `providerDescriptorSnapshots: differs …`. The only difference is `providerDescriptorSnapshots[0].implementationDigest`: the expected value is `sha256:e6d8d363…506c` and the recorded value is `sha256:c8447dbc…a128`.
  - `providers/registry.py::descriptors()` hashes `worker.py`, `xdl/__init__.py` (which holds `PLATFORM_REVISION`), `xdl/examples.py`, `reference_control.py` and `reference-controls-v1.schema.json`.
  - Measured `implementationDigest`: `d1bfbe04` gives `c8447dbc…`; `613fed7c`, `213616ca` and `01b0794d` all give `e6d8d363…`. STV-T001 caused the change.
  - The digest changes again at every `PLATFORM_REVISION` re-pin, including the RV-T001 final re-pin.

  A-002's table attributes the checker failure only to the six-namespace pairing and index-0 classification. E8 says "append exactly … as the seventh `xdl.profiles` record", and the allowlist narrows recomputation to fields derived from that record. The implementer must decide whether the descriptor snapshot may change and which value to record.
- **Recommendation:** Add an explicit E8 step: replace `providerDescriptorSnapshots[0].implementationDigest` with the value `descriptors()` reports for the committed tree. State the current value (`sha256:e6d8d363a38c0c4d759005b9d68c78243ae74d1d63a596ed189f850bc804506c` at `01b0794d`) and the rule that it is recomputed in the same commit as every `PLATFORM_REVISION`, `xdl/examples.py` or `xdl/__init__.py` change. Add the A-002 table row for this cause, and widen the allowlist reason to match.

### R3-I-14 — A-002 — Nit — E9's third sentence is hard-wrapped, and the row literal has nested backticks
- **Location:** A-002 E9 bullets 1 and 3.
- **Evidence:** In `docs/implementation/baseline.md` the sentence "The maintenance successor above … `main` acceptance." spans lines 23–25 with embedded newlines, so a single-line exact match fails. The new sentence's wrapping is not specified. In bullet 1, the row literal is wrapped in a code span that also contains `` `<SHA>` ``, which leaves it unclear whether the second cell keeps its backticks; the original row has them.
- **Recommendation:** Quote the old text with its line breaks and state the new wrapping. Show the row in a fenced block.

### R3-I-15 — A-002 — Nit — the allowlist reasons and the A-002 count text disagree with the files
- **Location:** A-002 "Allowlist"; `implementation-files.json` entry for `tests/contract/test_rtl_blueprint.py`.
- **Evidence:** Ten entries carry `"amendment": "A-002"`: the nine new paths plus `config/platform-compatibility.json`. The text says "Nine Studio paths tagged". The `test_rtl_blueprint.py` reason cites a section "'test_rtl_blueprint.py cases'", but A-002's heading is "E10 `tests/contract/test_rtl_blueprint.py`". The E3 reason mentions "blocked preflight with PROVIDER_UNAVAILABLE" as if it were a new assertion, while E3 says that branch is unchanged.
- **Recommendation:** Align the wording: "nine new entries plus one extended entry, ten tagged". Cite "E10".

### R3-I-16 — A-002 — Nit — the re-verification pass criterion does not name the expected failing node
- **Location:** A-002 "Why existing Studio checks must change" (last paragraph) and "Re-verification and retained evidence".
- **Evidence:** After E6, `test_communication_projections.py::test_resolution_uses_its_own_flow_list_and_evidence_refs_stay_unchanged` still fails (measured: `PROFILE_UNRESOLVED` != `CAPABILITY_UNSUPPORTED`). The re-verification step requires the seven files to run but does not state the expected outcome, for example "all pass except exactly this node with this assertion". The implementer and the final verification have to decide whether that run counts as a pass.
- **Recommendation:** State the exact expected failing node ID and its assertion text as the pass criterion, and say how it is recorded in the retained evidence.

### R3-I-17 — A-002 — Nit — E2 does not say where the pointer field is
- **Location:** A-002 E2.
- **Evidence:** The location used for `document` is stated precisely: Studio `location.documentId`, CLI `location.source`. The `pointer` is a top-level diagnostic field (`d["pointer"]`) in both tools, which the text leaves implicit. The measured tuples match A-002 exactly.
- **Recommendation:** Write `d["pointer"]` explicitly.

### R3-I-18 — A-002 — Major — the measurement claimed "at 213616ca" misses a newly failing test outside the allowlist (`tests/platform/test_root_ownership.py`)
- **Location:** A-002 "Why existing Studio checks must change" ("Measured at Studio `213616ca` versus `d1bfbe04`", seven checks); `implementation-files.json` (no entry for `tests/platform/test_root_ownership.py`).
- **Evidence:** `tests/platform/test_root_ownership.py::test_launcher_prepares_a_private_root_and_holds_it_before_application[False|True]` passes at `d1bfbe04` and `613fed7c`, and fails at `213616ca` and HEAD with `TypeError: …checked() takes 3 positional arguments but 4 were given`. STV-T002 changed `launcher.py` from `_owned_main(args, root, parser)` to `_owned_main(args, root, parser, owned)`. The test's monkeypatch at line 246 still has three parameters. The cause is STV-T002, not STV-T001, so strictly this is outside A-002's STV-T001 scope. But A-002 is the record of Studio allowlist consequences and claims a measurement at `213616ca`. The file is not allowlisted, and the final exact-candidate verification (STV-T010/RV-T006) will hit the failure. The implementer would have to decide on an unallowlisted edit or a reverted signature.
- **Recommendation:** Either add `tests/platform/test_root_ownership.py` with the exact edit (the `checked` stub at line 246 gains an `owned=None` parameter), tagged STV-T002 under this or a successor amendment, or narrow the measurement claim to STV-T001 at `613fed7c` and record the STV-T002 gap separately.

---

## Full-suite check (no other test newly fails because of STV-T001)

Full Studio suite at HEAD `01b0794d` (scratch copy, Studio venv): **17 failed, 1916 passed, 16 skipped**. The 17 failures:
- **The 8 tests A-002 names**, in 7 table rows: `test_profiles` ×2, `test_model_roundtrip[6]`, `test_project_import[m55-rtl-reference]`, `test_project_inspection`, `test_deployment_variants`, `test_communication_projections`, plus the checker script. With E1–E9 applied literally, all pass except `test_project_inspection` (R3-I-12) and `test_communication_projections` (pre-existing, R3-I-16).
- **2 caused by STV-T002**, not STV-T001: `test_root_ownership[False|True]` (R3-I-18).
- **8 already failing at `d1bfbe04`**: `test_api_versions::test_capability_host_provider_separation`, `test_diagnostics::test_api_owned_completed_run_and_stale_preflight`, `test_owned_state_handoff::test_stale_running_read_after_owned_exit_uses_a_bounded_matching_terminal_observation`, `test_preflight::test_ready_preflight_advertises_independent_facts_and_exact_frozen_plan`, `test_reference_live_target::…[operation|schema]` and `test_reference_pause::…[operation|record]`. They fail identically at `d1bfbe04` and `613fed7c`, so they are not caused by STV-T001. Caveat: the only venv available has SDK `ba3439a7` installed, while `d1bfbe04` pins `7e6f91e3`, so the `d1bfbe04` reading is not a pinned-environment result.

A separate run of the 24 other catalog- or profile-sensitive test files with A-002 applied (552 passed, 2 failed) showed nothing beyond the `test_reference_live_target` failures that pre-exist at `d1bfbe04`.

**Conclusion:** No existing test outside the A-002 allowlist newly fails because of STV-T001. One existing test outside the allowlist newly fails because of STV-T002 (R3-I-18).

---

## Counts

| Amendment | Blocker | Major | Nit |
| --- | --- | --- | --- |
| A-001 (successor 3) | 0 | 3 (R3-I-01, R3-I-02, R3-I-03) | 8 (R3-I-04 – R3-I-11) |
| A-002 | 1 (R3-I-12) | 2 (R3-I-13, R3-I-18) | 4 (R3-I-14 – R3-I-17) |

Verdict: neither amendment passes the Zero-Decision Rule yet. A-001 leaves the regression roster, the post-launch mismatch flow and the permit binding to the implementer. A-002's E4 and E8 are incomplete, as measured.
