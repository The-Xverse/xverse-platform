# Existing regression selection — native Linux only

**Status: PLANNED / NOT_RUN.** This is a source-audited selection for `RV-T001` and `STV-T010`, resolving `G1-I-008`. No pytest collection, test execution, browser launch, build, or Windows check was performed while producing this ledger. It refines the file-level inventory in `sources.md §5`; that broad inventory must not be run as an unfiltered whole-suite command.

The normative executable selection is [linux-regression-selection.json](linux-regression-selection.json). It contains **78 SDK and81 Studio exact function selectors**, plus six exact browser files. Each Python function selector admits all its parametrized variants at the pinned source identity; it does not silently select a newly added test function. Full selector strings, original byte sizes and SHA-256 values are retained in the ledger. These existing regression checks preserve affected public admission, lifecycle/ownership, immutable evidence, current Studio control/readback, and comparison contracts. They do not establish new RTL-provider behavior or close any live hardware acceptance case.

## Baselines and audit boundary

- SDK: `7e6f91e385f836f0f0e944b8c830aee930f5c771`.
- Studio: `00569aaef5bf5a52de5199cd6ffa947656af7989`.
- Inspected all17 named Python test files using AST enumeration and complete-source host-policy search; inspected the two host-policy test bodies and named preparation/execution/public planner tests directly. Checked six named browser files, their host-selection branches, the runner configuration and shared fixtures. Every selected file's bytes match its pinned Git source. This is a bounded source audit, not a claim that every assertion was executed or that all transitive runtime behavior is verified.
- The ledger pins ten supporting Studio files, including `tests/conftest.py`, `run-failure-fixture.ts`, `connect-studio.ts`, `trace-claims-flow.ts`, and the owned failure-host fixture. The latter can be absent from a sparse checkout; materialize the selected baseline's existing Linux fixture dependencies during M0 before running the recorded commands. Missing fixture files are a setup failure, never a reason to substitute success.
- New hardware tests remain separately allocated in `implementation-files.json`; this ledger grants no edits to existing tests and adds no test source files.

## Frozen Windows exclusions

These functions remain excluded even on a Linux machine. Their test bodies must not execute while ADR-0069's hold is active:

| Exact excluded Studio node selector | Reason |
| --- | --- |
| `tests/contract/test_capabilities.py::test_studio_required_hosts_and_verified_hosts_are_separate_from_provider_declarations` | Explicitly asserts Windows target/acceptance policy. |
| `tests/contract/test_platform_argus.py::test_unsupported_host_reports_actionable_integration_limit` | Replaces `sys.platform` with `win32` and exercises that unsupported-host branch. |

The `windows` wording in the recorded-comparison browser test concerns observation time windows, not the operating system. `run-startup-outcomes.spec.ts` executes actual Linux signal/open-file fault cases; its non-Linux skip condition does not simulate Windows. `run-failure-fixture.ts` selects `.venv/bin/python` on Linux. The alternate `.venv/Scripts/python.exe` branch remains unexecuted. Do not change the host or monkeypatch a Windows value to expand coverage.

The two exclusions are explicit entries with reason and source hash in the JSON. Do not infer that all other Windows-policy tests in the repository are authorized: files outside this selection are not part of this gate.

## Exact commands for the later implementation

Use the already prepared **native Linux** environment for the selected candidate. Confirm the selected test/fixture source hashes against the ledger; if an intentionally affected test changes, record its successor hash, inspect its whole host-policy surface and review the finite selection amendment before executing it. Do not automatically regenerate this ledger from a larger test tree. Preserve the frozen Windows exclusions in any amendment.

From the platform repository root, the exact selector-driven invocation is:

```python
# Execute with the candidate's active native Linux Python.
import json, subprocess, sys
from pathlib import Path
assert sys.platform == "linux"
selection = json.loads(Path(
    "specs/024-rtl-verification-studio/contracts/linux-regression-selection.json"
).read_text())
nodes = selection["python"]["xverse-platform"]["nodeIds"]
subprocess.run([sys.executable, "-m", "pytest", "-q", *nodes], check=True)
```

From the Studio repository root, with the platform checkout as sibling `../xverse-platform`:

```python
# Execute with the candidate's active native Linux Python.
import json, subprocess, sys
from pathlib import Path
assert sys.platform == "linux"
selection = json.loads(Path(
    "../xverse-platform/specs/024-rtl-verification-studio/contracts/"
    "linux-regression-selection.json"
).read_text())
nodes = selection["python"]["xverse-studio"]["nodeIds"]
subprocess.run([sys.executable, "-m", "pytest", "-q", *nodes], check=True)
```

For the existing browser regression selection, run this exact command from the Studio root after preparing the actual owned Linux backend and its matching static frontend:

```sh
npm run test:e2e -- tests/e2e/readiness-contract.spec.ts tests/e2e/run-startup-outcomes.spec.ts tests/e2e/run-reconnect.spec.ts tests/e2e/frozen-input-inspection.spec.ts tests/e2e/recorded-comparison.spec.ts tests/e2e/platform-live-follow.spec.ts
```

This invokes the existing `package.json` script `playwright test -c tests/e2e/playwright.config.ts`. The configuration selects Chromium and one worker; it defines no named `--project`. `STUDIO_BASE_URL` and `STUDIO_BROWSER_DATA` must identify the same selected owned backend; `STUDIO_TEST_PYTHON` selects the candidate's native Linux interpreter when needed. Retain private bootstrap/session contents locally and exclude them from public evidence. The own-host startup fixture creates its own isolated native test backend. Existing browser cases include explicitly labelled UI/transport fixtures; their results are not a live Renode or new hardware-provider claim.

Record actual argv, interpreter/package identities, candidate SHAs, exact selected/collected case identities, exit/timeout/cancel status, bounded logs and report hashes when these commands are eventually run. Parametrized instances and browser generated titles are recorded from actual collection/execution then, not invented in this planning artifact. If a selector is absent or collection differs unexpectedly, fail that gate and reconcile the candidate rather than silently dropping it.

## File-level allocation and byte witnesses

The following table is an index; the JSON's exact node selectors are authoritative. SDK checks apply to `RV-T001` baseline and the `RV-T006` paired handoff; Studio/browser checks apply to `STV-T010` after the corresponding production seams change. Do not repeat unrelated groups after a bounded repair; repeat the group covering that concrete repair and retain its successor evidence.

| Repository | Source | Selected functions | SHA-256 |
| --- | --- | ---: | --- |
| xverse-platform | `tests/maestro_public/test_inspection.py` | 10 | `e7109f1a517a4b114681d1a7f28778fb5af623c5fced7a91aa6f6380f8e2460b` |
| xverse-platform | `tests/maestro_public/test_admission.py` | 5 | `aed3c2cf31df032c44d711c10e1d09fd3ce4cbef1d650d7ae700f89d9bc04ab5` |
| xverse-platform | `tests/maestro_public/test_planning.py` | 6 | `16f469d2c01e84f22d3f46a9978f0d37af1c8ab46aadd1a026460bd5282591c0` |
| xverse-platform | `tests/maestro_public/test_runtime.py` | 21 | `4e31b124e504d08b04af7c5603c32c745ffe790047458379400dc16a017364db` |
| xverse-platform | `tests/maestro_public/test_multi_element.py` | 1 | `43b0649b0cbe1d44b87d6454dcbaae724d17fdf407e66a0706b087bad747d767` |
| xverse-platform | `tests/maestro_public/test_native_exchange.py` | 12 | `e03fd31b2a7958d3fa2a574350841d86b48e78e2e3f2ef9a58511e2fc61803f2` |
| xverse-platform | `tests/maestro_public/test_recovery.py` | 23 | `4ededc9a3c21edc9b8fbbd97586ce9c99f30b37ab77eb51caaa3ebdeb033271a` |
| xverse-studio | `tests/contract/test_capabilities.py` | 4 | `343db846a57f95981d0f53971cf6cf1527bb4dcb1997d0c1be66b7696c7adfe1` |
| xverse-studio | `tests/contract/test_platform_owner.py` | 14 | `150c14136a97c56b47b022aec5d9e1ed4aaee1ee70fdf543a24f3a29239b728b` |
| xverse-studio | `tests/contract/test_platform_argus.py` | 7 | `a8c1198636039e019e0764a74167da4a2847bfa9b53e3f8212e2dd6859d98ec9` |
| xverse-studio | `tests/contract/test_platform_views.py` | 10 | `1f1a7cfc31cf5ff71953f19a4c93889e7343e996952615e32e8cdc8166853825` |
| xverse-studio | `tests/contract/test_autoverse_maestro_preparation.py` | 6 | `1d3d0a3adf78e48c497b8fa1f6e9630e9ce84729d8b2fc5b2a8551e5c4987678` |
| xverse-studio | `tests/contract/test_autoverse_maestro_execution.py` | 1 | `8a34ed413681ba1e328c4f2da04336acf2a07d23f6bba0041a79d3b9144d1c7a` |
| xverse-studio | `tests/integration/test_preflight.py` | 16 | `578134b935d2af3fdf657e8eb465136d60eeba20a7789ca5f45bea45a5b8fd93` |
| xverse-studio | `tests/integration/test_recorded_replay_and_rerun.py` | 7 | `13c2b4d3575165a8253626e5b6adff69b89b61e2efce641b1b6ed797cf404141` |
| xverse-studio | `tests/integration/test_comparison_evidence_admission.py` | 4 | `52545f7dc7c2a46bc2bef76570f1d04ee579c4ccd3c63762cc7f1ca9cb80cf64` |
| xverse-studio | `tests/integration/test_evidence_bundle_exchange.py` | 12 | `ce153573ccdf6db354741538cade04d945578fba5d56c721caa794cabfe2d551` |
| xverse-studio | `tests/e2e/readiness-contract.spec.ts` | Entire pinned browser file | `34cdc7d72354a5348c31e59a533c81ae5eda704d18a841eb4b5b25b22617d7b1` |
| xverse-studio | `tests/e2e/run-startup-outcomes.spec.ts` | Entire pinned browser file | `563f7000b0a3a94cdcef395153d04c4f386a9f3074859ae35e6e48fd17dcf274` |
| xverse-studio | `tests/e2e/run-reconnect.spec.ts` | Entire pinned browser file | `3f68c53d5d5fbd02c811fe37de164829a0779cd2aacb4c8e19f5f68cbee71119` |
| xverse-studio | `tests/e2e/frozen-input-inspection.spec.ts` | Entire pinned browser file | `7da300ac8a2716ca0de794d73398c583151a8739e4ddc3e8270f0b8ca4003ac1` |
| xverse-studio | `tests/e2e/recorded-comparison.spec.ts` | Entire pinned browser file | `3c910c5c671ff377ddba6a62eb2574ebf77b986d3881368911b5de61e020a831` |
| xverse-studio | `tests/e2e/platform-live-follow.spec.ts` | Entire pinned browser file | `c06742eda2dc9bd7d856bf5904176d3b3e92deea207e766c0e4edec26189bb9b` |

A test asserting Linux behavior or preserving a current non-hardware provider is complementary regression evidence. It does not authorize the frozen Windows lane, accept Studio001 Autoverse, prove Palladium equivalence, or replace the new M55/RTL/Studio acceptance cases.
