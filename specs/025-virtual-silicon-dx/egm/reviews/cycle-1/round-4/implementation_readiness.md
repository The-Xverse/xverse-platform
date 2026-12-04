# EGM cycle 1 round 4 — Implementation Readiness (Goldfish)

Persona: `egm-implementation-readiness` (Mode: REVIEW), standard `implementation-readiness-standard.md` (Zero-Decision Rule).
Target (frozen): `reviews/DX/cycle-1/round-4/target/` (platform 025 successor 3 + Studio 003 allocation). Scope: DX-T003…DX-T011.
Bindings checked read-only against: platform worktree `platform-024` (SDK at the Studio pin `ba3439a7…` via `git show`, bundles `m0-final`, `m2-none`), Studio `studio-002` at `ed193be7` (code `d2f11311`), Cortex-Debug 1.12.1 `dist/debugadapter.js`. Scratch checks under `scratch/ir4/`.

## Verified (no finding)
- SDK recovery surface at `ba3439a7`: `PublicExecutionService(root, host, providers, *, max_runtime_seconds ≤ 3600, cleanup_budget_seconds ≤ 60, recovery_bindings=())`; `inspect_recovery`, `retire_released`, `recovery_status` each take the operation lock non-blocking and raise `MRX-REGISTRATION-BUSY`; `recovery_status` returns `verified|absent|unverified|unavailable`; `HostRecoveryPermit` fields and `0 < expires_at - not_before ≤ 300` (120 s fits); receipt name `<runId>.<binding hex>.retired.json`; limits 256 per root / 8 per run; exported names as stated.
- `create_app(data_dir, *, allowed_hosts, bootstrap_token, static_dir, installed_providers, lab_host, lab_probe_host)`; launcher resolves `create_app` from `xverse_studio.api.app` at call time (monkeypatch seam works); `runs.shutdown` calls `close_backend_owner`; `validate_installed_binding` requirements match `debug-session.md` §10.0.
- FastAPI 0.135.1 / Starlette 1.10.0: `include_router` + moving `/{path:path}` to the end — verified in scratch (`scratch/ir4/route_check.py`): catch-all last, DX route reached through the unchanged boundary middleware (401 without cookie).
- `uv lock --check --offline` passes after the specified `pyproject.toml` edit (scratch copy `scratch/ir4/uvchk`).
- HDK builder equalities (`buildReceiptDigest`, `verificationReceiptDigest = H(C(verification))`, `H(C(tools)) == approvedToolIdentityDigest == verification.inputs.toolIdentityDigest`, `sourceRevision`, model digest, `.repl` digests, Renode archive constant) hold for `m0-final` and `m2-none`.
- `dev-xdl/SHA256SUMS` and `dev-xdl.md` §1 digests match; all six contract schemas pass Draft 2020-12 `check_schema`.
- Reused formal helpers exist with the cited signatures (`render_template` token grammars, `TerminalIntent` 5 s, `closed_child_environment(child_env, trace_mode, run_id, nonce)`, `implementation_files(roots=None)`, `parse_elf`/`arm_attributes`, `RENODE_ARCHIVE_SHA256`, `studio_baseline`); session record shape `{csrfToken, expiresAt}`; `Store.tx/put/idempotent`; Cortex-Debug `overrideAttachCommands`/`gdbTarget` behavior.

## Findings

### DXC1R4-I-01 — Blocker — DX-T006 done condition depends on the CLI built by the later DX-T005
- **Location:** `tasks.md` DX-T006 ("Done when: all pass"), DX-T005 ("Depends on: DX-T004, DX-T006"); `claim-retirement.md` §9 RT-02; `debug-session.md` §9 NS-17, NS-19.
- **Evidence:** RT-02 stimulus "relaunch; `xverse-dx run`"; NS-17 expects "the CLI handle of that session is discarded with `DX_SESSION_ORPHANED` (`cli.md` §5)"; NS-19 "session continues until `xverse-dx stop`". `SDX/cli/**` is created by DX-T005, which may start only after DX-T006 is done. The dependency graph is circular for these cases; DX-T006 cannot reach its done condition as written.
- **Recommendation:** Restate RT-02/NS-19 stimuli as HTTP calls (preflight + `POST /api/v1/runs` / `POST …/commands`) and move the CLI clause of NS-17 to CL-09 (DX-T005), or move these cases to DX-T005/DX-T009 with matching acceptance mapping.

### DXC1R4-I-02 — Major — LA-05 asserts a seam location that does not exist at the pinned base
- **Location:** `tasks.md` DX-T004 LA-05; `design.md` §3.2 row "Launcher", §7.2.
- **Evidence:** Studio `host/launcher.py` at `ed193be7`: `from xverse_studio.api.app import create_app` is inside `_owned_main(args, root, parser, owned)`, not `main()`. `inspect.getsource(xverse_studio.host.launcher.main)` does not contain it, so LA-05 fails on the unchanged base. (The monkeypatch seam itself still works because `_owned_main` resolves the attribute at call time.)
- **Recommendation:** Change LA-05 (and §3.2) to inspect `_owned_main` (or both functions) and state the exact assertion.

### DXC1R4-I-03 — Major — DX output order contradicts LA-04
- **Location:** `design.md` §7.2 run-mode sequence; `tasks.md` LA-04.
- **Evidence:** `dx_create_app` prints `DX: developer lane …` and `DX: local client credential written to …` while it runs, i.e. inside `create_app(...)`. Studio's `_owned_main` prints its three lines only after `create_app` returns. Therefore the DX lines precede Studio's lines on stdout, whereas LA-04 requires "the first three printed lines equal `xverse-studio`'s, followed only by `DX:` lines".
- **Recommendation:** Decide the ordering mechanism (e.g. print DX lines to stderr, or defer them via the app lifespan/startup) and align LA-04 with it.

### DXC1R4-I-04 — Major — Argument hand-off to the zero-argument `main()` is unspecified
- **Location:** `design.md` §7.2 "Delegation".
- **Evidence:** `xverse_studio.host.launcher.main()` takes no parameters and calls `parser.parse_args()` on `sys.argv`. The design says the launcher "calls … `main()` with the remaining arguments" but does not say how (rewrite `sys.argv` and restore it, value of `sys.argv[0]`/`prog` in usage errors, `-h` handling). The DX launcher also needs the values of non-DX flags it must not consume: `--renode-root` (dev enrollment, `--dx-hdk requires --renode-root`), `--port` (`LocalClientIssuer(port=…)`, credential `baseUrl`), `--data-dir`/default root, the maintenance flags (refusal rule). The parsing method is not given, and Studio's parser accepts argparse abbreviations (`allow_abbrev` default), so a naive `argv` scan can disagree with Studio's interpretation.
- **Recommendation:** Specify: DX parser = `argparse.ArgumentParser(add_help=False, allow_abbrev=False)` with `parse_known_args`; a second read-only parse of the remainder with a parser that mirrors the needed Studio options (same abbreviation behavior) or `allow_abbrev=False` checks; exact `sys.argv` replacement and restoration in `finally`; `prog` value.

### DXC1R4-I-05 — Major — Retirement maintenance mode: contradictory required flags, unspecified parser messages, no owning test
- **Location:** `design.md` §7.2 table row `--dx-retire-released`; `claim-retirement.md` §7; `implementation-files.json` (`tests/contract/test_dx_launcher.py` tasks `["DX-T004"]`).
- **Evidence:** §7.2 says the mode "requires the formal and `--dx-*` flags and `--data-dir`", while the canonical command line in `claim-retirement.md` §7 passes only `--renode-root` (no `--rtl-reference-bundle`/`--rtl-trust-record`). Only the `apply`-without-fingerprint message is given verbatim; the messages for missing formal/DX flags, missing `--data-dir` and each excluded flag (`--local-client*`, `--formal-disposable-root`, `--port`, `--static-dir`, Autoverse, maintenance) are not, yet LA-01 requires "each `parser.error` message … verbatim". The mode is added in DX-T006, but `test_dx_launcher.py` belongs to DX-T004 only, so no task owns tests for these refusals.
- **Recommendation:** Fix the required flag set (formal triple or `--renode-root` only), give every message verbatim, and add `test_dx_launcher.py` to DX-T006 with explicit LA cases for the mode.

### DXC1R4-I-06 — Major — CLI expectations assume provider codes that Studio never returns at preflight/start/dispatch
- **Location:** `cli.md` §5 `run` ("not `ready` → 3 `PREFLIGHT_BLOCKED`"), §3.1, §7 CL-20, CL-24; `acceptance.md` DX-AC17 (2); `cli.md` §5 `debug` step 1 (`RTL_DEV_STRANDED_RUNS` exit 4); `tasks.md` DP-03.
- **Evidence:** Studio `runs/service.py` at `d2f11311`: a preflight with provider readiness errors returns HTTP 200 `status:"blocked"` with `diagnostics` (no error code); `Runs.start` re-runs readiness and raises `Problem("ADMISSION_REJECTED", 422, diagnostics=…)` unless a diagnostic is literally `RESOURCE_BUSY`; a `Problem` raised by `prepare_backend_task` is recorded only as run reason/operation code `PROVIDER_TASK_PREPARATION_FAILED`. Consequently: CL-24 / DX-AC17 (2) expect exit 4 `RTL_DEV_RETIREMENT_REQUIRED`, but `cli.md` maps a blocked preflight to exit 3 `PREFLIGHT_BLOCKED`; CL-20 expects exit 4 for `RTL_DEV_OWNER_BUSY`, but the server code is `ADMISSION_REJECTED` (exit 3); DP-03 "dispatch refuses `RTL_DEV_INSTALLATION_UNAVAILABLE`" has no observable carrier of that code. No rule says the CLI extracts `diagnostics[].code` (only `junit-mapping.md` §3 does, for skips).
- **Recommendation:** Specify the CLI rule (e.g. blocked preflight / `ADMISSION_REJECTED` → first `severity:error` diagnostic code if it is in the §3.1 table, else `PREFLIGHT_BLOCKED`/`ADMISSION_REJECTED`), and restate DP-03's observable (run reason `PROVIDER_TASK_PREPARATION_FAILED`, cleanup `complete` → projection `not-acquired`) or define where the adapter records the dev code.

### DXC1R4-I-07 — Major — Wire format of `PUT /api/v1/dx/projects/{projectId}/inputs` `session` is undefined
- **Location:** `dev-xdl.md` §3–§4; `cli.md` §5 (`prepare`/`run`/`debug`), §6 (`sessionInputsDigest = H(C(session inputs object))`).
- **Evidence:** The body is given as `{"firmwareAdmissionId": …, "session": {…SessionInputs…}}`; `SessionInputs` is only a Python dataclass with snake_case fields (`kind`, `irq_connected`, `virtual_duration_ns`, `wall_timeout_seconds`, `workspace_key`, `attach_timeout_seconds`, `lease_seconds`, `mmio_debugger_reads`). JSON field names, types, ranges, `extra` policy, whether `irq_connected` is sent by `run`/`debug` (the CLI has no IRQ flag after `ide-init`) and the Pydantic model are not specified. The server (DX-T004) and client (DX-T005) are built in different tasks, and `sessionInputsDigest` (pending-start adoption) depends on the exact object.
- **Recommendation:** Add a closed JSON schema (e.g. `$defs/dxInputsRequest` in `cli-output.schema.json` or a new contract table) with exact field names and ranges, and state how the CLI fills `irqConnected`.

### DXC1R4-I-08 — Major — `retirementResult` schema contradicts the plan/apply outputs of `claim-retirement.md` §7
- **Location:** `cli-output.schema.json` `$defs/retirementResult`; `claim-retirement.md` §7.
- **Evidence:** The schema requires all of `schemaVersion, status, fingerprint, ownerStateAfterApply, eligible, ineligible, alreadyVerified, outcomes, claims, receipts` (`additionalProperties:false`) for every output. §7 defines plan output without `outcomes`, and apply output as `{status:"applied", outcomes, ownerStateAfterApply, receipts}` (no `fingerprint`, `eligible`, `ineligible`, `alreadyVerified`, `claims`). The implementer must choose which document wins; no RT case validates the output against the schema.
- **Recommendation:** Make the two agree (e.g. separate `retirementPlan`/`retirementApply` defs, or state that plan emits `outcomes: []` and apply repeats the plan fields), and add a schema-validation assertion to RT-02/RT-07.

### DXC1R4-I-09 — Major — DX-T003 builder tests need a committed, clean HDK directory, but only T3-6/T3-10 are sequenced after the commit
- **Location:** `tasks.md` DX-T003 Tests and Done; `hdk.md` §6.2 step 6.
- **Evidence:** Step 6 refuses `HDK_SOURCE_DIRTY` if `git status --porcelain=v1 --untracked-files=all -- examples/rtl-cosim/virtual-hdk/m55-apb3` prints anything. T3-1, T3-7, T3-8 (success) and T3-9 (step 7) all must pass step 6, as must the Done-condition HDK build, so every file of that directory — including `tests/test_build_hdk.py` itself — must be committed and unmodified when they run. The task says only "DX-T003 commits its files before running T3-6/T3-10", implying the others can run on an uncommitted tree; any edit to a test file re-dirties the tree. (`__pycache__`, `.pytest_cache` and `sample-workspace/build/` are ignored — verified with `git check-ignore`.)
- **Recommendation:** State the order: commit all DX-T003 files, then run the whole T3 suite on the clean commit; any test or source fix requires a new commit before re-running; build the Done-condition HDK from that commit.

### DXC1R4-I-10 — Major — `LICENSE-NOTICES.md` section 3 has no license text source
- **Location:** `hdk.md` §6.4; `tasks.md` DX-T003 (`LICENSE-NOTICES.md`).
- **Evidence:** "The free text of each section is the full license text copied from the named source file". For section 3 the named source is the SPDX header line of `share/verilator/include/verilated.h` (`// SPDX-License-Identifier: LGPL-3.0-only OR Artistic-2.0`, line 10), which contains no license text; the pinned Verilator 5.032 installation contains no LGPL/Artistic text files (`share/verilator/` holds `bin`, `examples`, `include`, cmake files). The implementer must decide what text to ship in an identity-bearing HDK roster file (also bounded by the 65 536-byte cap).
- **Recommendation:** Name the exact text (e.g. the header comment block of `verilated.h`, or the LGPL-3.0 and Artistic-2.0 texts from a named pinned source with digests) and confirm the total stays ≤ 65 536 bytes.

### DXC1R4-I-11 — Major — DX-T008 depends on the CLI but does not list DX-T005
- **Location:** `tasks.md` DX-T008 (Depends on: DX-T004, DX-T006); `design.md` §13.
- **Evidence:** DX-T008's E2E "fixture starts a session with the CLI"; UI-03 "identities equal CLI JSON"; UI-05 "CLI agrees". `xverse-dx` exists only after DX-T005. With the stated graph DX-T008 may be scheduled in parallel with DX-T005 and cannot meet its done condition.
- **Recommendation:** Add DX-T005 to DX-T008's dependencies (and §13), or restate the fixture and UI-03/UI-05 against HTTP.

### DXC1R4-I-12 — Nit — XS-05 cites a nonexistent export route
- **Location:** `evidence-dev.md` §5 row "Run export".
- **Evidence:** Studio has `POST /api/v1/runs/{runId}/exports` (202, operation) and `GET /api/v1/exports/{operationId}`; there is no `GET …/runs/{id}/export`.
- **Recommendation:** Cite the actual two-step route in XS-05.

### DXC1R4-I-13 — Nit — `Projects.mutate` signature and "unchanged inputs write nothing"
- **Location:** `design.md` §3.2 row "Projects"; `dev-xdl.md` §4.
- **Evidence:** Actual `Projects.mutate(pid, revision, transform, origin=None)`; it always calls `advance` (revision + 1). The no-revision rule therefore requires the DX route to compare texts before calling `mutate`; the contract states the outcome but not this mechanism.
- **Recommendation:** Correct the signature and state "compare `apply_inputs` output with current texts; call `mutate` only if different".

### DXC1R4-I-14 — Nit — Internal types and some signatures undefined or inconsistent
- **Location:** `dev-xdl.md` §3, §5; `debug-session.md` §10.0, §10.4; `design.md` §7.2 vs §7.6.
- **Evidence:** `HdkIdentity`, `AdmissionRecord`, `MappedDevSources`, `RetainedDevEvidence`, `HdkEnrollment` (beyond `verify_current`/`installation_record`), `policy.py` API and `hdk.py::enroll_hdk` signature are not defined. `install_dx(app, formal_disposable=…)` (§7.2) vs `install_dx(app)` (§7.6); `GET /api/v1/dx/status.localClient {enabled, credentialDirectory}` needs local-client settings that neither signature passes. The order of policy checks vs `hdk.md` §7 checks inside `install_from_launcher` is not stated (first-failure code for multi-fault inputs).
- **Recommendation:** Give one-line field lists for these types, one `install_dx` signature with all inputs, and the policy/HDK check order.

### DXC1R4-I-15 — Nit — Projection `ownerGeneration` before DX-T006
- **Location:** `debug-readiness.schema.json` (`ownerGeneration` required, `^[0-9a-f]{32}$`); `debug-session.md` §10.0 `run_metadata`; `evidence-dev.md` §4.
- **Evidence:** In DX-T004 no `DevOwner` exists, yet `run_metadata` must return `dxOwnerGeneration` and the DP-03 projection of a refused dispatch must carry a 32-hex value.
- **Recommendation:** Define the DX-T004 value (e.g. an adapter-instance generation created at enrollment that DX-T006's owner adopts).

### DXC1R4-I-16 — Nit — LA-02 Autoverse fixture unspecified
- **Location:** `tasks.md` LA-02 (`--autoverse-root <fixture>`).
- **Evidence:** `tests/fixtures/` has no Autoverse installation fixture; only `tests/live/` scripts reference `--autoverse-root`.
- **Recommendation:** Name the fixture (e.g. an empty `tmp_path` directory, which yields an `UnavailableProvider` for both launchers).

### DXC1R4-I-17 — Nit — Console-script installation step missing
- **Location:** `tasks.md` DX-T004 Files (`pyproject.toml`).
- **Evidence:** The Studio venv is an editable install (`_editable_impl_xverse_studio.pth` → `src`), so `xverse_studio_dx` is importable, but the `xverse-studio-dx`/`xverse-dx` console scripts appear only after reinstalling; LA/LC/RT tests launch them as subprocesses.
- **Recommendation:** Add the exact command (e.g. `uv sync --frozen` from the Studio root) after the `pyproject.toml` edit.

### DXC1R4-I-18 — Nit — Test-file ownership vs "none skipped" done conditions
- **Location:** `tasks.md` DX-T004 (FP-03 "completed in DX-T006"), DX-T007 (IT-06 "runs in DX-T009"), DX-T009 Files.
- **Evidence:** Cases are declared in files of an earlier task but executed later; the earlier task's "none skipped" rule conflicts with placeholders, and DX-T009 may not edit `test_dx_ide_templates.py` (not in its file list), so IT-06 must already be complete in DX-T007 while not counted there.
- **Recommendation:** State whether the deferred cases are written later (and add the file to that task) or written early and selected by node ID.

### DXC1R4-I-19 — Nit — CL-23 git-tracked variant vs harness
- **Location:** `cli.md` §7 harness and CL-23.
- **Evidence:** "fixture workspaces are not git repositories, so the git check is skipped", but CL-23 requires a `config.json` "tracked by git".
- **Recommendation:** State that CL-23's tracked variant uses a `git init` fixture.

### DXC1R4-I-20 — Nit — Bundle copy re-pinning omits the top-level `buildReceiptDigest`
- **Location:** `tasks.md` T3-9, T3-11; `hdk.md` §6.2 step 2.
- **Evidence:** `m0-final/bundle-manifest.json` carries a top-level `buildReceiptDigest` besides the `files[]` entry; T3-9/T3-11 re-pin only member entries, and step 2 does not say whether the top-level field is checked.
- **Recommendation:** State that step 2 checks (or ignores) it and re-pin it in T3-9/T3-11 accordingly.

### DXC1R4-I-21 — Nit — Probe firmware IRQ-phase details split across two sentences
- **Location:** `tasks.md` DX-T003 (`src/main.c` and "Probe hooks").
- **Evidence:** `dx_probe_irq_armed()` is placed "after `START|IP_IRQ_ENABLE`" in one sentence; the masked IRQ phase ("masks…, writes…, polls `STATUS` until `DONE`, calls `dx_probe_irq_pending()`, then unmasks") in another, without the poll limit/failure code for that second `STATUS` loop or the `irq_count` wait that follows unmasking.
- **Recommendation:** Give the probe IRQ phase as one ordered list including limits and failure codes.

## Counts
Blocker: 1 · Major: 10 · Nit: 10
