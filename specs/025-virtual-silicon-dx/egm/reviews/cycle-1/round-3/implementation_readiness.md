# EGM cycle 1, round 3: Implementation Readiness Goldfish report

Persona: `egm-implementation-readiness` (Mode: REVIEW). Standard: `implementation-readiness-standard.md` (Zero-Decision Rule).
Target: frozen `reviews/DX/cycle-1/round-3/target/` (platform 025 successor 2 and the Studio 003 allocation). Scope: whether DX-T003..DX-T011 can be built exactly as written.
Context read only to check bindings: platform `worktrees/platform-024` (pinned objects read at `e1eb2ca5` with `git show`), Studio `worktrees/studio-002` (HEAD `ed193be7`, code `d2f11311`, its `.venv` with fastapi 0.135.1 / starlette 1.10.0 / xverse-xdl @ `ba3439a7`), and Cortex-Debug 1.12.1 `package.json`. No prior-round reports or dispositions were read.

## 0. Bindings verified (no finding)

These were checked against the pinned code. Each one holds:

- **SDK recovery API** (`xverse.maestro.execution`): `PublicExecutionService(root, host, providers, *, max_runtime_seconds∈[1,3600], cleanup_budget_seconds∈(0,60], recovery_bindings)`, `inspect_recovery(run_id)` (an ineligible run returns `eligible:false, reasons:[code]`), `retire_released(inspection, permit)`, `recovery_status(run_id)` (`verified|absent|unverified|unavailable`), `runtime_binding_digest` (includes the kernel release, uid, root identity and path, and both limits), `HostRecoveryPermit(...)` (validity ≤ 300 s; `permit_id` and `environment_id` must match `^[A-Za-z0-9][A-Za-z0-9._-]{0,127}$`, which `dxret-`+24 hex and `h-`+16 hex satisfy), `RecoveryProviderBinding`, and the receipt limits 8 per run and 256 per root. The Studio-installed copy at `ba3439a7` is byte-identical to `e1eb2ca5` for `execution/{recovery,runtime,process,inspection,__init__}.py`.
- **Studio**: `create_app(data_dir, *, allowed_hosts, bootstrap_token, static_dir, installed_providers, lab_host, lab_probe_host)`; `app.state.studio.{store,projects,runs,adapter,events}`; the formal `install_from_launcher(anchor, *, renode_root, bundle_root, trust_record, report=None)`; `prepare_root`/`own_root`; `Store.put/get/tx/idempotent` with table `records(kind,id,body)`; and `valid_session` requiring exactly `{csrfToken, expiresAt}`. The reused helpers `closed_child_environment(child_env,"none",None,None)`, `create_child_env_directory`, `verify_child_env_directory`, `render_template` (whose value grammar matches §6.1), `ControlReader`, `TerminalIntent`, `RunFailure`, `DIRECT_OPTIONS`, `evidence.studio_baseline`, `installation.implementation_files(roots)` / `implementation_preimage` / `package_root` / `check_model` / `check_apphost` / `RENODE_ARCHIVE_SHA256`, and `providers.backend_task.BackendTask` all exist with the stated shapes.
- **Router mounting (OI-11)** was checked empirically in a scratch run (`scratch/ir3/route_check.py`, Studio venv). An `APIRouter(prefix="/api/v1/dx")` added with `include_router` and the `/{path:path}` route moved back to the end gives: the catch-all is last; no cookie → 401; mutation without Origin → 403; Origin but no CSRF → 403; a valid session plus CSRF → 201; unknown `/api/v1/dx/nope` → 404. A launcher-minted `store.put("session", sha256(token), {csrfToken, expiresAt})` session is accepted.
- **`uv lock --check`** still passes (offline, scratch copy) after the specified `pyproject.toml` edit: wheel `packages` plus the two scripts.
- **HDK derivation**: the m0-final bundle and its trust candidate satisfy every `hdk.md` §3 equality (bundle manifest, build receipt, `H(C(verification))`, `H(C(tools)) == approvedToolIdentityDigest == verification.inputs.toolIdentityDigest`, `sourceRevision`). The platform digests `0b8057bd…`/`cd07d018…` match the bundle. The reference `link.ld` places `.data` `> RAM AT > ROM` and `startup.c` copies it, so the `dx_data_marker` LMA≠VMA design works. `Path(__file__).resolve().parents[4]` is the repository root.
- **Cortex-Debug 1.12.1** declares every attach attribute used by `launch.json.template`, and `servertype` includes `external`.

## 1. Findings

### DXC1R3-I-01: Blocker. DX-AC01 / L-01 cannot pass as written: the formal lane is fenced after the relaunch it prescribes

- **Location:** `acceptance.md` DX-AC01 row; `tasks.md` DX-T009 L-01 and "Done when"; `design.md` §7.8 (FU-1); `contracts/junit-mapping.md` §0.
- **Evidence:** DX-AC01 says: "Data root with prior formal runs created by `xverse-studio`; relaunch with `xverse-studio-dx` …; run both formal cases from the browser". It expects "formal results equal the 024 oracle". At the Studio base, `RenodeVerilatorOwner.__init__` calls `_recognize_retirements(prior)` whenever the ledger has prior claims. Unless every prior claim has a verified retirement receipt, that call sets `fence = ("RTL_OWNER_RECOVERY_REQUIRED","PRIOR_CLAIMS_NOT_RETIRED")` (`owner.py` lines 200–238). The target says no formal retirement surface exists in 025 (`design.md` §7.8 FU-1; `junit-mapping.md` §0: "the formal owner fences after any restart until predecessor claims are retired"). So after the prescribed relaunch, both browser formal runs are refused. DX-T009 requires DX-AC01 PASS, and "any BLOCKED prevents closure".
- **Recommendation:** Split DX-AC01 into two parts. (a) Identity and readiness preservation on the data root with prior formal runs, where the expected formal readiness is fenced and equal to an `xverse-studio` relaunch (FP-02). (b) Formal oracle runs under `xverse-studio-dx` on a fresh data root, or on a root with no prior formal claims. State which root L-01 uses. Apply the same check to L-16b ("formal lane as before").

### DXC1R3-I-02: Major. Claim enumeration contradicts "public methods only"

- **Location:** `contracts/claim-retirement.md` header ("public methods only") and §4 ("for each claim in `root_claims` not attempted by this owner instance"); `design.md` §7.8 ("the owner lists the root's claims"); `debug-session.md` §10.1 `predecessors()`.
- **Evidence:** `root_claims(service)` is a module-level function in `xverse/maestro/execution/recovery.py`. It is not in the package `__all__` and it reads the private `service._check_root()` and `service._root_fd`. The formal owner at the base documents the opposite choice: "the public SDK exposes no supported enumeration of a service root's durable claims … The owner therefore counts the claims it durably attempted under its own provider-owned record (`owner-claims.json`)" (`owner.py` docstring). The implementer must choose between the private SDK function, a directory scan of `*.claim.json`, and the `DevClaimLedger`. The choice changes which predecessors are seen, for example claims created by an owner instance whose ledger write failed.
- **Recommendation:** Name the source of truth explicitly. For example: "`predecessors()` = `DevClaimLedger` entries not attempted by this instance; `root_claims` is not used". Then state what happens when the SDK start still refuses with `MPX-ORIGINAL-OWNERSHIP-UNAVAILABLE` for a claim that is absent from the ledger.

### DXC1R3-I-03: Major. RT-04 and claim-retirement §3 expect `unverified` after an identity change, but the pinned SDK reports `absent`

- **Location:** `contracts/claim-retirement.md` §3 ("A stale receipt is reported `unverified` (`MRX-RETIREMENT-STALE`)") and §8 RT-04 ("receipts `unverified`").
- **Evidence:** The receipt file name embeds the binding: `_receipt_name = run_id + "." + binding_digest(service)[7:] + ".retired.json"`. After a DX code, kernel, HDK, runtime or sandbox identity change, `binding_digest` changes. `_load_receipt` then finds no file under the new name and returns `None`, so `verified()` returns `False` and `recovery_status` returns `{"retirement":"absent"}`. `MRX-RETIREMENT-STALE` only arises for a receipt stored under the same binding name whose inspection differs. RT-04 as written fails against the pinned SDK. The owner logic happens to treat `absent` and `unverified` the same.
- **Recommendation:** Change RT-04 and §3 to `absent` (or "absent or unverified"). Also specify the RT-04 mechanics: how the "temporary wheel install" with a modified DX module is produced and launched, for example `uv build` into `tmp_path`, a venv, and the launch command.

### DXC1R3-I-04: Major. PH-14 (`DX_HDK_PLATFORM_UNREVIEWED`) cannot be reached under the ordered checks and the manifest schema

- **Location:** `tasks.md` DX-T004 PH-14; `contracts/hdk.md` §7, where check 3 (schema validation) runs before check 8; `contracts/hdk-manifest.schema.json` `files.prefixItems[4..5].sha256` `const`.
- **Evidence:** The manifest schema pins `platform/platform-no-irq.repl` and `platform/platform.repl` `sha256` to the reviewed digests as `const`. PH-14 says "HDK `platform.repl` changed (manifest and trust re-pinned)". A re-pinned manifest fails check 3 (`DX_HDK_MANIFEST_INVALID`). A manifest that is not re-pinned fails check 5 (`DX_HDK_FILE_MISMATCH`). Check 8 is therefore never reached through HDK content, and the expected code cannot be produced.
- **Recommendation:** Do one of the following: drop the `const` from the schema so that check 8 owns the rule; move the platform-digest check before schema validation; or change PH-14's expected code to `DX_HDK_MANIFEST_INVALID` and describe how (or whether) check 8 is tested, for example by monkeypatching `reference_contract.PLATFORM_DIGESTS`.

### DXC1R3-I-05: Major. Builder test stimuli T3-9 and T3-10 do not reach the stated codes, and the notices parse has no step position

- **Location:** `tasks.md` DX-T003 T3-9, T3-10; `contracts/hdk.md` §6.2 steps 1–8 and §6.4.
- **Evidence:**
  - **T3-9** changes one byte of `platform.repl` and updates "the build receipt template pin". Step 2 verifies every member against `bundle-manifest.json` first, which gives `HDK_BUNDLE_MISMATCH`. Re-pinning the bundle manifest then breaks step 3 (`HDK_BUNDLE_UNTRUSTED`) unless the formal trust build entry is also re-pinned (`bundleManifestDigest`, `buildReceiptDigest`). The test text does not say any of this.
  - **T3-10** edits `LICENSE-NOTICES.md`, which is a committed source file. Step 6 (`git status --porcelain` must be empty) then refuses with `HDK_SOURCE_DIRTY` unless the test commits the edit in a temporary worktree. In addition, §6.2 never places the §6.4 notices parse in the step order, so the precedence of `HDK_NOTICES_INVALID` against `HDK_SOURCE_DIRTY` and `HDK_MODEL_ABI` is undecided. The positions of `HDK_LIMIT` and `HDK_IO` are also unstated.
- **Recommendation:** Add the notices parse as an explicit numbered step. Rewrite T3-9 to state every re-pin needed (bundle manifest plus a trust-copy build entry). Rewrite T3-10 to use a temporary `git worktree` with a commit, as T3-6 already does.

### DXC1R3-I-06: Major. The projection `cleanup` vocabulary does not match the Studio run record it is copied from

- **Location:** `contracts/evidence-dev.md` §4 ("`state`, `cleanup` | Studio run record (`runs.read`)"); `debug-readiness.schema.json` `cleanup` enum; `cli.md` §5 (`run`/`stop` exit rules on `released`).
- **Evidence:** The Studio run-record cleanup vocabulary is `{not_started, in_progress, complete, failed, unknown}` (`runs/service.py:98`). Dispatch refusal writes `cleanup="complete"` (`service.py:682`). The DX projection enum is `{not_started, released, failed, unknown}`. DP-03 (dispatch refused, projection `readiness.failed`) already produces a run with `cleanup:"complete"`, which fails the projection schema and CL-11. The CLI's "terminal + `released`" rule cannot tell a dispatch-refused run (`complete`, nothing acquired) from a released one.
- **Recommendation:** Define the mapping table explicitly. For example: `complete`→`released`, but only when no acquisition occurred or the provider reported `released`; `in_progress`→`not_started` or a new `in-progress` value. Alternatively, source `cleanup` from the provider's retained `run-finalized` or live state instead of the run record. State what the CLI exits for each value.

### DXC1R3-I-07: Major. Dev XDL template content is unspecified ("as in v1.1"), but DP-01 and the mapper require exact equality

- **Location:** `contracts/dev-xdl.md` §1 E6 and E7; §5 (mapper refuses unless documents equal the §1 templates).
- **Evidence:** E7 says "Scenario observers/metrics/acceptanceIntent as in v1.1 (`developer-observation`, `developer-observation-record`, …)". v1.1 is not part of the frozen target. The 024 template's observer carries `samplingIntent`, `payloadSchema` (`urn:xverse:hardware-capture:1.0`), `unitSemantics`, `evidenceSinkRef`, and the metric carries `calculationRef` (`urn:xverse:verification:reference-oracle:v1`), `unitSemantics`, `acceptance`. Only the new IDs and the acceptanceIntent text are given. E6 also says the step id, `action.operation` and experiment `target.element` all become `run-developer-session`, but the source `action.operation` is `run-reference-case`. Whether the result is `run-developer-session` or `run-developer-session-case` is left open. E5 uses `…` for the model and hdk artifact fields. DP-01 asserts `documents()` equals this derivation, and the mapper's template check depends on the exact bytes.
- **Recommendation:** Give the full replacement JSON for `observers`, `metrics` and the E5 artifacts, and the exact `action.operation` value. Better still, add the five rendered `xdl/*.xdl.json` templates as contract files with digests.

### DXC1R3-I-08: Major. The `DEV/adapter.py` Studio binding and the dev SDK provider ("inputs") interfaces are not specified

- **Location:** `tasks.md` DX-T004 (`DEV:adapter.py` "no owner yet …") and DX-T006 ("complete `DEV:adapter.py`"); `debug-session.md` §2 (descriptor only) and §10.1 `DevRuntimeRouter(inputs)`; `dev-xdl.md` §5.
- **Evidence:** Studio drives an installed binding through `readiness(documents, compiled, provider_id, provider, active_count) -> (checks, diagnostics, configuration, limits)`, `configuration(documents, compiled)`, `controls`, `installation` (dict ≤ 1 MiB, checked by `validate_installed_binding`), `prepare_backend_task(root) -> BackendTask`, `run_metadata(config)`, `close_backend_owner()`, `shutdown_timeout_seconds`, `platform_evidence_binding`, and `reruns_enabled` (`runs/service.py`, `providers/descriptors.py`). The target fixes only `descriptor()`, a few readiness facts (`ownership` unknown / "not-installed", `blocked`/`RETIREMENT_REQUIRED`) and `dx_session_state`. The following are not given:
  - the dev readiness check set and fact payloads;
  - the shape of the `configuration` return value;
  - the content of `installation`;
  - which run-record keys `run_metadata` writes (`evidence-dev.md` §1 needs `dxRuntimeRootName` and §4 needs `dxOwnerGeneration`);
  - whether `platform_evidence_binding` exists;
  - the dispatch-admission and host-permit analog;
  - the dev ExecutionProvider "inputs" object (`prepare_effective_configuration`, `lifecycle_phases`, `validate_runtime`), including which module holds it.

  `DevRuntimeRouter` and `DevRunDriver` cite "same as formal", but the adapter and inputs have no such statement and no file assignment.
- **Recommendation:** Add a §10.0 to `debug-session.md` with the dev binding's attribute and method table (signatures, return shapes, readiness check keys and statuses, the `run_metadata` keys). Also name the inputs class and its module, or state explicitly "mirror `RenodeVerilatorProvider` / `RenodeVerilatorInputs` with these substitutions: …".

### DXC1R3-I-09: Major. DX-T004 tests cannot pass at DX-T004: they need code from DX-T005, DX-T006 and DX-T010

- **Location:** `tasks.md` DX-T004 test list and "Done when: listed tests pass (none skipped)"; `local-client-credential.md` §5; `elf-admission.md` §5 FR tests.
- **Evidence:**
  - **LC-08** ("CLI re-reads file and succeeds") and **LC-16** ("600 s CLI poll … no `DX_AUTH_FAILED`") need `SDX/cli/client.py`, which DX-T005 creates.
  - **LC-15** ("`xverse-dx test` path usable") needs `test`, which is DX-T010 and is gated on 024 M2.
  - **FR-07** asserts that `<RR>/<runId>.dx.argus` still exists, but that file is written only by `DevEvidenceWriter` (DX-T006).
  - **FR-02** needs a dev run "in an active state", but at DX-T004 dispatch always refuses. No stub binding is specified.

  This breaks the standard's requirement that each phase is buildable and testable, and it makes DX-T004's done condition unsatisfiable.
- **Recommendation:** Move LC-08 and LC-16 to DX-T005, LC-15 to DX-T010, and FR-07 to DX-T006. Alternatively, specify test doubles: an HTTP client fixture for LC-08 and LC-16, and a stub binding that holds a run active for FR-02.

### DXC1R3-I-10: Major. FP-03 is referenced but never defined

- **Location:** `tasks.md` DX-T006 ("complete `test_dx_formal_preservation.py` (FP-03, XS-01…XS-06)"); `acceptance.md` DX-AC13; `traceability.json` DX-AC13 `caseIds`.
- **Evidence:** FP-01, FP-02 and FP-04 are defined in DX-T004. No document in the target gives FP-03's stimulus or expected result. DX-AC13's sub-clauses (a)–(f) are each covered by another case: DP-05, EV-04, FP-04, XS-05, XS-01..06 and XS-06.
- **Recommendation:** Define FP-03 (stimulus, expected result, native or not) or remove it from DX-T006, DX-AC13 and the traceability.

### DXC1R3-I-11: Major. The DX-AC17 expected result contradicts its own stimulus

- **Location:** `acceptance.md` DX-AC17; `tasks.md` DX-T009 L-17.
- **Evidence:** The stimulus is: run 1, then restart, then `run` (refused), then retire run 1, then `run` (run 2), then edit the policy and restart, then `run`. Under that sequence only run 1 has a receipt, and run 2 is an unretired predecessor. The final `run` therefore exits 4 `RTL_DEV_RETIREMENT_REQUIRED`, and the plan shows `alreadyVerified=[run1]`, `eligible=[run2]`. The expected text instead says "the plan lists the **two** earlier retired runs under `alreadyVerified` … Claims used: 1, 2, 3". That needs a third run and a second retirement, which the stimulus does not contain. RT-03 describes a different sequence (retire run 2 before the policy edit).
- **Recommendation:** Rewrite DX-AC17 as an exact command sequence with the expected exit and plan contents after each step. Align it with RT-01..RT-03.

### DXC1R3-I-12: Major. The DX-T009 `pauseQualification` flip edits a file outside DX-T009's allowlist

- **Location:** `contracts/debug-session.md` §2 ("the DX-T009 repair commit changes it to `"qualified"`"); `implementation-files.json` (`provider/adapter.py` tasks `["DX-T004","DX-T006"]`); `tasks.md` Rules ("each task's file list equals the allowlist entries whose `tasks` contain it").
- **Evidence:** DX-T009's allowlist contains only `tests/integration/test_dx_formal_preservation.py` plus evidence globs. Under the stated rules, the repair commit that flips the descriptor constant cannot be made without an amendment. This also changes the descriptor, and therefore the global capability digest, after the DX-T006 evidence was taken.
- **Recommendation:** Add `DX-T009` to `provider/adapter.py`'s `tasks` (scoped to that one constant), or move the qualification flag to a reviewed data constant that DX-T009 is allowed to edit. State which evidence must be re-run after the flip.

### DXC1R3-I-13: Major. `GET /api/v1/dx/status` field sources and the projection route's error contract are not specified

- **Location:** `design.md` §7.6; `cli-output.schema.json` `$defs/dxStatus`; `cli.md` §3.1 and §5 `status` (`DX_SESSION_UNSUPPORTED`); `evidence-dev.md` §4.
- **Evidence:**
  - `dxStatus` requires `formalClaims`, `formalOwnership` (`available|blocked|unknown|absent`), `runtimeDirectory`, `sandbox`, `activeSessionRunId`, `ownerState`, `retirementRequiredClaims` and `firmwareStore`. No rule says how each is derived. For example: call the formal binding's `claims_used()`? Derive `formalOwnership` from formal readiness on which documents? Use `sandbox.runtime_directory_status()`, which only exists from DX-T006?
  - The status values at DX-T004, when no owner exists, are also unstated.
  - For `GET /api/v1/dx/runs/{runId}/session`, nothing says which status and code it returns for an unknown run, a non-dev (formal) run, or a retired run. FR-07 says 404. The CLI table expects a server code `DX_SESSION_UNSUPPORTED` that no route is specified to emit.
- **Recommendation:** Add a field-by-field derivation table for `dxStatus` (including values when there is no owner or no dev provider), and an error table for the projection route (404 `NOT_FOUND` versus 422 `DX_SESSION_UNSUPPORTED`).

### DXC1R3-I-14: Major. LC-12's stimulus is impossible: a full backup cannot run while the launcher owns the root

- **Location:** `contracts/local-client-credential.md` §5 LC-12 ("full backup during operation … issued list has digests only").
- **Evidence:** `backup_full` enters `own_root(source_anchor)` (`host/recovery.py:360-363`), so it fails while `xverse-studio-dx` holds the root lock. A clean stop empties the issued list (§3 "Stop"), so a backup taken after a stop cannot show "digests only". The test needs a specific procedure, for example SIGKILL the launcher and then back up, and that choice is left to the implementer.
- **Recommendation:** Specify the procedure: start with `--local-client`, SIGKILL the launcher, run `xverse-studio --backup-full`, then assert that the backup has no `local-client.json` and that the issued list has digest entries only.

### DXC1R3-I-15: Nit. Policy and trust schema descriptions contradict the identity definition

- **Location:** `dev-policy.schema.json` `description`; `hdk-trust.schema.json` `description`.
- **Evidence:** The policy schema says "Its byte digest enters the dev installationDigest" and "selected with xverse-studio --dx-policy". `design.md` §7.2 and `claim-retirement.md` §3 say policy and trust bytes are not in the identity, and the flags belong to `xverse-studio-dx`. These files are byte-copied into the product (SCH-01).
- **Recommendation:** Correct both descriptions before freezing the copies.

### DXC1R3-I-16: Nit. Dangling "as v1.1" reference for `stop`

- **Location:** `cli.md` §5 `stop`.
- **Evidence:** "as v1.1 (command with `expectedStateVersion`, ≤ 3 retries …)". The route (`POST /api/v1/runs/{runId}/commands`, body `{kind, expectedStateVersion}`) exists at the base, but the source of `expectedStateVersion` is not named (for example `GET /api/v1/runs/{runId}` `stateVersion`), and neither is the idempotency-key reuse on a version-conflict retry.
- **Recommendation:** Inline the request sequence.

### DXC1R3-I-17: Nit. Test hooks and creators are not named

- **Location:** `local-client-credential.md` §3 and §5 (LC-07, LC-16 "thread interval monkeypatched"); `elf-admission.md` §2.1 step 3.
- **Evidence:** The name of the rotation-interval attribute is not specified. No component is named as the creator of `<data-root>/dx/` and `dx/inbox/` (0700), yet the CLI refuses `DX_INBOX_UNSAFE` if the inbox is absent.
- **Recommendation:** Name the module constant (for example `local_client.ROTATION_SECONDS`) and state that `install_dx` (or enrollment) creates `dx/inbox/` 0700.

### DXC1R3-I-18: Nit. Done conditions and defaults are missing from tasks.md

- **Location:** `tasks.md` DX-T007 and DX-T010; `cli.md` `run`.
- **Evidence:** DX-T007 and DX-T010 have no "Done when" or model line in tasks.md (they exist only in `design.md` §13). The defaults for `run --virtual-ns` and `--wall-seconds` are not stated; they are presumably the `dev-xdl.md` §2 initial values.
- **Recommendation:** Copy the done conditions into tasks.md and state the CLI defaults.

### DXC1R3-I-19: Nit. Small precision gaps

- **Location:** various.
- **Evidence:**
  - (a) T3-10 is not mapped in `acceptance.md` DX-AC02 (only T3-1…T3-9).
  - (b) The HDK output directory name under `build/virtual-hdk/` is unstated.
  - (c) T3-6 uses `git worktree add --detach <tmp> HEAD`, so it passes only after `build_hdk.py` is committed. That is unstated.
  - (d) `hdk.md` §3 `platformRevision`: "checked equal to `git rev-parse --show-toplevel`" compares a SHA with a path. It presumably means `<root>` equals the toplevel.
  - (e) The firmware-retention `planId` prefix `dxret-<uuid>` collides with the retirement `permit_id` prefix `dxret-`.
  - (f) In `debug-session.md`, §10.6 precedes §10.5.
  - (g) FR-04 cites route "`…/dx-session`" instead of `/api/v1/dx/runs/{runId}/session`.
  - (h) UI-10 does not say whether nested object property sets are compared.
  - (i) The `LICENSE-NOTICES.md` free-text content (full license text or a summary) is unspecified.
- **Recommendation:** Fix inline.

## 2. Counts

- Blocker: 1 (I-01)
- Major: 13 (I-02 … I-14)
- Nit: 5 (I-15 … I-19)

Verdict: **not implementation-ready**. The Zero-Decision Rule fails for DX-T004, DX-T006 and DX-T009 (test oracles, binding interface, acceptance procedure). DX-T003 is ready apart from I-05. DX-T005, T007, T008, T010 and T011 depend on fixes to I-06, I-08 and I-13.
