# EGM cycle 1 round 5 — Implementation Readiness Goldfish

Mode: REVIEW. Persona: `agents/implementation_readiness.md`. Standard: `implementation-readiness-standard.md` (Zero-Decision Rule).
Target: frozen `reviews/DX/cycle-1/round-5/target/` (platform 025 design, contracts, schemas, templates, probes, tasks, acceptance, allowlist, traceability, sources; Studio 003 allocation).
Scope: whether DX-T003…DX-T011 can be built exactly as written without design decisions.
Read-only context used: Studio `d2f11311` (extracted with `git archive` to `scratch/ir5/studio`), the Studio `.venv` (FastAPI 0.135.1, Starlette 1.10.0, uvicorn 0.41.0, xverse-xdl @ `ba3439a7`), platform worktree `platform-024` (bundle `m0-final`, trust candidate, reference firmware/RTL at `e1eb2ca5`), `env.sh`, toolchain license files.
No other reviewer report, disposition or prior round was read.

## Bindings checked and found consistent

These checks passed. They are listed so the findings below are read against what holds.

- `xverse_studio.host.launcher.main()` takes no parameters and calls `parser.parse_args()` on `sys.argv`. `_owned_main` imports `create_app` from `xverse_studio.api.app` at call time, then calls `create_app(root, allowed_hosts=…, static_dir=…, installed_providers=installed)`. It prints three stdout lines and calls `uvicorn.run(app, host=…, port=…, log_level="warning", access_log=False)` through the module attribute. `default_root()` exists. These match CN-01/CN-02 and design §3.2.
- The `create_app(data_dir, *, allowed_hosts, bootstrap_token, static_dir, installed_providers, lab_host, lab_probe_host)` signature allows the `dx_create_app(root, **kwargs)` wrapper. `app.state.studio.store` exists.
- **FastAPI route mounting, checked by running it** (`scratch/ir5/chk/route_check.py`): `app.include_router(APIRouter)` after `create_app` works on 0.135.1/Starlette 1.10.0. The `/{path:path}` catch-all can be moved back to the end of `app.router.routes`. Afterwards a `/dx/…` route outside `/api/` is served, and `/api/v1/dx/*` gets 401 without a session.
- **uvicorn 0.41.0:** `HANDLED_SIGNALS` = SIGINT and SIGTERM only. Handlers are installed with `signal.signal` and restored afterwards, and captured signals are re-raised with `raise_signal`. A second SIGINT sets `force_exit`, which skips `lifespan.shutdown()`. `timeout_graceful_shutdown` is accepted by `run`. `DxShutdown` (not a `KeyboardInterrupt`) propagates through `uvicorn.run`'s `except KeyboardInterrupt`. Design §7.2 is accurate on all of these.
- **Session and boundary shapes:** the store table is `records(kind,id,body)`. `valid_session` requires exactly `{csrfToken, expiresAt}`. The cookie is `studio_session` with HttpOnly/SameSite=Strict/Max-Age 86400/Path=/. A session is required only under `/api/`. The exact Origin is required on every mutation. The Problem body is `{code, message, requestId, retryable, …details}`.
- **Studio response shapes the CLI maps:** the preflight record has `status ∈ {ready, blocked}` and `diagnostics[].severity/code`. `runs.start` raises 422 `ADMISSION_REJECTED` with `diagnostics=errors`, or 409 `RESOURCE_BUSY`/`PREFLIGHT_STALE`. A `prepare_backend_task` `Problem` leads to run `reason="PROVIDER_TASK_PREPARATION_FAILED"`, cleanup `complete`. Run records carry `snapshotId`/`stateVersion`. `Command{kind, expectedStateVersion}` returns 409 `STATE_CONFLICT`. Paging is `{items, nextCursor}` with limit ≤ 200. `validate_installed_binding` matches the attribute list in `debug-session.md` §10.0. `runs.shutdown()` cancels runs and then calls `close_backend_owner()`.
- **SDK:** `PublicExecutionService(root, host, providers, *, max_runtime_seconds ≤ 3600, cleanup_budget_seconds ≤ 60, recovery_bindings=())` is exported from `xverse.maestro.execution` at `ba3439a7`.
- **Formal identity helpers:** `installation.implementation_files(roots=None)`, `implementation_preimage(platform_revision, files, provider_version)`, `package_root`, and `PLATFORM_REVISION` in `xverse_studio.xdl` exist as DX-T004 step 0 uses them.
- **HDK builder equalities, recomputed on `m0-final` and its trust candidate** (all true): `bundleManifestDigest`, `buildReceiptDigest`, `verificationReceiptDigest == H(C(verification))`, `H(C(tools)) == inputs.toolIdentityDigest == approvedToolIdentityDigest`, `sourceRevision`. The receipt `templates["platform.repl"|"platform-no-irq.repl"].sha256` values equal the pinned constants, and `artifacts.model.sha256` equals the `libVtop.so` member. The bundle manifest has a top-level `buildReceiptDigest` and `files[]`.
- **License sources match `hdk.md` §6.4:** Verilator `LICENSE` and `Artistic` have the stated sizes and SHA-256 values. `verilated.h` states `LGPL-3.0-only OR Artistic-2.0`. Renode and RVI licenses are 1 424 B and 1 089 B. The platform `LICENSE` at `e1eb2ca5` is 11 357 B.
- **Reference firmware, `link.ld` and RTL at `e1eb2ca5`:** the sample/probe sequence, failure codes and expected mailbox tuples in DX-T003 are consistent with them. `START` clears `done` synchronously, so the masked probe poll is valid.
- **`.gitignore`:** it ignores `build/` and `__pycache__/`, so the DX-T003 clean-tree rule holds.
- **`uv.lock`:** it records no scripts or wheel package lists, so `uv lock --check` is unaffected by the pyproject edit.
- **Acceptance mapping:** every LA, BD, CN, SC/SCH, RC, LC, PH, E, FR, DP, FP, OW, RR, TT, NS, IS, PA, MM, EV, XS, CL, IT, UI, JU, T3 and SW case is cited by at least one DX-AC row.
- **Allowlist vs tasks:** the per-task file counts (T003 14, T004 32, T005 5, T006 21, T007 5, T008 7, T010 5, T011 1) equal the file lists in tasks.md. DX-T009 is the exception (see I-10).

## Findings

### DXC1R5-I-01 — Blocker — The dev-lane launch rejects `--renode-root` without the formal bundle and trust flags
- **Location:** design.md §1 "Formal flags" (line 22), §2.1 (line 61), §4.1 step (4) (line 162), §7.2 Argument hand-off (2) (line 218) and the DX option table (line 226). Affects tasks.md DX-T004 (LA-03), DX-T006 (NS-*, IS-*, PA-*, MM-*, EV-*, RR-01, OW cases launched with `--dx-*`), DX-T009 L-12/L-17, and acceptance DX-AC17 (1).
- **Evidence:** the design requires the development launcher to run with "only `--renode-root`" (no `--rtl-reference-bundle`/`--rtl-trust-record`). §4.1 gives the exact command `xverse-studio-dx --data-dir <dev root> --renode-root <renode> --dx-hdk … --dx-hdk-trust … --dx-policy … --local-client`. §7.2 declares `--renode-root` only as a *read-only mirror*, removes only the DX options, and hands "every other token, in order, … unchanged" to `xverse_studio.host.launcher.main()`. That unchanged parser at `d2f11311` (launcher.py lines 70–72) does: `if any(rtl_options) and not all(rtl_options): parser.error("--renode-root, --rtl-reference-bundle and --rtl-trust-record must be selected together.")`. So every documented dev-only launch exits 2 before `create_app`. The glossary states both "all or none, as in `xverse-studio`" and "`--renode-root` alone is also required by the dev lane". As written these cannot both hold under pass-through.
- **Recommendation:** decide and record the rule. Options:
  - (a) Give the dev lane its own option (e.g. `--dx-renode-root`). It is consumed by DX, never passed through, and must equal `--renode-root` when both are given.
  - (b) Define precisely when DX removes `--renode-root` from the hand-off copy (bundle and trust both absent), and state the consequence: Studio then enrolls no formal provider.

  Then update §4.1, §7.2, the option table, LA-01 messages, LA-02/CN-07, the NS/RR fixtures and DX-AC17 consistently. Add an LA case launching with `--renode-root` plus `--dx-*` and no formal flags.

### DXC1R5-I-02 — Major — `POST /api/v1/dx/projects` with an Idempotency-Key cannot call `Projects.create` inside `Store.idempotent`
- **Location:** dev-xdl.md §4 ("`POST /api/v1/dx/projects` (Idempotency-Key) … → `Projects.create(…)`"). cli.md §6 sends a fresh key on inputs PUT, admission and retention requests. tasks.md DX-T004 (`SDX:api.py`, DP-02, DP-07, CL-03…CL-05 via DX-T005).
- **Evidence:** Studio's only idempotency primitive is `Store.idempotent(principal, route, key, payload, fn)`. It opens `store.tx()` (`BEGIN IMMEDIATE`) and calls `fn(db)`. `Projects.create(...)` has no `db` parameter and opens its own `self.store.tx()`. `Projects.mutate` does the same. Nesting them takes a second SQLite connection that waits on the outer RESERVED lock. Measured with Studio `d2f11311` (`scratch/ir5/chk/nested_tx.py`, `fn` = `store.put` without `db`): `OperationalError database is locked` after 15.0 s, which would surface as a 500 `INTERNAL_ERROR`. The contract does not say how idempotency is achieved for project creation, nor whether the inputs PUT honours or ignores the key the CLI sends.
- **Recommendation:** specify the mechanism per DX mutation route. Options:
  - Project create is not idempotent (no key; `ide-init` and `retarget --new-project` handle duplicates by name).
  - Create outside the idempotency transaction, then record the key→projectId mapping in a second step, with stated behaviour on a crash between the two steps.
  - The PUT inputs route ignores `Idempotency-Key` (revision-guarded by `If-Match`).

  Also state for admission (A11) and the retention routes that `Store.put` must be called with the transaction's `db`.

### DXC1R5-I-03 — Major — `retarget` (DX-T005) depends on IDE template generation that DX-T007 creates
- **Location:** tasks.md DX-T005 (line 67: "CLI core incl. `retarget`"; tests CL-01…CL-25, CL-27…CL-35 "except the `ide-init` parts") and DX-T007 (line 71). cli.md §5 `retarget` step 5 (line 73). CL-31, CL-32 (lines 159–160). ide-templates.md header ("Task: DX-T007 (`SDX/cli/ide.py` …) … embeds them as byte-identical constants").
- **Evidence:** `retarget` step 5 regenerates `.vscode/launch.json`/`tasks.json` (or writes previews to `.xverse-dx/ide/`) "per `ide-templates.md` §3". The template constants and renderer live in `SDX/cli/ide.py`, which only DX-T007 creates, and DX-T007 depends on DX-T005. CL-31 asserts "unmodified `launch.json` regenerated". CL-32 asserts "a user-modified `launch.json` is left unchanged and a preview written". Neither can be implemented or executed in DX-T005. The test-ownership rule ("a case is written by the task that can execute it") is broken, and the implementer must choose between pulling `ide.py` forward, duplicating the templates in `workspace.py`, or deferring part of `retarget`.
- **Recommendation:** use one of these:
  - Move `retarget` step 5 and CL-31/CL-32 (or their IDE-file clauses) to DX-T007, and state what `retarget` does in DX-T005 without IDE files.
  - Move `SDX/cli/ide.py` (templates and renderer) into DX-T005's file list, leaving DX-T007 with `ide-init` wiring and the IT cases.

  Update `implementation-files.json` tasks accordingly.

### DXC1R5-I-04 — Major — DX-T010's dependencies omit tasks whose outputs its step 0 re-runs and whose files it shares
- **Location:** tasks.md line 7 (execution order "DX-T010 after DX-T005 and the accepted 024 M2") and DX-T010 "Depends on: DX-T005, original 024 M2" (line 92). Step 0 (4) (line 93). design.md §13 table row DX-T010. Studio 003 tasks "Order".
- **Evidence:** step 0 (4) re-runs "all tests of DX-T003…DX-T008 and the DX-T009 live procedures L-01, L-07, L-11h, L-12, L-16b, L-17, R-1". It may also edit `PAUSE_QUALIFICATION`, which DX-T009 sets from measurements. DX-T010 also extends `SDX:cli/main.py` and `test_dx_cli.py`, which DX-T007 extends, and `DEV:qualification.py`, which DX-T009 edits. The stated dependency graph lets DX-T010 start right after DX-T005 (with M2), in parallel with DX-T007/T008/T009. Its done condition then cannot be met (UI and IT tests and the L-procedures may not exist yet), and parallel edits to the same files conflict.
- **Recommendation:** make DX-T010 depend on DX-T009 (and so on DX-T007/T008), or on M1-DX acceptance. Update tasks.md line 7, the DX-T010 header, design.md §13 and the Studio 003 order. State whether the DX-T010 step 0 re-baseline starts from the accepted M1-DX candidate.

### DXC1R5-I-05 — Major — `POST /dx/sign-in` needs a form parser Studio does not ship
- **Location:** local-client-credential.md §6 "Exchange: `POST /dx/sign-in` (form-encoded `t=<token>` …)" and "Page: … `<form method="post" action="/dx/sign-in">`". tasks.md DX-T004 (`SDX:api.py`, LC-19…LC-22). design.md §2.3 ("dependencies unchanged; `uv lock --check` passes unchanged").
- **Evidence:** `python-multipart` is not in Studio's `uv.lock`/venv. Writing the route with FastAPI's `Form()` fails at route registration on FastAPI 0.135.1. Checked: `RuntimeError: Form data requires "python-multipart" to be installed` (`scratch/ir5/chk/form_check.py`). Adding the dependency is forbidden, so the implementer must design the parsing alone: accepted `Content-Type`, duplicate or missing `t`, extra fields, size limit, and percent-decoding. Those choices decide what LC-20/LC-22 accept.
- **Recommendation:** specify the exact parsing. Example: require `Content-Type: application/x-www-form-urlencoded`; take `await request.body()` (already bounded by the middleware); `urllib.parse.parse_qs(body.decode("ascii"), strict_parsing=True, max_num_fields=1)`; exactly one `t` of 43 URL-safe characters; anything else → the 400 page. Add an LC case for a duplicate or extra field.

### DXC1R5-I-06 — Major — The preflight call the CLI maps names a route that does not exist and omits the required body
- **Location:** cli.md §3.2 item 1 (line 41: "`POST /api/v1/projects/{id}/preflight` → 200 with `status`"). cli.md §5 `run` and `debug` ("preflight with `providerId:"renode.verilator.dev"`"). tasks.md DX-T005.
- **Evidence:** Studio `d2f11311` serves `@app.post("/api/v1/projects/{projectId}/preflights")`, plural (app.py line 600). The body model `Selection` requires `revision: int ≥ 1` and has optional `systemRef`/`deploymentRef`/`scenarioRef` (default `providerId` `"studio.reference"`). `runs.preflight` raises `REVISION_CONFLICT` when `revision` is not current. cli.md never states the preflight body, its `revision` source (the revision returned by the inputs PUT or the project `GET`), or whether the refs are sent. junit-mapping.md §2 uses the correct `…/preflights` path, so the two contracts disagree.
- **Recommendation:** in cli.md §3.2/§5, fix the path to `/api/v1/projects/{projectId}/preflights`. Specify the body exactly as `{"revision": <revision from the inputs PUT response/ETag>, "providerId": "renode.verilator.dev"}` with no refs, and state the `REVISION_CONFLICT` handling.

### DXC1R5-I-07 — Nit — The argv hand-off mechanics leave small choices open
- **Location:** design.md §7.2 Argument hand-off (1)–(2), Injection (line 220).
- **Evidence:** the DX parser declares both the DX options and the mirror options, and is applied with `parse_known_args`. Its `remaining` list therefore omits the mirror options, which must still reach Studio, so the implementer has to write a separate token filter. The filter's rules are not stated: `--opt=value` vs `--opt value`, valueless flags (`--local-client`, `--formal-disposable-root`), and a value that begins with `--`. The `--port` mirror defaults to `None`, yet `LocalClientIssuer(port=…)` needs Studio's default `8765`. "An absent `installed_providers` becomes `{dev}`", but `_owned_main` passes `installed_providers=None` explicitly when no provider is enrolled.
- **Recommendation:** specify a two-parser approach: a DX-only parser yields `rest`, and a mirror parser reads `rest` without consuming it. Give the port default (8765) and treat `None` as absent. Add LA cases for `--dx-hdk=/x` and `--dx-hdk /x`.

### DXC1R5-I-08 — Nit — CN-07 compares Studio's options with a mirror that is a subset by design
- **Location:** design.md §7.13 CN-07 ("the Studio option set equals the mirror in §7.2 (parsed from `xverse-studio --help`)").
- **Evidence:** the §7.2 mirror holds nine options. `xverse-studio --help` also lists `--static-dir`, `--autoverse-root`, `--autoverse-native-bridge`, `--migration-backup` and `-h/--help`. As written, CN-07 fails at the pinned base.
- **Recommendation:** pin CN-07 to the full option list of §3.2 (as a constant in the test), and separately assert that the mirror is a subset of it.

### DXC1R5-I-09 — Nit — RC-01 has no defined path for the sample `link.ld`
- **Location:** tasks.md DX-T004 RC-01 (line 51); test environment variables (line 7).
- **Evidence:** RC-01 parses "the sample `link.ld`". That file is not in the HDK roster (`hdk.md` §2). The only platform path variable, `DX_PLATFORM_CONTRACTS`, points at `specs/025-…/contracts`.
- **Recommendation:** add a variable (e.g. `DX_SAMPLE_WORKSPACE`) or state the path derivation relative to `DX_PLATFORM_CONTRACTS`.

### DXC1R5-I-10 — Nit — DX-T009's allowlist entry for `test_dx_formal_preservation.py` has no stated content, and Studio 003 adds conflicting text
- **Location:** implementation-files.json (`tests/integration/test_dx_formal_preservation.py` tasks include DX-T009). tasks.md DX-T009 (line 81, which lists only `DEV:qualification.py` and evidence). Studio 003 tasks.md DX-T009 ("complete `tests/integration/test_dx_formal_preservation.py`"). Studio 003 plan.md §3 ("the CLI never mints browser logins", which contradicts design D-DX08 and `studio --open`). Studio 003 plan.md §5 lists FU-2 twice.
- **Recommendation:** either state the DX-T009 change to that file (which cases) or drop DX-T009 from its `tasks`. Correct the Studio 003 sentence and the duplicate.

### DXC1R5-I-11 — Nit — The launcher's exit status after a signal-initiated shutdown is defined only for SIGHUP
- **Location:** design.md §7.2 Signals and shutdown; LA-07 ("exit status 0"); LA-08, LA-09, NS-18, NS-20, NS-21.
- **Recommendation:** state the exit status for each path: SIGHUP/SIGTERM graceful, single and double SIGINT, port-bind `SystemExit(1)`, `parser.error` (2), and the abandoned fallback. Also state whether `DxShutdown` subclasses `BaseException`.

### DXC1R5-I-12 — Nit — The RR-04 fixture and the prune class precedence are unclear
- **Location:** runtime-roots.md §5 Inventory (line 34); §8 RR-04 (line 53).
- **Evidence:** RR-04 says "keep=1 and three old roots" but expects four classes (`kept-recent`, `removable`, `unresolved`, `active-run`). A root can match several classes, e.g. a strand's root has both an `attempted` ledger entry and an `unknown` run record. No precedence is given, although the plan output and fingerprint include the class.
- **Recommendation:** state the fixture's root count and order. Define class precedence: `unreadable` > `live` > `active-run` > `unresolved` > `kept-recent` > `removable`.

### DXC1R5-I-13 — Nit — Some test environment variable values are not given exactly
- **Location:** tasks.md line 7.
- **Evidence:** `env.sh` exports `RENODE_ROOT`, `RVI_ROOT`, `RTL_BUNDLE`, `RTL_TRUST_CANDIDATE`, but not `VERILATOR_SRC`, `DX_HDK`, `DX_HDK_TRUST`, `DX_BWRAP`, `DX_PLATFORM_CONTRACTS` or `RTL_BUNDLE_M2`. tasks.md describes most of them in prose. `VERILATOR_SRC` is the source tree at `$VSDX_ROOT/src/verilator-5.032`. `DX_HDK_TRUST` is presumably `build/virtual-hdk/m55-apb3-reference-hdk-1.0.0.trust-candidate.json`, but this is not stated.
- **Recommendation:** give the exact value or derivation for each variable, or a sourced snippet.

### DXC1R5-I-14 — Nit — DX-T010 step 0 does not say which "sample workspace" it retargets
- **Location:** tasks.md DX-T010 step 0 (3) ("retarget the sample workspace (`xverse-dx retarget --write`)").
- **Evidence:** run on the committed `HDK:sample-workspace/`, it would write `.xverse-dx/` and could rewrite `.vscode/tasks.json` inside the HDK clean-tree directory. That path is not allowlisted for DX-T010 and is "not edited after DX-T003".
- **Recommendation:** state that it is the L-07 scratch copy.

### DXC1R5-I-15 — Nit — SC-02's expectations only apply to `/api/v1/dx/*`
- **Location:** tasks.md DX-T004 SC-02 ("DX routes: no cookie → 401 …").
- **Evidence:** `/dx/sign-in` is deliberately outside `/api/` and needs no session (LC-19/LC-22).
- **Recommendation:** restrict SC-02 to `/api/v1/dx/*`, and reference LC-22 for `/dx/sign-in`.

### DXC1R5-I-16 — Nit — The schema validator for the DX package is not named
- **Location:** hdk.md §7 checks 1 and 3; `DEV:policy.py`; dev-xdl.md §3 `apply_inputs` ("validate against the Studio schema copy").
- **Evidence:** the schemas are Draft 2020-12. `jsonschema` 4.26.0 is present only as a transitive dependency of `xverse-xdl`. Format checking (`jsonschema[format]`) and duplicate-key and float refusal need pre-parsing.
- **Recommendation:** name `jsonschema.Draft202012Validator` (with or without a format checker) and state that direct use of the transitive dependency is accepted.

### DXC1R5-I-17 — Nit — The CL-20 stimulus cannot be produced through the normal CLI path
- **Location:** cli.md §7 CL-20 (line 148).
- **Evidence:** with one dev session already active, the CLI's preflight is blocked with `RTL_DEV_OWNER_BUSY`, so the CLI exits per §3.2 rule 1 and never posts `/runs`. Getting a 422 `ADMISSION_REJECTED` at start requires the session to become active between preflight and start. The fault binding or hook that does this is not specified.
- **Recommendation:** name the fixture, for example a fault binding whose readiness is ready at preflight and returns `RTL_DEV_OWNER_BUSY` at `runs.start`'s recheck.

### DXC1R5-I-18 — Nit — Where `launcherInstanceId` comes from is unspecified when the dev lane is absent or the root name collides
- **Location:** design.md §7.2 (`DxContext(…, launcher_instance_id)`); runtime-roots.md §2 (a new `launcherInstanceId` on a name collision, up to 3 attempts); local-client-credential.md §3 (the credential file carries `launcherInstanceId`).
- **Recommendation:** state that the launcher generates the ID once, that a root-name collision regenerates it before `DxContext` and the credential file are built, and which value is used without `--dx-*`.

## Counts

- Blocker: 1 (DXC1R5-I-01)
- Major: 5 (DXC1R5-I-02 … DXC1R5-I-06)
- Nit: 12 (DXC1R5-I-07 … DXC1R5-I-18)
- Total: 18
