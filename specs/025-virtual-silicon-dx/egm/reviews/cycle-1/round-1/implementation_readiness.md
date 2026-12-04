# EGM DX cycle 1 round 1 — Implementation Readiness Goldfish

Mode: REVIEW. Persona: `agents/implementation_readiness.md`. Standard: `implementation-readiness-standard.md` (Zero-Decision Rule).
Target: `reviews/DX/cycle-1/round-1/target/` (platform 025 + Studio 003 allocation). Scope: can DX-T003..DX-T011 be built exactly as written?
I read the frozen target and read-only binding context: platform worktree `src/xverse/maestro/execution/`, `specs/024-rtl-verification-studio/contracts/`, `examples/rtl-cosim/m55-apb3/`; Studio worktree `services/studio-api/src/xverse_studio/**`, `tests/**`, `package.json`; and Cortex-Debug 1.12.1 `package.json` and `dist/{debugadapter,extension}.js`.

## Checks that passed

- All six contract JSON Schemas pass the Draft 2020-12 meta-schema check. The `dev-policy.schema.json` example validates against its schema. Both IDE templates parse as strict JSON after the three substitutions. Neither template contains `load`, `flash`, `rtos`, `svdFile`, `svdPath`, `graphConfig`, `monitor reset` or `"request": "launch"`.
- Cortex-Debug claims match 1.12.1. `overrideAttachCommands: []` is non-null, so no attach commands are sent. `postAttachCommands` runs after attach commands. The external controller's `initCommands` is `target-select extended-remote ${gdbTarget}`. `extension.js` only checks that `gdbTarget` is present. `showDevDebugOutput` enum includes `none` and `raw`. `breakAfterReset`, `liveWatch`, `rttConfig`, `swoConfig`, `debuggerArgs`, `armToolchainPath` and `toolchainPrefix` are valid attach attributes.
- These existing Studio APIs match their stated signatures: `validate_installed_binding` (readiness with 5 args, optional `run_metadata`/`close_backend_owner`, `controls`, `installation`, `prepare_backend_task`), `UnavailableProvider(provider_id, code)`, the formal `install_from_launcher` pattern, `Store.idempotent(principal, route, key, payload, fn)`, `Problem(code, message, status, **details)`, `TRANSIENT` (a relative-path set), and the formal `controls`/`reruns_enabled`/`_optional`/`platform_evidence_binding` hooks.
- These routes and bodies exist: `POST /api/v1/projects {name, blueprintRef}`, `PUT …/documents/{id}` with `If-Match`, `POST …/preflights` (`Selection`), `POST /api/v1/runs {snapshotId, preflightId}`, `POST …/commands {kind, expectedStateVersion}`, `GET /api/v1/operations/{id}` and `GET /api/v1/session`.
- These SDK APIs exist as described: `FixedProcessInstallation`, `InstallationFile`, `OwnedChild.observe/stop/configure`, `HostExecutionPermit` (≤ 3600 s), `PublicExecutionService(max_runtime_seconds ≤ 3600, cleanup_budget_seconds ≤ 60)`, the 128-claim `MPX-RUN-LIMIT`, and Argus `EvidenceStore.open_run`/`EvidenceRun.append_event`/`record_artifact`/`finalize`/`read_run`.
- The platform wheel force-includes `xdl/profiles` as `xverse_xdl/profiles`, so a new profile schema ships in the wheel.

## Findings

### DXC1R1-I-01 — Blocker — DX-T005 cannot reach its done condition before DX-T006/DX-T008 exist
- **Location:** `tasks.md` DX-T005 (Files, Tests, Done when); `cli.md` §5 `run`/`debug`/`status`/`stop` and §7 CL-06, CL-08, CL-09, CL-11; `implementation-files.json` entry `api/dx.py` (tasks DX-T004/T006/T008); `design.md` §12 table (DX-T008 "`dx-session` route"); `tasks.md` DX-T006 (`SP:api/dx.py (GET /api/v1/runs/{runId}/dx-session)`).
- **Evidence:** All four commands (`run`, `debug`, `status`, `stop`) poll or read `GET /api/v1/runs/{runId}/dx-session`, and their JSON result is the `xverse.dx-session/1.0` projection. That route and its builder `evidence.py::project_session` are created in DX-T006 according to `tasks.md`, but `design.md` §12 assigns the route to DX-T008. DX-T005 depends only on DX-T004, and its file list has neither `api/dx.py` nor `evidence.py`. CL-06 (`debug` replay), CL-08 (`stop` with cleanup `unknown`), CL-09 (`ownerGeneration` mismatch read from `dx-session`) and CL-11 (schema-valid output for every command) cannot pass at DX-T005. The design and the tasks also give conflicting owners for the route.
- **Recommendation:** Pick one: (a) move `GET …/dx-session` plus a minimal `project_session` to DX-T004 and state the projection fields that are available before DX-T006 exists; or (b) make DX-T005 depend on DX-T006 and move CL-06/08/09/11 to a later task. Align `design.md` §12, `tasks.md`, the allowlist `tasks` arrays and `traceability.json` on one owner.

### DXC1R1-I-02 — Major — HDK builder bindings to M0 receipt and formal trust fields do not exist as stated
- **Location:** `contracts/hdk.md` §3 (`rtlSourceDigest`, `toolchainIdentity`, `runtimeIdentity`), §6 steps 3–4; `tasks.md` DX-T003 `build_hdk.py`; T3-5.
- **Evidence:**
  - The 024 `build-receipt.schema.json` top level is `schemaVersion, sourceRevision, dirtyDiffDigest, sourceFiles, tools, helperRevision, integrationSourceManifest, integrationSourceDigest, compatibilityPatch, artifacts, templates, commands, verification, limitations`. There is no `build-receipt.json.rtlSourceDigest`; it is a composite from `rtl-source-identity.md`, also stored in the trust build entry. There is no top-level `toolIdentityDigest`; it is `verification.inputs.toolIdentityDigest`, also expressible as `H(tools)`.
  - The formal trust record (`enrollment.parse_trust`) holds runtime facts once at document level (`renode: {version, archiveSha256, closureDigest, files, links}`), not per build entry, and has no apphost digest field.
  - `archiveSha256` cannot be measured from `--renode-root`, because the archive is not in the root; Studio compares it to the constant `RENODE_ARCHIVE_SHA256`. Step 4 ("measure … require `archiveSha256` … equal to that trust entry's runtime facts") is therefore not executable as written, and T3-5's detection mechanism is undefined.
- **Recommendation:** Give the exact JSON path for every manifest field: `rtlSourceDigest` from the selected trust build entry or computed per `rtl-source-identity.md`; `toolIdentityDigest` from `verification.inputs.toolIdentityDigest` (with or without an `== H(tools)` check); `archiveSha256` copied from `trust.renode.archiveSha256` and compared to a stated builder constant; `apphostSha256` = the `renode` entry of the measured closure, compared to the matching entry of `trust.renode.files`. Restate T3-5 accordingly.

### DXC1R1-I-03 — Major — HDK builder outputs and refusal surface are unspecified
- **Location:** `contracts/hdk.md` §3 `modelAbi`, §5 trust candidate, §6 steps 1–8; `tasks.md` T3-2…T3-7; §7 check 6.
- **Evidence:**
  - The builder is stdlib-only and must write `modelAbi.needed` (sorted DT_NEEDED), but no step says how to compute it. The Studio side's `installation.check_model` returns only `{"needed": [...]}`, so "`check_model` equals `modelAbi`" needs a stated composition: constants plus `sorted(needed)` plus `searchPaths: []`.
  - The trust candidate needs `trustId` and `hdks[].operatorNote`, and no values are given.
  - T3-2…T3-6 assert refusal codes (`HDK_BUNDLE_MISMATCH`, …) but the builder's failure output is not defined: exit status, stderr line format, or JSON.
- **Recommendation:** Add a builder §6 sub-section with: the DT_NEEDED extraction algorithm and the exact `modelAbi` object; the exact Studio comparison expression; fixed candidate values (for example `trustId` = `<hdkId>-<version>`, `operatorNote` = a fixed string); and the refusal protocol (exit code, single stderr line `HDK_…: <reason>`, nothing written).

### DXC1R1-I-04 — Major — `HDK_SOURCE_DIRTY` collides with the allowlisted sample-workspace build output
- **Location:** `contracts/hdk.md` §6 step 5; `implementation-files.json` `generatedOutputGlobs` (`examples/rtl-cosim/virtual-hdk/m55-apb3/sample-workspace/build/**`); `tasks.md` DX-T003 SW-1, T3-1, T3-6, and the single pytest command.
- **Evidence:** Step 5 requires `git status --porcelain` to be empty for `examples/rtl-cosim/virtual-hdk/m55-apb3`. SW-1 builds three ELFs, and the allowlist declares their output under `sample-workspace/build/**` inside that same path. No `.gitignore` is allowlisted. One pytest run executes SW-1 and T3-1, so T3-1 (and the evidence build command) gets `HDK_SOURCE_DIRTY` depending on test order. T3-6 mutates a tracked template in the working tree and does not say how the tree is isolated or restored.
- **Recommendation:** Either build SW-1 output outside the repository (for example a pytest `tmp_path`) and drop that glob, or allowlist a `.gitignore` and use `--porcelain --ignored=no`. Specify that T3-6 runs against a temporary `git worktree` or clone of HEAD.

### DXC1R1-I-05 — Major — Session template token sets and values per kind are undefined for the reused `render_template`
- **Location:** `contracts/hdk.md` §6 token list; `contracts/debug-session.md` §6; `tasks.md` TT-3; `design.md` §6.10 (reused `execution.render_template`).
- **Evidence:**
  - The reused `render_template` requires the set of tokens found in the template to equal the supplied value set exactly. Non-path values must match `[A-Za-z0-9][A-Za-z0-9_.:-]{0,127}`.
  - One `dev-session.py.in` serves both kinds. §6 marks `%%VIRTUAL_DURATION_SECONDS%%` as "run only" and describes `%%SOCKET_PATH%%` for debug only, yet both tokens must be supplied for both kinds. No value is defined for `SOCKET_PATH` in `kind=run` or `VIRTUAL_DURATION_SECONDS` in `kind=debug`.
  - TT-3 says the per-file token set "equals `contracts/hdk.md` §6 (per file)", but §6 gives no per-file allocation.
  - `render_template` raises formal codes (`RTL_INSTALLATION_CHANGED`, `RTL_INSTALLATION_UNAVAILABLE`), and no mapping into the closed `RTL_DEV_*` vocabulary is stated.
- **Recommendation:** Add a table of token → file(s) → value for `run` and for `debug` (including the placeholder value for the unused kind, or two script templates). Map `RunFailure` codes from reused helpers to `RTL_DEV_*` codes.

### DXC1R1-I-06 — Major — Reused formal helpers are not available on the pinned base, and reuse "unchanged" leaks formal identity and codes
- **Location:** `design.md` §2.2 (inventory "exists"), §6.8, §6.10; `tasks.md` DX-T006; Studio `plan.md` §2; Studio base `8a2d038d`.
- **Evidence:**
  - `execution.verify_child_env_directory` does not exist at `8a2d038d`. It is specified only by 024 A-001 as new M1 work.
  - `closed_child_environment` and `create_child_env_directory` exist only as `raise NotImplementedError("pending amendment A-001 convergence")` stubs.
  - No task states how or at which SHA the DX branch picks up the verified original-M1 Studio code (rebase/merge point), even though DX-T004+ depend on it.
  - `owner.ClaimLedger` hard-codes `providerId == "renode.verilator"` and schema `xverse.rtl-owner-claims/1.0`, and raises `RTL_OWNER_RECOVERY_REQUIRED`/`RTL_RUN_ROOT_FULL`. Reused unchanged, dev epoch ledgers would record the formal provider ID, and the formal codes would need mapping to `RTL_DEV_OWNER_RECOVERY_REQUIRED`/`RTL_DEV_RUN_ROOT_FULL`. Neither point is stated.
- **Recommendation:** Correct §2.2 to "exists after original M1". Add a DX-T004 step 0 that rebases or merges `feature/virtual-silicon-dx` onto the recorded verified-M1 Studio SHA and pins it in `sources.md`. State that dev ledgers carry the formal `providerId`/schema (an accepted consequence) or add a dev ledger. Give the exception-to-code mapping.

### DXC1R1-I-07 — Major — The `xverse-xdl` re-pin and PR-08 cannot be executed as written
- **Location:** `tasks.md` DX-T004 step 1, DX-T003 PR-08; `design.md` §2.1, OI-8; Studio `services/studio-api/pyproject.toml`, `uv.lock`; `installation.installed_platform_revision()`.
- **Evidence:**
  - Studio pins `xverse-xdl @ git+https://github.com/The-Xverse/xverse-platform.git@<sha>`.
  - `installed_platform_revision()` requires the installed distribution's VCS `direct_url.json` `commit_id` to equal `PLATFORM_REVISION`, and both the formal and dev implementation digests depend on it.
  - The DX-T003 commit lives on a local feature branch. The package says "no commit, push or merge is implied", so `uv lock` against the GitHub URL cannot resolve it, and no alternative source (`git+file://`, path override, push authorization) is chosen.
  - PR-08 requires "the installed `xverse_xdl` wheel built from this tree" without saying how the test builds or installs it. An editable/source install has no `xverse_xdl/profiles/` directory, because the profiles are force-included only in the wheel. No platform `.venv` exists in the worktree.
- **Recommendation:** Decide the dependency source for the DX pin (for example push authorization, or a `git+file://` URL with an exact `rev`, and how `uv.lock` records it). Give the PR-08 procedure exactly (for example `uv build --wheel` into `tmp_path`, `zipfile` listing of `xverse_xdl/profiles/development-rtl-v1.schema.json`) and the venv creation command.

### DXC1R1-I-08 — Major — Long debug leases are cut by the SDK timer or permit, and that ending is not classified
- **Location:** `design.md` §6.7 (service `max_runtime_seconds`, permit `min(3600, budget+60)`), §10 (lease 60–3600 s); `dev-policy.schema.json` `maxLeaseSeconds ≤ 3600`; `debug-session.md` §7 stop reasons.
- **Evidence:** `PublicExecutionService.start` sets the run timer to `min(max_runtime_seconds, permit.expires_at − now)` at dispatch, so it is ≤ 3600 s from dispatch. The lease is measured from `ready`, which comes up to 10 s later. For `leaseSeconds` ≥ about 3540 (the schema and policy example allow 3600), the SDK timer and/or permit fire before `lease-expired`. The dev stop-reason enum has no entry for an SDK-driven expiry (the formal code uses the `sdk-cleanup` intent), and the run-state/reason-code outcome is undefined.
- **Recommendation:** Either cap `leaseSeconds` (schema, policy, CLI default) at `3600 − startup − cleanup − margin` and state the arithmetic, or define the classification of SDK expiry (stop reason, reason code, `stopped`/`failed`).

### DXC1R1-I-09 — Major — DX-T006 module interfaces are left to "mirror the formal" implementation
- **Location:** `tasks.md` DX-T006 Steps; `design.md` §6.6–§6.8; `debug-session.md` §3, §7; `evidence-dev.md` §1, §4.
- **Evidence:**
  - The only named DX-T006 interfaces are `RenodeVerilatorDevOwner(provider)`, `sandbox.prepare_socket_directory(workspace_key)`, `sandbox.socket_refuses(path)`, `DevEvidenceWriter` and `project_session(run, snapshot, admission, live, retained)`.
  - The formal equivalents the dev lane must reproduce (`RuntimeRouter`, `RenodeRun`, `RunDriver`, `StudioReport`, `classify`, `START_REFUSALS`, and the `InspectionHost`/`RuntimeProvider` registration that `PublicExecutionService` requires) are about 1,000 lines. For the dev lane their class/method signatures, the backend-task object returned by `prepare_backend_task`, the `live` owner-state structure consumed by the projection, and the SDK-error → `RTL_DEV_*` mapping (for example `MPX-RUN-LIMIT`, `MPX-ACTIVE-RUN-CONFLICT`) are not specified.
  - The implementer must design the module decomposition and the error mapping.
- **Recommendation:** Add per-file interface tables for `owner.py`, `session.py`, `sandbox.py` and `evidence.py` (classes, method signatures, owned state, raised codes). Include an explicit SDK-code → `RTL_DEV_*` table and the `live` projection input shape.

### DXC1R1-I-10 — Major — The static "no `0x4000` literal" check contradicts mandated descriptor text and is not assigned to a test
- **Location:** `debug-session.md` §2 (descriptor `limitations`: "Debugger reads of the IP aperture 0x40000000-0x400000ff advance RTL time…"), §8 last paragraph; `evidence-dev.md` §4 `limitations` (descriptor limitations reused); `acceptance.md` DX-AC10; `traceability.json` DX-AC10.
- **Evidence:** DX-AC10 requires a "static test over `providers/renode_verilator_dev/**` … (no `0x4000` literal…)". The descriptor, built in `adapter.py`, must carry the literal text `0x40000000-0x400000ff`, and `evidence.py` repeats it. The two requirements cannot both hold. That Studio static scan also has no test ID or test file: TT-1/TT-2 cover only HDK templates, and PA-04 is the `P_read` relation.
- **Recommendation:** Define the scan precisely (for example: no integer literal in `[0x40000000, 0x400000ff]` in AST `Constant` int nodes, strings excluded; no `ReadDoubleWord`). Assign it a test ID and file in the allowlist and traceability.

### DXC1R1-I-11 — Major — Several acceptance clauses and test IDs do not map to concrete tests
- **Location:** `acceptance.md` DX-AC08, DX-AC10, DX-AC11, DX-AC12, DX-AC13; `tasks.md` DX-T004 PH-05…PH-12; `debug-session.md` §9 PA-01…PA-04; `traceability.json` (glob `caseIds`, `liveClause: null`).
- **Evidence:**
  - DX-AC08 "each non-loopback host address port 3333": IS-01 covers only `127.0.0.1` and `[::1]`.
  - DX-AC13(c) "enroll a formal bundle whose ELF is replaced by a dev ELF" and (d) "inspect exports of a dev run" have no case (DP-05, EV-04 and FP-03 cover (a)/(b)), and `liveClause` is null.
  - DX-AC12 "no Verilator/CMake build executed … (process accounting)" is not asserted by NS-09.
  - DX-AC11(d) and (h) are only "DX-T009 live" with no procedure.
  - PH-05…PH-12 is 8 IDs for the 11 listed mutations, so the ID per mutation is ambiguous.
  - PA-01…PA-04 does not say which §8 relation each ID asserts.
- **Recommendation:** Add explicit case IDs, stimulus and expected values for every clause, renumber PH so that one ID is one mutation, enumerate PA-01..04, and replace `caseIds` globs with exact lists.

### DXC1R1-I-12 — Major — The sample workspace has no build task, so the F5 flow (DX-AC07) cannot run
- **Location:** `tasks.md` DX-T003 sample workspace (`README.md`: "build task label `build firmware-v1`"), `CMakeLists.txt`; `contracts/ide-templates/tasks.json.template` (`dependsOn: ["{{BUILD_TASK_LABEL}}"]`); `ide-templates.md` §3; allowlist.
- **Evidence:**
  - The generated `tasks.json` contains only the two `xverse-dx:` tasks and depends on a task labelled `build firmware-v1`. Nothing defines that task: there is no `sample-workspace/.vscode/tasks.json` in the allowlist, and `ide-init --write` writes `.vscode/tasks.json` only when it is absent, so it cannot add one. VS Code would fail to resolve `dependsOn`.
  - The `CMakeLists.txt` step gives targets and flags but not how the cross compiler is selected. There is no toolchain file, and the reference uses `find_program(arm-none-eabi-gcc)` + `add_custom_command`.
- **Recommendation:** Specify the build-task definition (exact JSON and where it lives: an allowlisted file, or merged into the generated `tasks.json` for the sample) and the CMake mechanism (for example `add_custom_command` with `find_program`, matching the reference).

### DXC1R1-I-13 — Major — The CLI start-replay protocol can deadlock a workspace
- **Location:** `cli.md` §5 `debug` steps 1–2, §6; Studio `Store.idempotent`, `Runs.start`.
- **Evidence:** `Store.idempotent` stores a result only when `fn` returns successfully; a `Problem` such as `PREFLIGHT_STALE` (409) is not recorded. If the original `POST /runs` never reached the backend and the preflight has since expired, every later `debug`/`run` replays `pending.json`, gets 409 `PREFLIGHT_STALE` (mapped to exit 3), and keeps `pending.json`. The design gives a disposition only for `IDEMPOTENCY_CONFLICT`. `debug` step 1 also does not say what happens when the handle's run is already terminal.
- **Recommendation:** State the disposition per replay outcome. For example: on `PREFLIGHT_STALE`, or 404 for the snapshot, delete `pending.json` and continue with a fresh prepare/preflight. On a terminal handle run, delete `session.json` and continue.

### DXC1R1-I-14 — Major — Formal-preservation tests FP-01/FP-02 lack concrete inputs
- **Location:** `tasks.md` DX-T004 FP-01, FP-02; `acceptance.md` DX-AC01.
- **Evidence:** FP-01 "imports and calls the existing test helpers" does not name the 024 tests or helpers, and `tests/contract` and `tests/integration` are not packages (no `__init__.py`), so cross-directory imports need a stated mechanism. FP-02 compares against "the pre-DX value", but no source is given for the pre-DX `implementationDigest`/`installationDigest` (recorded evidence file, recomputation at the base SHA, …).
- **Recommendation:** List the exact 024 test node IDs FP-01 runs (or how it invokes pytest on them with the `--dx-*` launcher configuration). Name the file and field holding the pre-DX digests and the exact recomputation.

### DXC1R1-I-15 — Nit — Profile registration tuple is elided
- **Location:** `tasks.md` DX-T004 step 2 (`(DEV_NAMESPACE, "1.0.0", "RTL developer session contract", <schema path>, …)`).
- **Evidence:** The existing tuple also needs `schema_id` and a documentation ref. `profiles/__init__.py` additionally keys `kind`, `maturity` and `limitations` on `namespace == RTL_NAMESPACE`. No `DEV_DOCUMENTATION_REF` or dev limitation string is given.
- **Recommendation:** Give the full tuple and the three keyed values.

### DXC1R1-I-16 — Nit — Local-client 429 header and LC-01 message
- **Location:** `local-client-credential.md` §4 step 3, LC-01; `api/app.py::error`.
- **Evidence:** `Problem`/`error()` cannot set response headers and put `retryable: False` before `**details`, so the `Retry-After` header and `retryable: true` need a stated mechanism. With no cookie and a disabled feature, the existing middleware returns the "local session expired…" message rather than the "Sign in…" message quoted in §4 step 1.
- **Recommendation:** State the response construction and correct the expected message.

### DXC1R1-I-17 — Nit — Per-task file lists disagree with the allowlist
- **Location:** `tasks.md` DX-T005 (no generated contracts), DX-T007 (no `dx/workspace.py`, `test_dx_cli.py`), DX-T008 (no `evidence.py`, `api/dx.py`, `test_dx_evidence.py`); `implementation-files.json`; Studio `tasks.md`.
- **Recommendation:** Make the canonical `tasks.md` file lists equal the allowlist `tasks` arrays.

### DXC1R1-I-18 — Nit — IT-06 expected frame is ambiguous
- **Location:** `ide-templates.md` IT-06 ("stop frame at `vectors`"); `sources.md` §5 P6 ("PC = 0x5D … at machine start"); `design.md` §6.9.
- **Recommendation:** State which MI record (the `^connected` frame before `monitor start`, or a later `-stack-info-frame`) and the expected symbol and PC.

### DXC1R1-I-19 — Nit — Test environment inputs are unnamed
- **Location:** `tasks.md` T3-1 (`<operator formal trust>`), DX-T004 PH-04, DX-T008 e2e (HDK, trust, policy, bundle, GDB), PR-02 ("valid values").
- **Recommendation:** Name the environment variables (as DX-T006 does with `DX_HDK`, `DX_HDK_TRUST`) and the exact PR-02 payload values.

### DXC1R1-I-20 — Nit — CLI document PUT details are missing
- **Location:** `cli.md` §5 `prepare`, CL-03.
- **Evidence:** The `Document.format` default is `"yaml"` and the dev documents are `.xdl.json`, but the PUT `format` is unspecified. CL-03 ("revision advances only when the digest changes") implies a skip-if-equal rule that `prepare` does not state. The dev variable-leaf JSON paths (the analogue of formal `VARIABLE_LEAVES`) needed by the stdlib CLI are only derivable, not listed.
- **Recommendation:** Specify `format: "json"`, the skip rule and a leaf-path table.

### DXC1R1-I-21 — Nit — Launcher-to-policy interface is ambiguous
- **Location:** `design.md` §6.2; `tasks.md` DX-T004 steps 4–5, 11; `local-client-credential.md` §3.
- **Evidence:** `install_from_launcher(..., policy=...)` does not say whether `policy` is a path or a `Policy` object. It is not stated how the launcher obtains `localClient` settings when enrollment is refused, or whether `DX_POLICY_PRINCIPAL_MISMATCH`/`DX_HDK_TRUST_INSIDE_HDK` are `parser.error` or `UnavailableProvider` (the §6.2 table says "Refused"; §8 says `UnavailableProvider`).
- **Recommendation:** Fix the signature, the return value and the refusal channel.

### DXC1R1-I-22 — Nit — JUnit mapping gaps
- **Location:** `junit-mapping.md` §3 row 1/2, JU-07; `design.md` §6.12.
- **Evidence:** No `type` is defined for a transport failure of `hardware-result`. The source of the `NOT_RUN: <code>` code for a blocked preflight (JU-07 expects `PROVIDER_UNAVAILABLE`) is unstated. §6.12 says "enrollment-authoring PUT sequence" while §2 says one Scenario PUT.
- **Recommendation:** Define each code source and align §6.12.

### DXC1R1-I-23 — Nit — Mapper consistency rules are incomplete
- **Location:** `dev-xdl.md` E6, §4.
- **Evidence:** No rule requires Scenario `initialConditions.sessionKind` to equal `session.kind`, and no refusal code is given for a mismatch.
- **Recommendation:** Add the rule and its code.

### DXC1R1-I-24 — Nit — `doctor` dependent checks
- **Location:** `cli.md` §5 `doctor`; `cli-output.schema.json` `doctorResult.checks` (exactly 11).
- **Evidence:** The status of the dependent checks when `credential` or `studio` fails is not stated.
- **Recommendation:** State the status and detail of each dependent check.

### DXC1R1-I-25 — Nit — OI-3 leaves the profile-count edit set to discovery
- **Location:** `tasks.md` DX-T004 step 12; `design.md` OI-3.
- **Recommendation:** Acceptable with the stated rule. Record that any additional file found by the re-measurement requires an amendment before editing.

## Counts

- Blocker: 1 (I-01)
- Major: 13 (I-02 … I-14)
- Nit: 11 (I-15 … I-25)
