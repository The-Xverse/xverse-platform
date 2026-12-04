# A-002 S-A acceptance evidence (2026-11-29)

**Verdict: STOP.** §9 item 3 does not pass: `failure_signatures.py check` exits 1 with `UNMATCHED_FAILURES`, and the failure is not the §4.4 transient node. Under A-002 §8 rule 7, a successor amendment or an explicit decision is required before S-R. Items 1, 2 and 4 pass.

## Candidate

| Item | Identity |
| --- | --- |
| Studio S-A commit | `1868d4e1` on `feature/002-hardware-verification-workbench` (parent `65b57709645077049a0cd9737c6fb51fecc96b09`, a descendant of `ed193be7`); full SHA in `studio-head.txt` |
| Normative patch | `egm/amendments/A-002/candidate-edits.diff`, SHA-256 `53129e33a84965c0d60a3237059b33ff171f2912c59e0a2a0ec4955f6139ca29`, applied unchanged. All nine §5.1 pre-edit hashes matched at `65b57709`; `git apply --check` exit 0. The post-image blob IDs equal the patch's. |
| SDK | installed `xverse-xdl` from platform `ba3439a7fe110c818aa370f5477dd4f07aeae45c` (interim pin) |
| Baseline / tool | `egm/amendments/A-002/failure-signatures.json` (`junit`), `failure_signatures.py`; A-002 `SHA256SUMS` verified OK |
| Platform at run time | `feature/024-rtl-verification-studio` after `e4b8010ba` (index commits only; nothing outside `specs/024-…` changed) |

## Environment

- Native Linux x86_64, Studio `.venv` Python 3.13.13, pytest 9.0.2, Node v24.22.1.
- `env.sh` sourced: `PYTEST_DISABLE_PLUGIN_AUTOLOAD=1`, ROS/AMENT/COLCON unset.
- Each command ran with `env -u PYTEST_ADDOPTS -u PYTEST_PLUGINS PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=<studio>/services/studio-api/src` (A2R4-01, A2R4-04). `import-identity.txt` shows that `xverse_studio` was imported from the checkout under test and that both pytest variables were absent.
- The run happened in the Studio Git checkout itself. `git status --porcelain` was empty before and after (`git-status-before.txt`, `git-status-after.txt`).
- The runtime gates (`RENODE_ROOT`, `RTL_BUNDLE`, `RTL_TRUST_CANDIDATE`, `PLATFORM_WT`, the `m2r1-*`/`m0-final` bundles) were all present, so the new hardware modules ran rather than skipped.
- `TMPDIR` was a run-private scratch directory, created empty for this run (see "Attempt 1").
- The exact script is in `run.sh`, redacted.

## Results

| §9 item | Command / argv | Result |
| --- | --- | --- |
| 1. Six edited files | `item1-edited/argv.json` | **pass**: exit 0, 113 passed |
| 2. Checker | `scripts/check_platform_compatibility.py` | **pass**: exit 0, `"valid": true` (`checker.log`) |
| 3. Full suite | `item3-full/argv.json` (exact §9.3 argv, X1/X2 deselected) | exit 1: 10 failed, 2209 passed, 16 skipped, 2 deselected (44 min 40 s). `check` exit 1, `UNMATCHED_FAILURES` (`item3-full/verdict.json`) |
| 4. Typecheck | `npm run typecheck` | **pass**: exit 0 |

**Item 3 detail:**

- **K1–K9:** all nine matched by ID, type, normalized message and location. `knownPassed`, `knownAbsent` and `knownNotRun` are all empty.
- **A2-E6 and the other class (b) nodes:** pass. This includes both `test_launcher_prepares_a_private_root_and_holds_it_before_application` variants.
- **Unmatched failure (1):** `tests.integration.test_renode_verilator_execution::test_native_direct_renode_run_retains_actual_two_phase_capture[poll-and-irq]`.
  - Failure: `AssertionError` at `tests/integration/test_renode_verilator_execution.py:439`, `assert 0.01086189498892054 <= 0.01`.
  - Cause: the test's live-child `/proc` sampler saw a maximum inter-sample gap of 10.86 ms, against its `SAMPLE_SECONDS` bound of 10 ms.
  - The run itself completed, and the capture and cleanup assertions before line 512 passed.
  - A-002 does not edit this file. The node passed in the A-002 baseline run, and the `[irq-disconnected]` variant passed in this run.
- **`transientCandidate`:** `false`. A-002's rerun allowance covers only the §4.4 node.

**Re-recorded for the descendant (A2R4-05, review closure).** These are recorded values. No matching rule was changed or loosened.

- **Testcases: 2235 = 2052 + 183.**
  - The 2052 testcases outside the new modules equal the baseline count.
  - The 183 are in the five test modules added since `ed193be7`: `test_hardware_artifacts` 59, `test_hardware_external_import` 57, `test_hardware_comparison` 24, `test_hardware_rerun` 23 and `test_hardware_retention` 20.
- **Skip set:** exactly the recorded 16 `tests.platform.test_windows_managed_io_native::*` IDs. No new skip, and `SKIPPED_SET_CHANGED` was not raised.
- **Xfail set:** empty, unchanged.
- **Errors:** 0.

**Run condition not met: concurrency.**

- §9 requires that no other pytest process runs on the host.
- The run waited for an idle host and started without one; item 1 ran without concurrency.
- During item 3, another agent's unrelated pytest run (a DX task) started. `item3-full/concurrency.txt` samples every 20 s: 83 of 133 samples show other pytest command lines.
- That load is the likely cause of the 0.86 ms overshoot. This is an assessment, not a measurement.
- This evidence does not reclassify the failure. It stays unmatched.

**Diagnostic (informational, not an acceptance input):**

- The failing function, both variants, was rerun 3 times in isolation on the same tree with the same environment. The other pytest run was still active.
- Each run gave exit 0, 2 passed (`diagnostic/`).
- §9's rerun allowance does not apply to this node, so these reruns do not change the verdict.

## Attempt 1 (invalid, not used)

- The first attempt used the shared `TMPDIR`. The six-file run gave 1 failed, 58 passed and 55 errors.
- `FileNotFoundError`: its pytest basetemp `<tmp>/pytest-of-<user>/pytest-291` was removed during the run by an external prune of the shared directory (the directory numbering fell back to `pytest-186`).
- Attempt 1 was stopped before its full-suite result. Attempt 2 above used a run-private `TMPDIR` and the same argv.
- Summary in `attempt1-invalid/`.

## Recorded decisions

1. **S-A on a descendant.** S-A is applied on descendant `65b57709`, which §6 allows. The five `studio.reference` descriptor inputs, `pyproject.toml` and `uv.lock` are unchanged since `ed193be7`, so the A2-E8 `implementationDigest` literal stays valid (checker `valid: true`).
2. **Evidence location.** Retained here, `xverse-platform:specs/024-rtl-verification-studio/evidence/a002-s-a/` (orchestrator instruction; inside `generatedOutputGlobs`), not under `xverse-studio:evidence/studio/002-hardware-verification/` as §9 states. This kept the Studio worktree free for other tasks.
3. **No Studio records commit with acceptance results.** The criterion is not met, so Studio `validation.md` is not updated with a §9 pass. It records only S-A and the interim pin (in `1868d4e1`).
4. **Redaction.** Redaction was applied after the verdict. `check` re-run on the redacted `junit.xml`/`argv.json` gives a byte-equal verdict.
   - Placeholders: `<studio>`, `<platform>`, `<scratch>`, `<tmp>`, `<venv>`, `<python>`, `<toolchains>`, `<build-root>` (the DX build root and truncated reprs of it), `<home>` and `<user>`.
   - XML `hostname` is `host-redacted`.
   - No PIDs are retained.

`SHA256SUMS` covers every other file in this directory.
