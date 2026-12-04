# Canonical design — 025 Virtual Silicon Developer Experience (DX)

**Feature:** platform 025 / Studio 003. **Design version:** 1.5 (successor 5, after EGM cycle-1 rounds 1–4 and the confirmation round; final under the recorded closing rule). **Date:** 2026-11-28.
**Maturity:** every item is **PLANNED**; every acceptance case is **NOT_RUN**. Probes P1–P10 (§3.3) are exploratory evidence only.
**Review state:** round 1 (1/27 Blocker/Major), round 2 (2/19), round 3 (1/25), round 4 (1/24) and the confirmation round 5 (2/15) reports are retained unedited under `egm/reviews/cycle-1/`; dispositions in `egm/dispositions/cycle-1-round-{1,2,3,4,5}.md`; closing rule in `egm/review-status.md`. These `egm/` paths and the 024 paths cited below are external context, not required to read this design.
**Owner:** this document (`xverse-platform`) owns requirements, architecture, contracts and allowlist; `xverse-studio/specs/003-virtual-silicon-dx/` allocates Studio work only.

Reading order: `START_HERE.md` → `spec.md` → this document → `contracts/` → `tasks.md` → `acceptance.md` → `implementation-files.json` → `traceability.json`.

## 1. Vocabulary (self-contained)

| Term | Meaning |
| --- | --- |
| **X-Verse Studio (Studio)** | Local web application of `xverse-studio`: Python FastAPI backend on `127.0.0.1` + React frontend; started by a launcher with a *data root* (database and files). |
| **XDL** | X-Verse's canonical model language with five resource kinds (Component, System, Deployment, Scenario, Profile). A **Profile** registers a JSON schema for an extension payload; a **blueprint** is a packaged XDL document set. |
| **Experiment-lite parameters** | The already-registered profile `io.xverse.experiment` 0.1 lets a Scenario's `extensions["io.xverse.experiment"]` (kind `scenario-intent`) carry a closed list of typed `parameters` `{id, valueType, value, unitSemantics}`; DX encodes its session inputs there (§7.1). |
| **Provider / installed binding** | Studio plug-in executing runs for one `providerId`, reached through a binding (descriptor, readiness, dispatch). |
| **Preflight / frozen inputs** | Side-effect-free admission before a run / exact documents and identities captured for the run. |
| **Maestro, service root, claim** | Platform lifecycle service (`xverse.maestro`, its public SDK = "SDK"). `PublicExecutionService` owns runs under a *service root*; each start writes a durable *claim*, at most 128 per root, never deleted. |
| **Predecessor claim / retirement (SDK rule)** | After a backend restart every claim already in a service root belongs to a predecessor; the SDK refuses new starts in that root until each is *retired* by a host-permitted receipt (feature 023). The formal lane has no retirement surface (FU-1). The dev lane avoids the rule: every launch uses a fresh dev runtime root (§7.8). |
| **Formal post-restart fence (existing 024 behavior)** | The formal owner refuses every run after a Studio restart while its data root holds formal claims without verified retirement (`PRIOR_CLAIMS_NOT_RETIRED`); 024 has no surface to create formal retirements (FU-1). A formal data root is therefore usable across restarts only while it holds no claims. |
| **Formal flags** | Exactly the three `xverse-studio` options `--renode-root`, `--rtl-reference-bundle`, `--rtl-trust-record` (all or none, enforced by Studio's parser). They enroll the formal provider and are forwarded to Studio only as the complete trio. The developer lane never uses them; it takes its own `--dx-renode-root` (§7.2). |
| **Disposable formal data root** | A data root the operator designates with `--formal-disposable-root` for `xverse-dx test`; the launcher accepts the designation only while the root's formal ledger holds no claim (§7.12). Its formal claims are consumed and the root is discarded after the job. |
| **Stranded run** | A Studio run record left in state `unknown` because its launcher was killed during the run; Studio counts it toward its four-active-runs limit (all providers) and retention protects it (existing behavior; follow-up FU-2). DX never blocks on strands (§7.8). |
| **Argus source** | One immutable evidence stream of a run in the platform evidence store (`xverse.argus`). |
| **Autoverse** | Another, unrelated Studio provider family (`--autoverse-root`); DX passes its options through unchanged. |
| **Snapshot** | The frozen, digest-protected copy of a project revision's documents, provider identity and capability digest that every preflight and run refers to. |
| **`m55-rtl-reference`** | Studio's static formal blueprint (024): the six-resource formal project template with unresolved artifact tokens; `rtl_cosim` is its Studio module. |
| **X-COM** | Platform communication subsystem; unused by DX. |
| **Formal lane** | 024 path: provider `renode.verilator`, one qualified receipt-bound reference firmware accepted only if listed in an operator *trust record*; two-snapshot oracle yielding a **firmware verdict** (`pass/fail/unknown`, what firmware reported) and a **case assessment** (`pass/fail/indeterminate/error`, whether the outcome matches the case; the disconnected-IRQ case passes when firmware fails as expected). |
| **Developer lane** | New exploratory path: provider `renode.verilator.dev`; fresh ELFs under a host policy; optional GDB; produces **observations** only (the four RAM mailbox words at session end, never a verdict). Its resource namespace (lane namespace) is `org.xverse.studio.rtl-dev`; it uses the registered profile `io.xverse.experiment`, no profile of its own. |
| **Pause qualification** | Measured property that halting or stepping the CPU under GDB does not advance or disturb the RTL relative to an unhalted run; recorded per mode (`breakpointHalt`, `instructionStep`, `pendingIrqHalt`, `stepWithPendingIrq`) by DX-AC09 (`debug-session.md` §8). Design assumption, tested by PA-09: an MMIO access is atomic within one CPU instruction in Renode and a halt falls between instructions, so no partially performed APB transfer is observable. |
| **`P` (probe poll count)** | Number of `STATUS` polls the probe firmware needed until `DONE`, stored in mailbox `result`; equal `P` across runs means the RTL advanced identically. `P_base1/2` unhalted baselines, `P_halt`, `P_step`, `P_pend`, `P_read`, `P_delay` per PA case. |
| **Bootstrap** | Studio's existing one-use browser sign-in token (valid 300 s), written to `<data-root>/bootstrap.json` at launcher start; a browser session lasts 24 h. |
| **Socket witness / PID-namespace teardown** | After stop, the owner polls the GDB socket every 20 ms until it refuses connections (witness); killing the outer `bwrap` makes the kernel kill every process of the sandbox's PID namespace (teardown). |
| **Formal identity** | The formal provider's `implementationDigest`/`installationDigest` (024 `installation-identity.md` §4–§5). Its implementation inventory hashes **every** `.py`/`.json` file under the installed packages `xverse_studio`, `xverse` and `xverse_xdl`. |
| **DX package** | New top-level Python package `xverse_studio_dx` shipped in the Studio wheel beside `xverse_studio`; outside the formal inventory (§2.3). `SDX/` = `services/studio-api/src/xverse_studio_dx/`; `SP/` = `services/studio-api/src/xverse_studio/`; `DEV/` = `SDX/provider/` (the dev provider). |
| **DX launcher** | Console program `xverse-studio-dx` (in the DX package): parses only its own options, hands every other argument unchanged to the unchanged `xverse-studio` launcher, and adds the dev lane, the local client credential, browser sign-in and two offline maintenance modes (§7.2). |
| **Fence** | An owner refusing all new runs. Formal lane (024): after a restart while the root holds formal claims (`PRIOR_CLAIMS_NOT_RETIRED`) or after an unknown cleanup; remedy only a fresh data root until FU-1. Dev lane: after an unknown cleanup, lost backend task or failed socket witness within a launch (`RTL_DEV_OWNER_RECOVERY_REQUIRED`); remedy: restart the launcher (a new dev runtime root is used). Dev owner states: `available`, `fenced`. |
| **A-001 closed child environment** | Accepted 024 amendment: the Renode child gets exactly `DOTNET_EnableDiagnostics=0`, private `HOME`, private `TMPDIR`, `XVERSE_TRACE_MODE=none`. |
| **Nine phases** | 024 lifecycle graph `fw-prepare, fw-start, ip-prepare, ip-start, cpu-prepare, cpu-start, cpu-ready, fw-ready, ip-ready`; only `cpu-start` launches a process. |
| **`C(x)` / `H(b)`** | 024 canonical JSON (`sort_keys`, compact separators, UTF-8, no NaN, no trailing newline) / `"sha256:"+hex(SHA-256(b))`. |
| **M0 bundle** | 024's qualified eight-file reference package `build/rtl-verification/bundles/m0-final` (qualification `20261128T101923Z-db0316dd`). |
| **HDK** | Virtual hardware development kit: immutable data release (model, two reviewed platform descriptions, header, provenance, docs, manifest `xverse.virtual-hdk/1.0`), trusted only by an operator trust record. |
| **Dev policy** | Operator JSON `xverse.dx-policy/1.0` enabling/bounding the dev lane. |
| **Firmware admission / inbox** | Backend check + content-addressed storage of a developer ELF (`urn:xverse:dev-firmware:sha256:<hex>`) / `<data-root>/dx/inbox/` where the CLI drops ELF bytes. |
| **Session** | One dev Studio run. `kind=run` (unattended, bounded) or `kind=debug` (one GDB connection). "Run" alone = Studio run record; `xverse-dx run` = CLI command creating a `kind=run` session. |
| **Sandbox / forwarder** | `bwrap (outer) → bwrap (PID-1 init) → renode` with private network/PID/IPC/UTS namespaces / code inside Renode serving the Unix socket, relaying GDB Remote Serial Protocol (RSP) to the stub on `127.0.0.1:3333` inside the sandbox and filtering aperture memory packets. |
| **Workspace key** | `w-` + 16 random hex, generated once by `xverse-dx ide-init`. |
| **Local client credential / browser sign-in** | A Studio session (cookie + CSRF token) minted by the DX launcher for local CLIs and written to a 0600 file outside the data root (§7.3) / a one-use, 120 s token minted for an authenticated CLI that a browser exchanges once at `/dx/sign-in` for an ordinary Studio browser session (§7.3). |
| **Dev runtime root (`<RR>`)** | `<data-root>/platform-runtime/renode.verilator.dev/l-<UTC start>-<8 hex>/`: created by one launcher instance and used only by it (service root, staging, ledger, dev evidence); older roots are kept for history and pruned explicitly (`contracts/runtime-roots.md`). |
| **Cortex-Debug** | VS Code extension `marus25.cortex-debug` 1.12.1. |
| **STV-T / RV-T / RV-AC** | 024 Studio tasks / 024 platform tasks / 024 acceptance cases. |
| **DX addendum** | Input package `xverse-dx` (pre-inspection) that fixed the stable IDs; superseded where §17 says so. |
| **EGM** | Elephant–Goldfish Model review (author "Elephant", fresh-context reviewers "Goldfish"). The cycle-1 closing rule actually applied (recorded in `egm/review-status.md`): after round 4 one final repair (successor 4) and one fresh three-role confirmation round; its findings are repaired in this successor 5, and implementation then starts without a further round. This is not EGM convergence (two consecutive clean rounds). |
| **REF-002 / SADS** | System Architecture Design Specification v0.1; IDs `XVE-SYS-nnnn` in `docs/architecture/sads-requirements-traceability.json`. |
| **Model tiers** | Astra, Sol, Terra, Luna: agent model tiers used only for task-based recommendations (§13). |
| **v1.0 … v1.5** | This design before review / successors 1–5. |
| **Palladium** | Commercial hardware emulator; parity is a non-goal. |

## 2. Deployment model, milestones, preserved boundary

### 2.1 Deployment model and roles
One Linux x86_64 workstation, one Unix account: Studio, DX launcher, CLI, VS Code and GDB run as the same effective UID. Roles of that UID: **host operator** (launches Studio, builds the HDK with `build_hdk.py`, writes HDK trust and dev policy, runs maintenance) and **embedded developer** (workspace, builds, debugging). The **hardware engineer**'s contribution in 025 is the committed HDK sources (`examples/rtl-cosim/virtual-hdk/m55-apb3/`: header, README, notices) and the qualified M0 bundle (024); they have no runtime presence. Distributing HDKs from another host is out of scope (DX7). Multi-user hosts are non-goals. **Data roots (the supported configuration):** development uses its own data root, launched with the dev options (`--dx-renode-root`, `--dx-hdk`, `--dx-hdk-trust`, `--dx-policy`) and without the formal flags; the verification engineer's formal data root is separate; `xverse-dx test` uses a third, disposable, headless one (§7.12). Running both lanes on one data root is accepted by the launcher but **not a supported configuration**: every Studio restart (routine for developers) fences that root's formal lane once it holds formal runs (024 post-restart fence, FU-1). It is used only as a deliberate test fixture in the named acceptance cases DX-AC01 (a, b) and DX-AC16b (identity preservation, formal oracle under the DX launcher, rollback); passing them does not make it supported. Browser use: one interactive instance per browser profile (§7.3). DX never changes the formal post-restart fence: a formal data root behaves exactly as with `xverse-studio`. Host prerequisite: unprivileged user and network namespaces available to the UID (e.g. `kernel.apparmor_restrict_unprivileged_userns = 0` or an AppArmor profile allowing `bwrap`); `doctor` checks it (`sandbox`).

### 2.2 Milestones

| Label | Content | Status | Tasks | Closing cases |
| --- | --- | --- | --- | --- |
| Original 024 M0 | qualified `m0-final` bundle | prerequisite, done | RV-T001..T004 | 024 RV-AC |
| Original 024 M1 | Studio native formal runs; A-001 | prerequisite, done: platform `e1eb2ca5164b07c7888577b224ff9194bfea7646`, Studio `ed193be7bfc261cb9b9dd70bedd66e8786f447ed` (code `d2f11311…`) | STV-T001..T006 | 024 RV-AC |
| Original 024 M2 | VCD, import, comparison, rerun | in progress: platform RV-T005 and its repair successor r1 on `feature/024` (head `67ae3c52b`; bundles `m2r1-none`, `m2r1-vcd`; amendments A-003, A-004; A-002 proposed); Studio STV-T007..T010 not delivered (Studio head `ed193be7`). Prerequisite for DX4 only (DX-T010 step 0 rebases onto the accepted M2 pair; DX4 itself uses only M1 routes) | RV-T005, STV-T007..T010 | 024 RV-AC |
| **M0-DX** | this package (successor 5) | target | DX-T001, T002 | design gate: passes when this successor repairs every Blocker/Major of the cycle-1 confirmation round with dispositions recorded (closing rule, §1 "EGM"); it is not convergence; the user's explicit acceptance is requested only for the final implemented candidate (DX-AC16e/f), not for M0-DX |
| DX1 / DX2 / DX3 | descriptive groupings, never accepted separately: DX1 HDK + admission + `kind=run` + CLI core; DX2 debug attach + MMIO/pause semantics + IDE templates (incl. DX-AC06); DX3 Studio visibility (DX-AC12's Studio clause belongs here) | target | — | informative |
| **M1-DX** | DX1+DX2+DX3 | target | DX-T003..T009 | DX-AC01..14, DX-AC16a..e, DX-AC17 |
| **DX4** | headless formal JUnit | target | DX-T010, T011 | DX-AC15, DX-AC16f |
| DX5 / DX6 / DX7 | RTL-time correlation / native VS Code extension / HDK registry | deferred | — | — |

Operator setting, not a milestone outcome: with policy `debug.enabled=false` debugging is disabled and `xverse-dx debug` exits 3 `RTL_DEV_POLICY_LIMIT`. DX-AC07 failure prevents M1-DX. Task IDs are the stable addendum IDs; execution order follows the dependency column of §13 (DX-T006 precedes DX-T005). DX-AC09 UNSUPPORTED → M1-DX only with recorded user acceptance; the descriptor then keeps the measured mode(s) `unqualified`/`unsupported` (`debug-session.md` §2).

### 2.3 Preserved boundary and formal identity (single definition)
**Unchanged** = the `forbiddenPaths` of `implementation-files.json`: `xverse-platform:specs/024-rtl-verification-studio/**`, `xverse-platform:examples/rtl-cosim/m55-apb3/**`, `xverse-platform:src/**`, `xverse-platform:xdl/**`, `xverse-studio:services/studio-api/src/xverse_studio/**` (the **entire** formal-inventory package), `xverse-studio:specs/{001,002}-*/**`.

Consequence (024 `installation-identity.md` §4; Studio `installation.implementation_files`, `PACKAGE_ROLES`): the formal implementation inventory is every `.py`/`.json` under the installed `xverse_studio`, `xverse` and `xverse_xdl` packages, and its preimage also contains `PLATFORM_REVISION`. 025 therefore (a) changes no file under `SP/`, (b) does **not** re-pin `xverse-xdl` and adds nothing to the platform wheel (no new XDL profile), and (c) places all Studio code in the separate top-level DX package `SDX/`. The formal `implementationDigest` and `installationDigest` are byte-identical before and after DX installation (FP-02), so formal run receipts, trust, history and any future formal retirement receipts (FU-1) are unaffected. What differs between launchers is only the set of installed providers: under `xverse-studio-dx` with the dev lane enrolled, Studio's capability digest (the digest of **all** provider descriptors, frozen into every snapshot and preflight) includes the dev descriptor, so formal snapshots taken under `xverse-studio` and under `xverse-studio-dx` carry different `capabilityDigest` values and the generic comparison reports that field as different; formal admission is unaffected (`PREFLIGHT_STALE` compares within one launcher lifetime). The dev descriptor holds only static facts (§7.6; `debug-session.md` §2), so that value is stable across dev policy edits, HDK changes and root rotation and changes only with the DX/Studio code (dev `implementationDigest`) or the dev lane's availability (an `UnavailableProvider` descriptor carries its code) (XS-07). A DX launch without `--dx-*` installs exactly the providers `xverse-studio` installs, so its capability digest equals `xverse-studio`'s (LA-02).

Existing Studio files modified (all outside the formal inventory, additive):

| File | 024/002 tasks | DX edit | Preserved behavior |
| --- | --- | --- | --- |
| `services/studio-api/pyproject.toml` | RV-T001/STV-T001 | wheel `packages` += `src/xverse_studio_dx`; scripts `xverse-studio-dx`, `xverse-dx` | dependencies and `xverse-studio` entry unchanged; `uv lock --check` passes unchanged |
| `apps/studio-web/src/features/hardware/HardwareVerificationPanel.tsx`, `…/hardware.css` | STV-T001/T005 | lane badge; route dev projects to the new panel | formal projects render identically (UI-07) |
| `apps/studio-web/src/app/App.tsx` | STV-T001/T005 | `?project=&run=` deep link | selection only |

New files (complete list in `implementation-files.json`): platform `examples/rtl-cosim/virtual-hdk/m55-apb3/**` (HDK builder, header, notices, README, sample workspace, tests); Studio `services/studio-api/src/xverse_studio_dx/**`, `apps/studio-web/src/features/hardware/{DeveloperSessionPanel.tsx,dxApi.ts}`, DX tests and the guide. No existing test, script, generated contract or Python module is edited. The DX routes are absent from `packages/contracts/*` (generated from `xverse-studio`'s app); the frontend uses a hand-written typed client `features/hardware/dxApi.ts` checked against the schema copies (UI-10).

## 3. Baselines, inventory and feasibility evidence

### 3.1 Bases
| Item | Pin |
| --- | --- |
| Platform implementation base | `feature/024` at `67ae3c52b3e986f7171371558a5de54330bb1a1f` (branch head at freeze: M0/M1 records `e1eb2ca5…`, RV-T005 and its repair successor r1 `f9a3f9565…`, amendments A-003, A-004 and the **proposed** A-002 successor 1; `src/`, `xdl/` and the 024 reference XDL templates are identical to `e1eb2ca5`). |
| Studio implementation base | `feature/002-hardware-verification-workbench` at `ed193be7bfc261cb9b9dd70bedd66e8786f447ed` (records) on code commit `d2f11311cf6058de34a0d9e4f2f7fb9376d305d3` ("M1 repair successor after independent review round 1": deterministic native stop/cancel, cancel during pre-start recheck settles `user-cancel`, descriptor `available:false` once admission latches, test-side reconnect proxy). DX needs it because the reused A-001 helpers and the fence/retirement behavior bound below are those of this commit. |
| Spec branches | platform `feature/virtual-silicon-dx` (on `545044f28`), Studio `feature/virtual-silicon-dx` (on `8a2d038d`); specification only. |
| Studio's platform pin | Read from the Studio base: `xverse_studio/xdl/__init__.py` `PLATFORM_REVISION` (currently `ba3439a7fe110c818aa370f5477dd4f07aeae45c`, `xverse-xdl` 0.4.0); **not changed by 025**. 024 A-002 records that this interim pin moves again to the final 024 candidate; DX follows whatever pin the rebased Studio base records (BD-01 reads it, never a literal). |
| 024 M2 progress (DX4 base, not M1-DX) | qualified bundles `m2r1-none` (`bundle-manifest.json` `c399019f…`, `libVtop.so` `dd0a22d9…`) and `m2r1-vcd` (`c1857abb…`, `af38caea…`) of RV-T005 successor r1 supersede `m2-none`/`m2-vcd`; `.repl` digests identical to `m0-final`. Studio M2 (STV-T007..T010) and A-002's Studio edits are not delivered (Studio branch head still `ed193be7`). Handled by DX-T010 step 0. A-003/A-004 concern formal traces only; the dev lane runs `XVERSE_TRACE_MODE=none`. |

DX-T003 step 0 rebases both spec branches onto these bases, records the resulting SHAs in `sources.md` §1 and re-runs the formal regression unchanged.

### 3.2 Inventory (read-only, bound to the bases)

| Concern | Actual source | DX consequence |
| --- | --- | --- |
| Launcher | `SP/host/launcher.py`: `main()` (no parameters) builds an `argparse` parser (default `allow_abbrev`) and calls `parser.parse_args()` on `sys.argv`; options `--data-dir`, `--port` (8765), `--static-dir`, `--autoverse-root`, `--autoverse-native-bridge`, `--renode-root`, `--rtl-reference-bundle`, `--rtl-trust-record`, maintenance group `--backup`/`--backup-full`/`--restore-from`/`--migrate-from` (+ `--migration-backup`); default root `default_root()` (`$XDG_DATA_HOME/xverse-studio`). Maintenance modes return before the app exists. Run mode: `prepare_root`/`own_root`, then `_owned_main(args, root, parser, owned)`, which imports `create_app` from `xverse_studio.api.app` **at call time**, builds Autoverse/formal providers, calls `create_app`, prints three stdout lines, then `uvicorn.run(app, host="127.0.0.1", port, log_level="warning", access_log=False)` (no `timeout_graceful_shutdown`). uvicorn 0.41.0 handles SIGINT/SIGTERM (second SIGINT = force exit, skipping the lifespan shutdown), not SIGHUP; after serving it re-raises the captured signal with the previous handler. The lifespan shutdown runs `runs.shutdown()` (cancel active runs, wait, `close_backend_owner()` of each binding). | The DX launcher hands off to `main()` unchanged (§7.2); seams pinned by CN-01…CN-11 (§7.13). |
| App | `SP/api/app.py::create_app` returns a FastAPI app; boundary middleware (Host allow-list, exact Origin on mutations, session on `/api/` except `POST /api/v1/session`, CSRF) applies to every route; the web catch-all `GET /{path:path}` is the last route; `app.state.studio` exposes `store`, `projects`, `runs`, `adapter`. | DX routes are added with `include_router` and the catch-all is moved back to the end (§7.6); they inherit the existing middleware unchanged. |
| Sessions | Store kind `session`, id `sha256(cookie)`, record exactly `{csrfToken, expiresAt}` (`security/session.valid_session`); login `POST /api/v1/session` (bootstrap) sets cookie `studio_session` (HttpOnly, SameSite=Strict, Max-Age 86400, Path=/); the boundary middleware requires a session only for paths starting `/api/`, and requires the exact Origin for every mutation on any path; responses carry `Content-Security-Policy: default-src 'self'; script-src 'self'; …`. | DX launcher mints CLI sessions of that shape; browser sign-in exchange outside `/api/` (§7.3). |
| Projects | `Projects.create(name, blueprint=None, documents=None, provenance=None, …)`; `Projects.mutate(pid, revision, transform, origin=None)` always writes a new revision; `POST /api/v1/projects {name, blueprintRef}`; `PUT /api/v1/projects/{projectId}/documents/{documentId}` with `If-Match`. | Dev projects: DX routes, one revision per actual change (the route compares texts before calling `mutate`). Formal project for `test`: public routes (§7.12). |
| Profiles/XDL | `XDLAdapter` and `ProfileRegistry` register a fixed set incl. `io.xverse.experiment` 0.1 (`parameters`: id `^[a-z][a-z0-9]*(?:-[a-z0-9]+)*$` ≤ 63, `valueType` boolean/integer/number/string, string ≤ 200). An unregistered `schemaRef` fails `XDL-SEMANTIC-PROFILE-SCHEMA-MISSING`. | Dev inputs are experiment-lite parameters (§7.1); no new profile. |
| Runs | `Runs.start` (`Store.idempotent`, only successful results stored), `Runs.command`, `GET /api/v1/runs?projectId=`; capability digest = digest of all descriptors; `PREFLIGHT_STALE` when it changes. `ACTIVE` = {requested, preparing, ready, running, paused, stopping, reconciling, unknown}; `Runs.start` refuses all providers when ≥ 4 runs are ACTIVE (`RESOURCE_BUSY`); at app start every ACTIVE run becomes `reconciling` and a backend-task run whose task is gone becomes `unknown`/cleanup `unknown` (stays ACTIVE; retention refuses it `ACTIVE_RUN_PROTECTED`). Run-record cleanup vocabulary `{not_started, in_progress, complete, failed, unknown}`. | Dev descriptor constant (XS-06); stranded-run bound (§7.7); projection cleanup mapping (`evidence-dev.md` §4). |
| Generic surfaces | `api/advanced.py` comparisons (`comparison/runs.py`: per-side identity without provider fields; configuration field `providerIdentity` = the snapshot's provider descriptor incl. `providerId` and `evidenceScope`), evaluations, annotations, campaigns, retention (plan/apply; apply removes the run's Studio directory with `shutil.rmtree`); run export `report.json.evidenceScope` from the run record. | `evidence-dev.md` §5. |
| Formal provider (import-only reuse) | `installation.{InstallationError, read_file, read_member, parse_elf, arm_attributes, check_model, check_apphost, runtime_closure, implementation_files(roots), package_root, bytes_digest, object_digest, canonical_bytes, strict_json, host_path, directory, RENODE_ARCHIVE_SHA256}`, `execution.{closed_child_environment, create_child_env_directory, verify_child_env_directory, render_template, ControlReader, TerminalIntent, RunFailure, DIRECT_OPTIONS}`, `evidence.studio_baseline`. Identity carriers (`owner.ClaimLedger`, `execution.StudioReport/RuntimeRouter/RenodeRun/RunDriver/classify`) hard-code `renode.verilator`; not reused. Formal owner fences prior claims with `PRIOR_CLAIMS_NOT_RETIRED` unless every one has a verified retirement (`owner._recognize_retirements`). | §7.10; dev lane avoids predecessors (§7.8). |
| SDK recovery (023) | `PublicExecutionService.start` refuses `MPX-ORIGINAL-OWNERSHIP-UNAVAILABLE` while a predecessor claim of the same service root lacks a verified receipt; recovery methods exist (`inspect_recovery`, `retire_released`, `recovery_status`) but DX uses none. | Dev roots are per launch (§7.8). |
| SDK process/limits | `FixedProcessInstallation`, `OwnedChild` (pidfd, SIGTERM only), `PublicExecutionService(max_runtime_seconds ≤ 3600, cleanup ≤ 60)`, permit ≤ 3600 s, 128 claims/root. | §7.7–§7.9. |
| Native harness | `examples/rtl-cosim/m55-apb3/run.py` inventories that directory. | DX platform files in `examples/rtl-cosim/virtual-hdk/m55-apb3/`. |
| Formal trust/receipt fields | Trust `builds[].{bundleManifestDigest, buildReceiptDigest, verificationReceiptDigest, rtlSourceDigest, approvedToolIdentityDigest, sourceRevision, …}`, `renode.{version, archiveSha256, closureDigest, files, links}`; build receipt `integrationSourceDigest`, `verification.inputs.toolIdentityDigest`, `templates["platform.repl"|"platform-no-irq.repl"].sha256`. | HDK builder (`hdk.md`). |
| Reference map | `link.ld`, `platform.repl` (`sha256:0b8057bd…bd10`) / `platform-no-irq.repl` (`sha256:cd07d018…981e`): ROM `0x0`+64 KiB, RAM `0x20000000`+64 KiB (mailbox first 16 B), NVIC `0xe000e000`, IP `0x40000000`+`0x100`, `frequency: 1000000`, `limitBuffer: 10`. | `SDX/reference_contract.py` binds these constants to the two digests (§7.4). |
| GDB 15.2 | `mem` modes only `rw/ro/wo`; `inaccessible-by-default on` + allow-list works; `x/1wx 0x40000010` → "Cannot access memory". | Layer 1 of D-DX06. |
| CLI names | `xdl`, `xverse-argus`, `xverse-studio` exist. | `xverse-dx`, `xverse-studio-dx`. |
| Backup | full backup walks the data root; non-regular entries fail; `TRANSIENT` fixed. | No socket or secret in the data root. |
| Windows | ADR-0069 hold. | Linux only. |

### 3.3 Feasibility probes (exploratory; `probe-summary.json`)

| ID | Observation | Consequence |
| --- | --- | --- |
| P1 | `StartGdbServer 3333` binds `0.0.0.0:3333`; no address parameter. | Stub never in host namespace. |
| P2 | Unprivileged user+net namespaces work. | Sandbox feasible; `doctor` probes. |
| P3 | Attach via 0600 socket to an isolated stub; no host listener; PC 0 before `monitor start`; SIGTERM to outer bwrap removed Renode. | Isolation path. |
| P4 | Halt froze RTL for 2 s; IRQ not lost; each debugger read of `0x40000010` advanced the RTL. | Enforced MMIO policy; clocking witness PA-05. |
| P5 | Cortex-Debug 1.12.1 attach MI sequence over the socket (replay). | Template; real F5 NOT_RUN. |
| P6 | Forwarder in Renode IronPython; tree `bwrap → bwrap → renode`. | No `socat`. |
| P7 | v1.0 argv under A-001 env: socket 0600, 3 processes, break `main`; background `quit` exit in 60 ms. | Feasible argv; cooperative stop. |
| P8 | v1.1/v1.2 argv (adds `--tmpfs /tmp`, `--tmpfs $XDG_RUNTIME_DIR`): socket 0600 visible to host; break `main` (pc `0x128`); `stop.json` → cooperative exit, bwrap exit 0. | Current argv feasible (single run; NS-01 qualifies). |
| P9 | SDK predecessor verification, 127 retired claims (SDK fixture provider; `probes/p9/`): ≈ 3.3 ms per claim, linear; start with 127 predecessors 1.05 s; retire all 1.84 s. | Informed the choice of per-launch dev roots (no predecessors at all, D-DX19); retained as evidence only. |
| P10 | The five dev XDL templates compile under the registered experiment-lite profile alone, both session kinds (static; `probes/p10/`). | `contracts/dev-xdl/` normative; DP-01/DP-02 confirm in Studio. |

## 4. Architecture

```mermaid
flowchart LR
  subgraph WS["Developer workspace (VS Code)"]
    B["Build task"] --> T["xverse-dx debug"] --> L["Cortex-Debug attach"]
  end
  T -->|"HTTP 127.0.0.1, CLI session"| API["Studio app (unchanged) + DX router"]
  T -->|"ELF 0600"| IN["<data-root>/dx/inbox"]
  API --> RUNS["Existing runs/preflight/commands"]
  RUNS --> DEV["renode.verilator.dev (DX package)"]
  DEV --> MAE["Maestro service (dev runtime root)"]
  MAE --> SBX["bwrap → bwrap → renode + forwarder/filter"]
  SBX -->|"0600 Unix socket"| L
  F["renode.verilator (unchanged)"] --- RUNS
  DXL["xverse-studio-dx launcher"] --> API
```

### 4.1 Setup and daily loop
**One-time, operator:** (1) verify 024 M0/M1; (2) `python3 examples/rtl-cosim/virtual-hdk/m55-apb3/build_hdk.py --bundle <m0-final> --formal-trust <formal trust> --renode-root <renode> --hdk-version 1.0.0 --output <hdk>` (`hdk.md` §6); review `<hdk>.trust-candidate.json` and copy it to a trust file outside the HDK; (3) write the dev policy (`principalUid` = `id -u`, allowed HDK = printed digest, `sandbox.bwrapSha256`, `runtimeRoots.keep`); (4) start the development launcher on its own data root: `xverse-studio-dx --data-dir <dev root> --dx-renode-root <renode> --dx-hdk <hdk> --dx-hdk-trust <trust> --dx-policy <policy> --local-client` (keep it running; other `xverse-studio` options such as `--autoverse-root` are passed through unchanged; options must be spelled in full; a launcher kept running across days reaches the 128-session root limit after about three days at 40 sessions/day and then asks for a restart — restarting daily avoids this); (5) browser sign-in: either the launcher's one-use bootstrap within 300 s (as today) or, at any later time without restarting, `xverse-dx studio --open` (one-use browser sign-in, §7.3).
**Once per workspace, developer:** (6) install Cortex-Debug 1.12.1 from the pinned VSIX; (7) `xverse-dx doctor`; (8) `xverse-dx ide-init --build-task "<label>" --elf <relpath> --write [--merge-tasks]` (creates the dev project through the DX route, writes `.xverse-dx/config.json` incl. the socket path published by Studio, and VS Code files).
**Every F5:** build → `xverse-dx debug` → attach (regions, `monitor start`) → debug → stop/disconnect. **Without debugger:** `xverse-dx run`. **Studio view:** `xverse-dx studio --open`.
**Restarts:** no DX maintenance step is required; a restart (reboot, policy edit, upgrade) simply starts a new dev runtime root; earlier sessions stay visible in Studio. **After an HDK upgrade or a data-root move:** `xverse-dx retarget --write` in each workspace (§7.5). **Periodic:** `xverse-dx maintenance firmware-prune`; with Studio stopped, `xverse-studio-dx --dx-prune-runtime-roots plan|apply` to drop roots beyond `runtimeRoots.keep` (`runtime-roots.md` §5) and, after a crash, `xverse-studio-dx --dx-settle-dead-dev-runs plan|apply` to settle stranded dev runs (§7.8). **Formal regression:** `xverse-dx test` against a separate launcher on a fresh disposable root (§7.12).

## 5. Decisions and alternatives

- **D-DX01 Two lanes.** Provider `renode.verilator.dev` (0.1.0, `prototype`, `exploratory_developer`), resource namespace `org.xverse.studio.rtl-dev`, per-launch dev runtime root, own Argus source. *Alternatives:* mode flag in the formal profile (changes reviewed schema); loosening formal enrollment (trust binds one receipt); same provider (shared fence/root).
- **D-DX02 Thin CLI** over Studio routes plus DX routes; stdlib only. *Alternatives:* SDK-direct CLI (second owner of runs); Unix admin socket (second authentication surface).
- **D-DX03 VS Code tasks + Cortex-Debug 1.12.1 attach.** *Alternatives:* custom extension (DX6); `launch` request (flash/reset); `cppdbg` (fallback only).
- **D-DX04 HDK = independently trusted release with no script**; its two platform descriptions are interpreted by Renode and are therefore pinned to the reviewed reference digests bound to Studio's constants (§7.4); the model library is trusted native code. *Alternatives:* free `.repl` (would let a trusted HDK move the map away from Studio's constants); a closed `.repl` grammar parser (more code, same outcome for 1.0).
- **D-DX05 Debugger only in the dev lane, isolated, same-user trust.** *Alternatives:* host TCP + port check (P1: Renode binds `0.0.0.0`); `socat` relay (P6: extra process outside ownership).
- **D-DX06 Enforced two-layer MMIO protection.** Layer 1: GDB memory regions allow only ROM and RAM. Layer 2: the forwarder's RSP filter (deny-by-default packet allow-list; fail-closed parsing and 32-bit normalization of memory packets) refuses aperture access unless the session was started with `xverse-dx debug --allow-mmio-debugger-reads` (policy `debug.allowMmioDebuggerReads` must permit it). Studio never reads MMIO. *Alternatives:* omission only (v1.0); Renode monitor hooks (none in 1.17); disabling the IP during halt (changes DUT semantics).
- **D-DX07 Linux, reference contract only.** *Alternatives:* Windows (ADR-0069 hold); other targets (024 M3 contracts first).
- **D-DX08 Local client credential = launcher-minted session; browser sign-in by one-use exchange.** `xverse-studio-dx --local-client` writes an ordinary Studio session for CLIs to a 0600 file outside the data root and rotates it on wall-clock age. A browser obtains a session without restart through `xverse-dx studio --open`: the authenticated CLI asks `POST /api/v1/dx/browser-sign-in` for a one-use 120 s token and opens `/dx/sign-in#<token>`; a same-origin script (`/dx/sign-in.js`) posts the token as JSON with `fetch(…, {credentials: "same-origin", referrerPolicy: "same-origin"})` to the DX route `POST /dx/sign-in` (outside `/api/`, so Studio's middleware requires no session but still the exact Origin), which sets the same cookie as Studio's login. *Alternatives:* an HTML form POST (v1.4; rejected: under Studio's `Referrer-Policy: no-referrer` browsers send `Origin: null` for a form POST, which the middleware refuses, and form parsing would need `python-multipart`, which Studio does not ship); consuming the bootstrap (belongs to the first sign-in, once per launch); requiring a restart for every browser sign-in (daily restarts); long-lived token (no expiry); `SO_PEERCRED` listener (second authentication surface); a route under `/api/` (needs a middleware exemption, i.e. an edit of the formal inventory).
- **D-DX09 Local inbox admission.** *Alternatives:* HTTP upload (addendum forbids); backend reading workspace paths (backend would trust host paths).
- **D-DX10 Owned outer bwrap + kernel teardown + polled socket witness;** the launching thread lives until cleanup (PDEATHSIG is per thread). *Alternatives:* direct Renode (P1); `unshare` (no PID-1 reaper); group signals (forbidden); bwrap `--sync-fd` (needs SDK `pass_fds`).
- **D-DX11 Per-workspace socket path chosen by Studio, random key, reclaimable.** The backend chooses the socket directory once (`$XDG_RUNTIME_DIR` of the launcher, else `/tmp/xverse-dx-<uid>`), publishes it, and the CLI/IDE use the published path; a stale directory is reclaimed when its lock is free (`debug-session.md` §5). Residual race in §8. *Alternatives:* per-run path (static `launch.json` impossible); workspace symlink (108-byte limit); TCP; recomputing the path from each process's environment (v1.3; rejected: sandboxed IDEs see other `XDG_RUNTIME_DIR` values).
- **D-DX12 One connection per session.** *Alternatives:* reattach; multi-client.
- **D-DX13 Capacity per launch.** 128 claims per dev runtime root (SDK limit); on `RTL_DEV_RUN_ROOT_FULL` the operator restarts the launcher (a new root is used); at 40 sessions/day a launcher kept running reaches the limit after about three days, so a daily restart (or none, until the message) is the cadence; old roots are kept for history and pruned explicitly offline (`runtime-roots.md`). *Alternatives:* operator-named long-lived roots with retirement (v1.3; rejected, D-DX19); in-launch rotation to a fresh root at 128 claims (rejected for 025: it would need a second `PublicExecutionService` and owner inside one launch, doubling the owner lifecycle and the shutdown order of §7.2 for a limit reached only after ~3 days; recorded as a possible follow-up); automatic deletion of old roots by the running launcher (deletes evidence without an operator step).
- **D-DX14 Languages** (§10). *Alternatives:* C++ for the forwarder (no data-plane need; would add a second native component inside Renode); TypeScript CLI (second toolchain for developers).
- **D-DX15 JUnit of formal results only, independent of the dev lane.** *Alternatives:* JUnit of dev sessions (they have no verdict).
- **D-DX16 Session templates are DX-package code** (`SDX/provider/session_templates.py`). *Alternative:* templates in the HDK with pinned digests (scripts in a data release).
- **D-DX17 Retention:** dev run records via the existing retention service (which deletes the Studio run directory); dev roots by the offline prune mode; firmware/inbox via a DX plan/apply route; claims never deleted individually. *Alternative:* extending `retention/service.py` (formal inventory).
- **D-DX18 Formal claims in `test`:** `test` requires a launcher started with `--formal-disposable-root`, which the launcher accepts only while the root's formal ledger holds no claim; each invocation consumes ≤ 2 formal claims, after which that root's formal lane is fenced at its next restart (024 rule); `test` can create the formal project headlessly on that root through public routes; early refusals still write a JUnit file. *Alternatives:* any root with a warning (rejected: silently fences a verification engineer's root); deleting formal claims (forbidden by 024).
- **D-DX19 Per-launch dev runtime roots instead of claim retirement.** Every launch uses a fresh root, so the SDK never sees predecessors in it. Comparison with retirement (v1.3): operator steps per restart 0 vs. 2 with Studio stopped; failure modes: none vs. receipt-generation exhaustion (≤ 256 per root, ≤ 8 per claim), device-number-dependent bindings and stale receipts after kernel/code updates; disk: identical (claims never deleted in either; old roots prunable here); history: identical (each run names its root). *Alternatives:* retirement through the SDK recovery API (v1.3; rejected for the reasons above); deleting predecessor claims (forbidden).
- **D-DX20 Inventory-free Studio integration** (§2.3), with the DX launcher handing all non-DX arguments to the unchanged `xverse-studio` launcher (§7.2). *Alternatives:* edit `SP/` files (changes the formal identity on every DX change); a 024 amendment narrowing the inventory (outside 025's authority); re-implementing run mode in the DX launcher (v1.2; rejected: drops Autoverse and maintenance flags and drifts).
- **D-DX21 Graceful shutdown on every routine signal, inside Studio's owned scope.** The DX launcher maps SIGHUP to SIGTERM, gives uvicorn a 10 s graceful timeout and closes the dev owner in `dx_uvicorn_run`'s `finally` — before `own_root` releases the data-root lock — so a second Ctrl+C does not strand a dev session and a relaunch cannot overlap the close (§7.2, single strand statement there). *Alternatives:* a fallback after `main()` returns (v1.4; rejected: runs after the lock is released, so a quick relaunch reconciles the session to `unknown`); accepting strands from terminal closes and double Ctrl+C (each strand occupies one of Studio's four active-run slots).

## 6. Requirements allocation (summary; generated from `traceability.json`)

| ID | Tasks | Acceptance |
| --- | --- | --- |
| DX-FR-001 | T001, T002, T004, T009, T011 | AC01, AC13, AC16a |
| DX-FR-002 | T002, T003, T004 | AC02, AC12 |
| DX-FR-003 | T002, T004 | AC03, AC13 |
| DX-FR-004 | T002, T004, T005 | AC04, AC05, AC11 |
| DX-FR-005 | T002, T007 | AC06, AC07 |
| DX-FR-006 | T002, T006 | AC07, AC08, AC11 |
| DX-FR-007 | T002, T003, T006, T009 | AC07, AC09 |
| DX-FR-008 | T002, T006, T007, T008 | AC10 |
| DX-FR-009 | T004, T008, T009 | AC05, AC11, AC14 |
| DX-FR-010 | T002, T004, T005, T006, T009 | AC08, AC11, AC16c, AC17 |
| DX-FR-011 | T004, T006, T008, T009, T011 | AC12, AC13, AC14, AC17 |
| DX-FR-012 | T004, T010 | AC15, AC16f |
| DX-FR-013 | T001, T002, T003, T009, T011 | AC01, AC16a, AC16b, AC16d, AC16e, AC16f |
| DX-FR-014 | T003, T005, T007, T009 | AC12 |

## 7. Component design

### 7.1 Dev XDL and session inputs
Five resources (no new profile): the normative template files `contracts/dev-xdl/*.xdl.template.json` (derived reproducibly from the 024 graph: namespace `org.xverse.studio.rtl-dev`, artifacts `firmware`/`model`/`hdk`, the formal RTL profile resource removed, Scenario experiment parameters per `contracts/dev-session-parameters.schema.json`; P10). Project creation and input updates go through DX routes that call `Projects.create` / `Projects.mutate` (one revision per update; unchanged inputs write nothing).

### 7.2 DX launcher `xverse-studio-dx`
Module `SDX/launcher.py`, console script `xverse-studio-dx` (installed by `uv sync --frozen` in the Studio repository after the `pyproject.toml` edit). `DxShutdown(BaseException)` is the DX-internal signal exception.

**Argument hand-off (exact).** Studio's option set `STUDIO_OPTIONS` = `--data-dir`, `--port`, `--static-dir`, `--autoverse-root`, `--autoverse-native-bridge`, `--renode-root`, `--rtl-reference-bundle`, `--rtl-trust-record`, `--backup`, `--backup-full`, `--restore-from`, `--migrate-from`, `--migration-backup`, `-h`, `--help` (§3.2; CN-07 compares it with `xverse-studio --help`). Processing of `argv = sys.argv[1:]`, in order:
1. **DX options are consumed by DX and never forwarded:** a token equal to a DX option name (table below), or `<name>=<value>`, is removed together with its value (the next token for value-taking options, even if it starts with `--`). DX parses the removed tokens with `argparse.ArgumentParser(prog="xverse-studio-dx", add_help=False, allow_abbrev=False)`.
2. **No abbreviations:** any remaining token that starts with `--`, is not `--` itself, and whose name part (before `=`) is a strict prefix of a Studio or DX long option (e.g. `--data`, `--po`, `--local`, `--dx-hdk-t`) → exit 2 with `xverse-studio-dx: error: abbreviated option '<token>' is not accepted; use the full name (matches: <names>).` Full names are required for every option.
3. **Forwarded tokens:** every remaining token, unchanged and in order, goes to Studio: `saved = sys.argv; sys.argv = ["xverse-studio", *rest]; try: xverse_studio.host.launcher.main() finally: sys.argv = saved`. Studio's own parser validates every Studio option, with `prog` `xverse-studio` in its messages.
4. **Values DX reads from forwarded tokens** (read-only, exact names only, both `--opt value` and `--opt=value`): `--data-dir` and `--port`. DX uses them only for messages; the authoritative data root and port are taken inside `dx_create_app` from Studio's resolved `root` argument and its `allowed_hosts` (`127.0.0.1:<port>`), and every DX check that depends on the root or port (disposable-root ledger, credential-directory containment, credential `baseUrl`) runs there, before serving.
5. **Formal flags** are forwarded to Studio only as the complete trio; DX does not consume or interpret `--renode-root` (Studio enforces "all or none"). The developer lane uses its own `--dx-renode-root`.
6. A maintenance option (`--backup`, `--backup-full`, `--restore-from`, `--migrate-from`) together with any DX option → exit 2 "DX options cannot be combined with backup, restore or migration."; without DX options the call is a pure pass-through. `-h/--help`: DX prints its option summary to stderr, then forwards.

| DX option (consumed by DX) | Rule / `parser.error` message (exact) |
| --- | --- |
| `--dx-renode-root DIR`, `--dx-hdk DIR`, `--dx-hdk-trust FILE`, `--dx-policy FILE` | all four or none: "--dx-renode-root, --dx-hdk, --dx-hdk-trust and --dx-policy must be selected together." `--dx-renode-root` is the pinned Renode 1.17.0 portable root used by the developer lane (it may be the same directory as the formal `--renode-root`). |
| `--local-client` | independent of the dev lane |
| `--local-client-dir DIR` | absolute; created 0700 if absent; must be a real directory owned by euid with mode 0700 and not inside the data root (checked in `dx_create_app`), else "--local-client-dir must be a private 0700 directory outside the data root."; requires `--local-client`: "--local-client-dir requires --local-client." |
| `--formal-disposable-root` | requires the formal trio among the forwarded tokens: "--formal-disposable-root requires --renode-root, --rtl-reference-bundle and --rtl-trust-record."; requires `--local-client`: "--formal-disposable-root requires --local-client."; in `dx_create_app`, the formal ledger `<root>/platform-runtime/renode.verilator/owner-claims.json` must be absent or hold no claim, else the launcher prints "--formal-disposable-root requires a data root without formal claims." to stderr and exits 2 before serving |
| `--dx-prune-runtime-roots {plan,apply}`, `--dx-prune-fingerprint FP` | offline mode (`runtime-roots.md` §5); requires `--dx-policy`: "--dx-prune-runtime-roots requires --dx-policy."; `apply` requires the fingerprint: "--dx-prune-runtime-roots apply requires --dx-prune-fingerprint."; the fingerprint without the mode: "--dx-prune-fingerprint requires --dx-prune-runtime-roots apply."; accepts only `--data-dir`, `--dx-policy`, `--dx-prune-fingerprint`: "--dx-prune-runtime-roots accepts only --data-dir, --dx-policy and --dx-prune-fingerprint." |
| `--dx-settle-dead-dev-runs {plan,apply}`, `--dx-settle-fingerprint FP` | offline mode (§7.8, `runtime-roots.md` §7); `apply` requires the fingerprint: "--dx-settle-dead-dev-runs apply requires --dx-settle-fingerprint."; the fingerprint without the mode: "--dx-settle-fingerprint requires --dx-settle-dead-dev-runs apply."; accepts only `--data-dir` and `--dx-settle-fingerprint`: "--dx-settle-dead-dev-runs accepts only --data-dir and --dx-settle-fingerprint."; the two offline modes exclude each other: "Choose one DX maintenance mode." |

Offline modes run DX code only (Studio's `main()` is not called): they take the data-root owner lock with Studio's `prepare_root`/`own_root` (`--data-dir`, else `default_root()`); a held lock → stderr `DX_ROOT_IN_USE: stop Studio before running DX maintenance.`, exit 4.

**Injection.** For the duration of `main()`, two module attributes are replaced in-process and restored in `finally`: `xverse_studio.api.app.create_app` (which `_owned_main` imports at call time, CN-01) by `dx_create_app`, and `xverse_studio.host.launcher.uvicorn.run` (CN-02) by `dx_uvicorn_run`. `dx_create_app(root, **kwargs)`: performs the root/port-dependent checks of step 4; enrolls the dev provider if the four dev options are present (`DEV.install_from_launcher(root, renode_root=<--dx-renode-root>, hdk_root=…, hdk_trust=…, policy_path=…, launcher_instance_id=…)` → binding or `UnavailableProvider("renode.verilator.dev", code)`); calls the original `create_app(root, **kwargs)` with `installed_providers` = Studio's value (`None` when Studio enrolled nothing) extended by the dev binding, or unchanged without the dev lane; calls `install_dx(app, DxContext(dev_binding, local_client, formal_disposable, socket_base, launcher_instance_id, port))`; starts the `LocalClientIssuer` if requested. `launcherInstanceId` = 32 random hex generated once at launcher start (used by the credential file and, with the dev lane, as `ownerGeneration`); a root-name collision regenerates it before `DxContext` and the credential file are built (`runtime-roots.md` §2). **Output:** stdout is exactly Studio's (three lines, unchanged); DX writes only to **stderr**: `DX: developer lane available (runtime root <name>)` or `DX: developer lane unavailable: <CODE>`, and with `--local-client` `DX: local client credential written to <dir>/local-client.json`. Every DX stderr write ignores `OSError` (`EIO`, `EPIPE` after a closed terminal) and continues.

**Shutdown order (bound to Studio `d2f11311`; CN-08, CN-10).** Studio: `main()` → `prepare_root`/`own_root` (data-root lock) → `_owned_main` → `create_app` → `uvicorn.run(app, …)`; uvicorn's lifespan shutdown runs `event_streams.close()`, the scheduler cancel and `runs.shutdown()` (cancel commands to active runs of **all** providers, wait ≤ the largest `shutdown_timeout_seconds` (clamped 3–90 s), then `close_backend_owner()` of each binding); `uvicorn.run` returns or re-raises the captured signal; `_owned_main` returns; `own_root` releases the lock. DX adds, all **inside** `uvicorn.run`'s caller and therefore before the root lock is released:
1. Before `main()`: handlers SIGHUP → `signal.raise_signal(SIGTERM)` (uvicorn treats it as a graceful stop; it does not capture SIGHUP); SIGTERM and SIGINT → raise `DxShutdown` (uvicorn restores and re-raises these after serving).
2. `dx_uvicorn_run(app, **kw)` = `try: original_run(app, **kw, timeout_graceful_shutdown=10) finally: dx_close()`, where `dx_close()` (each step in its own `try`; errors logged to stderr best-effort): (a) `dev_binding.close_backend_owner()` — idempotent; after a graceful lifespan it finds nothing active; after a force exit (second Ctrl+C) it cancels the active dev session (`user-cancel`), waits for its cleanup (≤ 5 s) and the `DevRunDriver` writes the session's terminal Studio report (`<root>/runs/<runId>/state.json`); (b) `LocalClientIssuer.stop()`; (c) the stderr notice `DX: developer sessions closed.` A Ctrl+C during `dx_close` (a third Ctrl+C overall) raises `KeyboardInterrupt` and abandons the remaining steps.
3. Then the exception (if any) propagates through `_owned_main` and `own_root` releases the lock; a relaunch can only start after `dx_close` finished.

**Terminal-record semantics at the next start (Studio's reconciliation, `runs/service.py` `create_app` start-up loop and `Runs.read`/`_terminal_after_exit`, CN-10).** At start every run in an active state becomes `reconciling` and is read once. For a backend-task run whose task no longer exists, Studio reads `<root>/runs/<runId>/state.json` and accepts it only if it is a valid report in state `stopped` or `failed` with `stateVersion ≥` the record's and the same `ownerDigest`, `pid` and `createTime` as the record; the run then takes that terminal state. Otherwise the run becomes `unknown`, cleanup `unknown`, reason `OWNERSHIP_UNKNOWN` (stranded). The Studio run directory is independent of the dev runtime root, so this works across per-launch roots.

**Which shutdowns strand (single statement, used by DX-FR-010, D-DX21, §7.8, §11, `runtime-roots.md` §7).** A **dev** session is never stranded by SIGINT, SIGTERM, SIGHUP or a second Ctrl+C; it is stranded only by (i) SIGKILL or any other hard kill of the launcher, (ii) power loss or kernel crash, (iii) a third Ctrl+C during `dx_close`. **Formal and Autoverse runs** keep exactly `xverse-studio`'s behavior: a graceful stop cancels them through the lifespan; a second Ctrl+C (force exit) skips the lifespan, so an active formal/Autoverse run is not cancelled and is stranded as with `xverse-studio` (DX does not close non-dev owners). Exit status: graceful SIGTERM/SIGHUP → 0; Ctrl+C (one or two) → 130; a third Ctrl+C → 130 with the abandonment; Studio `parser.error` and DX option errors → 2; port-bind failure → Studio's `SystemExit(1)` after `dx_close`; offline-mode codes per `runtime-roots.md`.

{ident}

### 7.3 Local client credential and browser sign-in
`contracts/local-client-credential.md`. CLI credential: `LocalClientIssuer` mints a session record `{{csrfToken, expiresAt=now+86400}}` at start and whenever a wall-clock check (every 60 s) finds < 12 h validity left or the file missing/changed, keeps ≤ 2 live CLI sessions, purges previously issued ones (digests in `<data-root>/dx/local-client-issued.json`) at start and stop, and writes `<credential dir>/local-client.json` (0600; default `${{XDG_STATE_HOME:-~/.local/state}}/xverse-studio-dx/<dataRootKey>/`, kept across logout). Browser sign-in (§6 of that contract): `POST /api/v1/dx/browser-sign-in` (CLI session + CSRF) returns a one-use token valid 120 s; the CLI opens `http://127.0.0.1:<port>/dx/sign-in#<token>`; `GET /dx/sign-in` serves a static page that loads the same-origin script `/dx/sign-in.js` (Studio's CSP `script-src 'self'` forbids inline script); the script reads the fragment and `fetch`es `POST /dx/sign-in` with JSON `{{"token": …}}`, `credentials: "same-origin"` and `referrerPolicy: "same-origin"` (so the browser sends the `Origin` header despite Studio's `Referrer-Policy: no-referrer`), the route consumes the token and sets the same cookie as Studio's login; the page then navigates to `/`. No Studio route, middleware or dependency changes (no form parsing).
**Browser cookie scope (consequence for several instances):** Studio's `studio_session` cookie has no `Domain` and cookies are not separated by port, so all Studio instances on `127.0.0.1` share one cookie slot in a browser profile: signing into one instance replaces the session of another, which then answers 401. Interactive use is therefore supported with **one interactive Studio instance per browser profile** — for a developer, the development instance; disposable formal instances (`xverse-dx test`) are headless only. A second interactive instance (e.g. the verification engineer's formal instance on the same workstation) needs a separate browser profile, or is reached as `http://localhost:<port>` while the other uses `127.0.0.1` (different host names, both admitted by Studio). Re-entering a plain `xverse-studio` instance otherwise requires its bootstrap, i.e. a restart, which fences a formal root that holds formal runs (§1). The guide states this.

### 7.4 Firmware admission and the reference contract
`contracts/elf-admission.md`. `SDX/reference_contract.py` holds, as one reviewed unit: `PLATFORM_DIGESTS = {"platform.repl": "sha256:0b8057bddd1778191e0760dd9bce8eef2f6673f9a760ff4bcc2d60e3f0bfbd10", "platform-no-irq.repl": "sha256:cd07d01804212c6998a43751d9f6a0fa966198967da42e3968c67966ab73981e"}`, `ROM=(0x0,0x10000)`, `RAM_USER=(0x20000010,0x20010000)`, `MAILBOX=(0x20000000,0x20000010)`, `APERTURE=(0x40000000,0x40000100)`, `RAM=(0x20000000,0x20010000)`, `CONTRACT_REF`. HDK enrollment refuses platform descriptions whose bytes differ (`DX_HDK_PLATFORM_UNREVIEWED`); RC-01 derives every constant from the pinned `platform.repl` and `link.ld` bytes; changing a constant or digest requires a reviewed 025 amendment.

### 7.5 CLI `xverse-dx`
`contracts/cli.md`: commands (incl. `retarget`), total code table with the mapping of Studio's real responses (preflight diagnostics, `ADMISSION_REJECTED`, dispatch refusals), workspace files incl. validated `config.json`, `pending.json` lifecycle, firmware maintenance, headless formal regression.

### 7.6 Dev provider and routes
Package `SDX/provider/`. The dev descriptor is static (`debug-session.md` §2): identity, operations, capability records and constant limits only; policy, HDK, root and pause-qualification values are served by `GET /api/v1/dx/status`. Routes: `SDX/api.py::install_dx(app, ctx)` includes one `APIRouter` and moves every route whose `path == "/{path:path}"` back to the end of `app.router.routes`, so the web catch-all stays last; all routes inherit the unchanged boundary middleware (Host, Origin on mutations, session for `/api/` paths, CSRF, body limit) and `Problem` handlers.

| Route | Owner task |
| --- | --- |
| `GET /api/v1/dx/status` | DX-T004 (DX-T006 adds owner fields) |
| `POST /api/v1/dx/projects`, `PUT /api/v1/dx/projects/{projectId}/inputs` | DX-T004 |
| `POST /api/v1/dx/firmware-admissions`, `GET /api/v1/dx/firmware-admissions/{admissionId}` | DX-T004 |
| `POST /api/v1/dx/firmware-retention/plans`, `GET …/plans/{planId}`, `POST …/plans/{planId}/apply` | DX-T004 |
| `GET /api/v1/dx/runs/{runId}/session` | DX-T004 (projection); DX-T006 (live state) |
| `POST /api/v1/dx/browser-sign-in`; `GET /dx/sign-in`, `GET /dx/sign-in.js`, `POST /dx/sign-in` (outside `/api/`) | DX-T004 |

Thirteen endpoints on twelve distinct paths (`/dx/sign-in` serves GET and POST). Runtime-root pruning and dead-run settlement have no route (offline modes, §7.2).

### 7.7 Owner, runtime root, lease
`SDX/provider/owner.py::DevOwner`: one `PublicExecutionService(<RR>/service, host, (router,), max_runtime_seconds=3600, cleanup_budget_seconds=5, recovery_bindings=())` per launch; `<RR>` is created at enrollment (`runtime-roots.md` §2) and locked for the launcher's lifetime. `DevClaimLedger` per root (≤ 128 claims, `RTL_DEV_RUN_ROOT_FULL` → restart). Budget: `budget` = `leaseSeconds` (debug) or `wallTimeoutSeconds` (run); permit validity and SDK timer `budget + 60` s, which must not exceed `max_runtime_seconds` 3600 ⇒ `budget ≤ 3540`; the owner finishes by dispatch + 10 (startup) + budget + 5 (cleanup) = budget + 15 < budget + 60, so the owner's own triggers always fire first. `wallTimeoutSeconds ≤ 300` is a product decision (longer unattended runs belong to the formal lane). SDK timer first → `sdk-timeout`. Owner states: `available` or `fenced` (latched within a launch; remedy: restart).

### 7.8 Per-launch roots, pruning, strands and dead-run settlement (D-DX19; `contracts/runtime-roots.md`)
Every launch creates and locks a new `<RR>`; no claim of an earlier launch is ever in the current service root, so no retirement exists. Old roots stay readable for history (each run names its root) and are removed only by the offline prune mode, which keeps the newest `runtimeRoots.keep` roots that hold at least one claim and never removes a live, unresolved or still-referenced-by-an-active-run root. Strands arise only as stated once in §7.2; a stranded dev run (`unknown`) does not block the dev lane but occupies one of Studio's four active-run slots on that data root. **Settlement (dev runs only):** the offline mode `xverse-studio-dx --dx-settle-dead-dev-runs plan|apply` (Studio stopped, data-root lock held) finds dev runs (`providerId == "renode.verilator.dev"`) in an active state whose owner is provably gone — the launcher that owned them is not running (the data-root lock is held by the mode), their runtime root's `owner.lock` can be locked, and no process with the run record's `pid`/`createTime` exists — and, after a fingerprint-checked `apply`, writes in one Studio store transaction (Studio's `Store` API, CN-09) state `failed`, cleanup `unknown` (never `released`), reason `DX_OWNER_GONE_SETTLED`, `endedAt`, `stateVersion + 1`, and marks the run's operation `failed`. The record then counts as terminal (freeing the slot and admitting retention); cleanup stays `unknown`, so no false release is claimed. Formal and Autoverse runs are never touched (their strands remain FU-2). Exact rules: `runtime-roots.md` §7.
**Formal lane (allocated follow-up FU-1, not implemented in 025):** a formal data root that holds claims is fenced after a restart (existing behavior); DX-AC01's oracle uses a fresh root and `xverse-dx test` a disposable one.

### 7.9 Sandbox, GDB endpoint, MMIO policy
`contracts/debug-session.md` §4–§6. Argv includes `--tmpfs /tmp` and `--tmpfs <socket base>` (P8). The launching backend-task thread must stay alive until cleanup completes (normative; NS-10). Socket base: the launcher's `$XDG_RUNTIME_DIR` if set, a real 0700 directory owned by euid, else `/tmp/xverse-dx-<uid>` (created 0700, verified real and owned; else `RTL_DEV_RUNTIME_DIR_UNAVAILABLE`); the per-workspace path is published (status `socketBase`, readiness `debug.attach.socketPath`) and never recomputed by the CLI or IDE. `postAttachCommands` = `set mem inaccessible-by-default on`, `mem 0x00000000 0x00010000 rw`, `mem 0x20000000 0x20010000 rw`, `monitor start` (no System Control Space region: SysTick CSR reads clear COUNTFLAG). Socket witness polls every 20 ms until the cleanup deadline. The RSP filter runs in Renode's embedded IronPython 2.7.12; its source is restricted to a common subset and its unit corpus runs under both CPython and that interpreter (MM-10).

### 7.10 Reuse of formal code
Import-only: helpers listed in §3.2 and, for headless formal-project creation, nothing (the CLI uses public routes). Formal `RunFailure`/`InstallationError` codes mapped by `session.dev_code` (`debug-session.md` §10.5). `scripts/check_architecture.py` is not changed; BD-02 checks the DX package's imports. Duplicated runner logic (`DevStudioReport`, `DevRunDriver`, `classify_dev` mirror their formal counterparts) is a recorded drift risk: follow-up FU-3 proposes a 024/002 amendment parametrizing the formal classes by provider ID.

### 7.11 UI
Lane fixed at project creation (DX route); read-only lane badge; `DeveloperSessionPanel` for projects whose Scenario parameter `dx-lane == "developer"`; deep link selects only. Data via `dxApi.ts` (typed client for `/api/v1/dx/*`). A browser without a session sees the existing sign-in; `xverse-dx studio --open` signs it in without a restart (§7.3).

### 7.12 Headless formal regression
`contracts/junit-mapping.md`. Launcher (headless only; no browser is used with it): `xverse-studio-dx --data-dir <fresh root> --port <free port> --renode-root <renode> --rtl-reference-bundle <bundle> --rtl-trust-record <trust> --local-client --formal-disposable-root` (no dev options); the CLI selects it with `--data-dir <fresh root>` (credential located by `dataRootKey`). `xverse-dx test` without `--project` reuses or creates and fills the formal project through public Studio routes (`junit-mapping.md` §0.1). Each invocation consumes ≤ 2 formal claims, after which that root's formal lane is fenced at its next restart (024); the root is discarded after the job.

### 7.13 Private Studio seams (canary)
DX relies on these Studio internals at `ed193be7`/`d2f11311`; `tests/contract/test_dx_studio_seams.py` pins each with an exact failure message `DX seam changed: <ID> <name> — re-review 025 before using this Studio revision` (CN-01…CN-11): CN-01 `_owned_main` imports `create_app` from `xverse_studio.api.app` at call time and `main()` takes no arguments; CN-02 the launcher calls `uvicorn.run` through the module attribute and `default_root()` exists; CN-03 the web catch-all is a route with `path == "/{path:path}"` and is last after `create_app`; CN-04 the store table is `records(kind, id, body)` and sessions are `{csrfToken, expiresAt}` under id `sha256(cookie)`, cookie `studio_session` with HttpOnly/SameSite=Strict/Max-Age 86400/Path=/; CN-05 the boundary requires a session only under `/api/`, requires the exact Origin for every mutation, and every response carries `Referrer-Policy: no-referrer` and the CSP `script-src 'self'`; CN-06 the formal descriptor carries `hardwareVerification.enrolledBuilds[].{enrollmentId, firmwareArtifact, modelArtifact, buildReceipt}` with `{uri, sha256}`, and the formal ledger `<data-root>/platform-runtime/renode.verilator/owner-claims.json` has schema `xverse.rtl-owner-claims/1.0` with a `claims` list (read-only use by status and `--formal-disposable-root`; DX never constructs the formal owner); CN-07 the option set printed by `xverse-studio --help` equals `STUDIO_OPTIONS` of §7.2 (the read-only values DX takes, `--data-dir` and `--port`, are members), and Studio's parser enforces the formal trio "all or none"; CN-08 the lifespan shutdown calls `runs.shutdown()`, which cancels active runs and then calls `close_backend_owner()` of each binding, and active states include `unknown`; CN-09 the run and operation record keys and states written by the settlement mode (`state`, `cleanup`, `reason`, `endedAt`, `stateVersion`, `observationVersion`, operation `status`) and `Store(root).tx()/get/put` behave as at the base; CN-10 start-up reconciliation turns active runs into `reconciling`, and `_terminal_after_exit` accepts a terminal `state.json` only with equal `ownerDigest`/`pid`/`createTime` (§7.2); CN-11 `_owned_main` runs inside `own_root` and calls `uvicorn.run` before the lock is released. Follow-up FU-4 asks 024/002 to run this module in their regression selection.

## 8. Security and threat model

| Actor | Capability | Control |
| --- | --- | --- |
| Same local user | Trusted: can read the data root, write `studio.sqlite` directly (so could already create sessions), read the credential file, use the socket, run Renode monitor commands (IronPython in the sandbox, read the filesystem, reach host pathname sockets outside `/tmp` and `$XDG_RUNTIME_DIR`). | Documented; sandbox = network/lifetime boundary, not confidentiality. |
| `--local-client` / browser sign-in delta | Convenience, not a new capability: a ready-made session file instead of crafting a database record; a browser session for whoever can already use the CLI credential. | Opt-in; outside the data root (not in backups); rotated; purged at start/stop; sign-in tokens one-use, 120 s, in memory only. |
| Other local users | Reach `127.0.0.1:<port>`; cannot read 0700/0600 files. | Session cookie needed; socket dirs 0700/socket 0600; no host GDB TCP. |
| Network peers | none | 127.0.0.1; private netns. |
| Web pages | loopback requests; navigation to `/dx/sign-in` | unchanged Host/Origin/CSRF; the CLI session cookie is never set in a browser; `POST /dx/sign-in` needs the exact local Origin (middleware; the page's `fetch` uses `referrerPolicy: "same-origin"` so the browser sends it) and a valid unguessable one-use token (32 random bytes, ≤ 120 s, consumed under a lock, compared in constant time) in a ≤ 1 KiB JSON body; the token travels in the URL fragment, which browsers never send to servers; a cross-site page can neither read it nor send the Origin. |
| Imported projects / cloned workspaces | profile fields, `.xverse-dx/config.json` in git | inert parameters; `config.json` must be untracked, owned, 0600 (else refused). |
| Malicious firmware | runs in Renode | load-range admission; no network. |
| Accidental debugger access | watch/hover/expand | two-layer MMIO policy; RSP filter answers unknown packet families with the empty "unsupported" reply (`debug-session.md` §6.3). |
| Second F5 (accepted race, D-DX11) | A second `xverse-dx debug` in the same workspace while the first session tears down. | The CLI waits ≤ 20 s for the workspace lock (so a `postDebugTask` stop finishes first); the backend reclaims the per-workspace socket directory only when its `owner.lock` is free (`debug-session.md` §5), otherwise refuses `RTL_DEV_SESSION_PATH_BUSY` (exit 3, remedy printed: `xverse-dx stop`); an IDE attached to the old socket is disconnected by teardown and never reaches the new session. |
| IDE crash | VS Code dies but an orphaned `arm-none-eabi-gdb` keeps the socket connected | The session ends when the GDB connection closes; otherwise the lease bounds it (≤ `leaseSeconds`); `xverse-dx stop` ends it at once (NS-19). |
| Several Studio instances in one browser | the `studio_session` cookie is shared by all instances on one host name | one interactive instance per browser profile; a second one via another profile or `localhost` vs `127.0.0.1` (§7.3) |

## 9. Failure semantics
Total code→exit table: `contracts/cli.md` §3.1. Stop reasons/reason codes/states: `contracts/debug-session.md` §7.2. Enrollment codes: `contracts/hdk.md` §7, `dev-policy.schema.json`. Runtime-root and prune-mode codes: `contracts/runtime-roots.md` §3, §5. Launcher option errors: §7.2. Browser sign-in: `contracts/local-client-credential.md` §6.

## 10. Language allocation
Python 3.13 (DX package, CLI stdlib-only, builder); IronPython in Renode 1.17 (session script, forwarder, RSP filter — template text in a Python module); TypeScript/React (panel, `dxApi.ts`); C++ data plane unchanged. Boundaries: HTTP JSON (schemas + Studio copies), marker files, rendered tokens, RSP.

## 11. Limits and capacity (assumption: 40 dev sessions/day; one launcher start per working day)

| Item | Limit | Consequence |
| --- | --- | --- |
| Dev claims per runtime root | 128 per launch (SDK) | a working day uses ≤ 40; at 2.5× (100/day) still within one launch; on `RTL_DEV_RUN_ROOT_FULL` restart the launcher (new root) |
| Dev runtime roots | one per launch; the prune mode keeps the newest `runtimeRoots.keep` (1–64, default 16) roots **that hold at least one claim**; roots with zero claims (failed launches) are removable at once | each root holds ≤ 128 claims and their Argus sources (per session ≤ 128 events, observation 4 KiB, provenance 64 KiB, session log 64 KiB, plus the SDK lifecycle source); staging is emptied at cleanup; pruning is explicit and offline |
| Stranded runs | not bounded by DX; dev strands only by hard kill, power loss or a third Ctrl+C (§7.2) | each occupies one of Studio's 4 active-run slots on that data root; dev strands are freed by the offline settlement mode (§7.8); formal/Autoverse strands remain FU-2 (at 4, Studio refuses all starts; remedy for those: a new data root, losing that root's projects and history from the active view and requiring `xverse-dx retarget --new-project --write` per workspace) |
| Formal claims per data root | 128 (024) | `test` only on a disposable root (no formal claims at launch), ≤ 2 per invocation; CI uses one fresh root per job |
| Project revisions | +1 per F5 with changed inputs (one `mutate`) | ≈ 40/day; retire old projects with the existing retention service |
| Firmware store | ≤ `maxAdmittedFirmware` (≤ 1024), ≤ `maxStoreBytes` | `firmware-prune` |
| Inbox | ≤ 8 | `firmware-prune --include-inbox` |
| CLI sessions / sign-in tokens | ≤ 2 live CLI sessions; 24 h validity; rotation when < 12 h left (checked every 60 s, wall clock) / ≤ 4 outstanding tokens, 120 s, one use | none |
| ELF | ≤ 16 MiB; `e_phnum` 1–16; `e_shnum` ≤ 256 | — |
| Budgets | run wall 1–300 s; lease 60–3540 s; attach 10–600 s; startup 10 s; cleanup 5 s; cooperative exit 1 s; uvicorn graceful 10 s; `dx_close` ≤ 15 s | — |
| F5 latency | `xverse-dx debug` from start to `ready` ≤ 8 s on the reference host (excluding the build), measured by NS-22; `verify_current()` hashes the Renode closure fully at enrollment and then re-checks each closure file's `(st_dev, st_ino, st_size, st_mtime_ns)` against the values recorded at enrollment, re-hashing only changed files, and fully re-hashes the HDK model and the staged firmware per session | a budget overrun is recorded as a finding, not a failure, in DX-T009 |
| Socket path | ≤ 107 bytes | — |
| Markers / evidence / projection | 4 KiB ready, 1 KiB attach, 4 KiB observation, 1 KiB stop; ≤ 128 events; provenance 64 KiB; projection 16 KiB | — |
| HDK | 8 roster files + manifest (9 files), ≤ 24 MiB | — |
| CLI waits | request 10 s; workspace lock 20 s; readiness 30 s; stop 1–60 s; run wall+30 s; test 90 s/case | — |

## 12. Compatibility, rollout, rollback, maintenance
Boundary per §2.3; formal identity unchanged; formal snapshots under `xverse-studio-dx` with the dev lane enrolled carry a different `capabilityDigest` than under `xverse-studio` (§2.3; XS-07). Rollout: install the Studio wheel (adds the DX package; `uv sync --frozen` installs both console scripts), use `xverse-studio-dx` with the same Studio options as before plus DX options. Rollback: run `xverse-studio` instead (dev lane, CLI and browser sign-in exchange unavailable; dev history readable through `xverse-studio-dx` later; formal unaffected; CLI sessions issued by DX stay valid ≤ 24 h unless purged by the next DX start). Maintenance: `firmware-prune`; dev run records through retention; old dev roots through the offline prune mode; `xverse-dx retarget` after HDK upgrades or data-root moves.

## 13. Implementation plan

Model guidance (task-based, no benchmarks): Astra/high for DX-T002 responses, DX-T006 and the launcher/auth review; Sol/high for bounded tasks; Terra for visual review; Luna for consistency. Task IDs are stable addendum IDs; execution order follows the dependency column: DX-T003 → DX-T004 → DX-T006 → DX-T005 → {DX-T007, DX-T008} → DX-T009 → DX-T010 (also after the accepted 024 M2) → DX-T011.

| Task | Depends on | Done condition (exact candidate) |
| --- | --- | --- |
| DX-T001 | 024 pins | review accepts §3 |
| DX-T002 | DX-T001 | EGM closing rule (`egm/review-status.md`) |
| DX-T003 | DX-T002, M1 bases | step 0; all DX-T003 files committed, then T3/SW suites pass on the clean commit; HDK built from that commit; no diff in `examples/rtl-cosim/m55-apb3`, `xdl/`, `src/` |
| DX-T004 | DX-T003 | DX launcher (hand-off without abbreviations, injection, signals and `dx_close`, `--local-client`, `--formal-disposable-root`), DX router incl. browser sign-in, enrollment, admission, projection, local client, seam canary; LA (minus LA-11), BD, SC, SCH, CN, LC, PH, E, FR (minus FR-07), DP, RC, FP-01/02/04 pass |
| DX-T006 | DX-T004 | owner, per-launch roots, prune and settlement modes, session, sandbox, templates, qualification constant, evidence writer; OW, RR, NS, IS, PA, MM, EV, TT, FP-03, FR-07, XS, LA-11 pass (all stimuli through HTTP and launcher subprocesses, no CLI) |
| DX-T005 | DX-T004, DX-T006 | CLI core (no IDE files); CL tests (incl. the CLI clauses of former NS cases: CL-09, CL-28) |
| DX-T007 | DX-T005 | IDE templates, `ide-init`, `retarget`; IT tests, CL-31, CL-32 |
| DX-T008 | DX-T004, DX-T005, DX-T006 | UI tests (frontend only) |
| DX-T009 | DX-T005, DX-T007, DX-T008 | DX-AC01..14, 16a..e, 17 |
| DX-T010 | DX-T009, 024 M2 accepted | step 0: rebase the M1-DX candidate onto the accepted 024 M2 pair, re-derive identities (formal baseline, Studio's `PLATFORM_REVISION`, HDK from `m2r1-none`), re-run **every M1-DX case** on the rebased candidate (may update `PAUSE_QUALIFICATION`); JU tests; DX-AC15 |
| DX-T011 | DX-T009, DX-T010 | DX-AC16f; Studio guide; acceptance request |

Integration order: the DX branches sit on unmerged 024/002 commits, so M1-DX is merged into `main` only after the 024 M1 platform work (and any accepted A-002) and the 002 Studio M1 work are accepted and integrated into their `main` branches; the M1-DX acceptance request names the exact 024/002 commits it builds on and merges only DX's own commits. DX4 is accepted only on the candidate rebased onto the accepted and integrated 024 M2 pair.

## 14. Verification
Every case in `acceptance.md` names stimulus, expected result and test IDs. Evidence rule (`tasks.md` Rules; 024 §12): repository SHAs + dirty-diff digest, requirement/task/case IDs, argv, working-directory role, allowed environment identity, tool versions and executable hashes, timestamps, timeout/cancel status, exit status, bounded stdout/stderr digests, source/artifact hashes, run IDs, reviewer findings, under `specs/025-virtual-silicon-dx/evidence/` and `evidence/studio/003-virtual-silicon-dx/`. Skips, mocks, screenshots and **recorded** MI replays are not acceptance; live MI stimuli sent by a test to a real session (MM-01…MM-04, PA cases) are acceptance evidence for the cases that name them.

Test-ID families (one prefix → defining document → test module; `tests/…` are Studio paths):

| Prefix | Defined in | Module |
| --- | --- | --- |
| T3 | `tasks.md` DX-T003 | platform `examples/rtl-cosim/virtual-hdk/tests/test_build_hdk.py` |
| SW | `tasks.md` DX-T003 | platform `examples/rtl-cosim/virtual-hdk/tests/test_sample_workspace.py` |
| LA | `tasks.md` DX-T004 | `tests/contract/test_dx_launcher.py` |
| BD | `tasks.md` DX-T004 | `tests/contract/test_dx_boundaries.py` |
| CN | `design.md` §7.13 | `tests/contract/test_dx_studio_seams.py` |
| SC, SCH | `tasks.md` DX-T004 | `tests/contract/test_dx_router.py` |
| RC | `tasks.md` DX-T004 | `tests/contract/test_dx_reference_contract.py` |
| PH | `tasks.md` DX-T004 | `tests/contract/test_dx_policy_hdk.py` |
| DP | `tasks.md` DX-T004 | `tests/contract/test_dx_preparation.py` |
| FP | `tasks.md` DX-T004 | `tests/integration/test_dx_formal_preservation.py` |
| LC | `contracts/local-client-credential.md` §7 | `tests/contract/test_dx_local_client.py` |
| E | `contracts/elf-admission.md` §4 | `tests/contract/test_dx_elf_admission.py` |
| FR | `contracts/elf-admission.md` §5 | `tests/contract/test_dx_firmware_retention.py` |
| RR | `contracts/runtime-roots.md` §8 | `tests/contract/test_dx_roots.py` |
| OW | `tasks.md` DX-T006 | `tests/contract/test_dx_owner.py` |
| TT; MM-06…MM-09 | `contracts/debug-session.md` §8–§9 | `tests/contract/test_dx_session_templates.py` |
| NS | `contracts/debug-session.md` §9 | `tests/integration/test_dx_session_native.py` |
| IS | `contracts/debug-session.md` §9 | `tests/integration/test_dx_isolation_native.py` |
| PA | `contracts/debug-session.md` §8 | `tests/integration/test_dx_pause_native.py` |
| MM-01…MM-05, MM-10 | `contracts/debug-session.md` §8 | `tests/integration/test_dx_mmio_native.py` |
| EV | `contracts/debug-session.md` §9 | `tests/integration/test_dx_evidence.py` |
| XS | `contracts/evidence-dev.md` §5 | `tests/integration/test_dx_formal_preservation.py` |
| CL | `contracts/cli.md` §7 | `tests/contract/test_dx_cli.py` |
| IT | `contracts/ide-templates.md` §5 | `tests/contract/test_dx_ide_templates.py` |
| UI-01…UI-09 | `tasks.md` DX-T008 | `tests/e2e/developer-session.spec.ts` |
| UI-10 | `tasks.md` DX-T008 | `tests/contract/test_dx_ui_types.py` |
| JU | `contracts/junit-mapping.md` §6 | `tests/contract/test_dx_junit.py` |
| L-xx, R-1 | `tasks.md` DX-T009 | live procedures / regression (evidence only) |

## 15. REF-002 (SADS)
227 IDs selected (0031–0138 excl. 0104/0105, 0159–0279), each 025 disposition `needs_clarification` (normative text unavailable); 0044 keeps its register `needs_clarification`; 0001–0030 and 0139–0158 not selected. None satisfied.

## 16. Risks and open items

| ID | Item | Mitigation |
| --- | --- | --- |
| OI-1 | Real VS Code F5 over a Unix-socket target unproven. | DX-AC07. |
| OI-2 | Argv feasibility: P7 (v1.0), P8 (current) single runs. | NS-01. |
| OI-4 | Background-thread `quit`: P7 exploratory. | NS-11. |
| OI-5 | `LoadELF` physical-address default inferred. | both addresses checked; NS-16. |
| OI-6 | Pause semantics nondeterminism; clocking model unknown (transaction- vs time-driven RTL); instruction stepping across MMIO, halts and steps with a pending IRQ unmeasured; instruction-atomic MMIO is an assumption. | PA-01…PA-09; per-mode qualification. |
| OI-7 | Same-user threat model. | §8. |
| OI-8 | Old dev runtime roots accumulate until pruned. | Offline prune mode, `runtimeRoots.keep`; `doctor` reports root count and size. |
| OI-10 | RSP filter correctness in Renode's IronPython 2.7.12. | Common-subset source rule; MM-06…MM-09 under CPython and MM-10 (same corpus under the embedded interpreter); MM-01…MM-05 live. |
| OI-11 | DX relies on private Studio seams (launcher hand-off, `uvicorn.run` attribute, catch-all, store table, cookie, boundary rule, formal descriptor and ledger formats). | CN-01…CN-11 canary with exact messages; FU-4. |
| OI-13 | Cortex-Debug's four `mcu-debug.*` extension dependencies are fetched at VSIX install time (network, unpinned). | DX-T009 records their versions and VSIX hashes in evidence; a mismatch with the recorded set is a stated limitation of DX-AC07. |
| OI-14 | Renode stdout/stderr are discarded by `FixedProcessInstallation`; startup failures carry no Renode diagnostic. | The session script writes a bounded `<cpu>/session.log` (≤ 64 KiB: phase markers, exceptions caught by the script) whose digest is retained; Renode's own console stays unavailable (limitation). |
| OI-15 | Strand frequency on developer workstations (hard kills, power loss) is unmeasured; each formal/Autoverse strand occupies a Studio slot until FU-2. | Dev strands: settlement mode (§7.8, NS-23); formal/Autoverse: FU-2; DX-T009 records the number of strands observed. |
| OI-16 | DX enrollment and maintenance perform path-based I/O on the data root (Studio's formal enrollment uses the owned root anchor, A-002 C3); accepted same-user residual (the launcher holds the root lock). | BD-04 applies Studio's architecture checker; RR/PH tests cover symlink refusal. |
| FU-1 | Formal claim retirement surface (allocated follow-up, §7.8). | 024/002 amendment. |
| FU-2 | Settlement of stranded `unknown` runs in Studio (each occupies one of four active-run slots). | 002 amendment; DX limits strands to hard kills (D-DX21). |
| FU-3 | Duplicated formal runner logic in the dev lane (drift risk). | 024/002 amendment parametrizing the formal classes by provider ID; until then DX-T010 step 0 re-runs every M1-DX case. |
| FU-4 | 024/002 regression does not run DX's seam canary. | Request that 024/002 add `test_dx_studio_seams.py` to their selection (recorded, not authorized by 025). |

(OI-3 and OI-9 of v1.1 are closed; OI-12 of v1.3 is moot: no predecessor verification occurs with per-launch roots.)

## 17. Contract index and reinterpretations

| Contract | Content |
| --- | --- |
| `hdk.md`, `hdk-manifest.schema.json`, `hdk-trust.schema.json` | HDK release, builder, enrollment |
| `dev-policy.schema.json` | host policy |
| `dev-xdl.md`, `dev-xdl/*.xdl.template.json` (+ `derive_dev_xdl.py`, `SHA256SUMS`), `dev-session-parameters.schema.json` | dev XDL resources (normative templates) and the experiment-lite parameter list |
| `elf-admission.md` | inbox, admission, ELF rules, firmware/inbox maintenance |
| `local-client-credential.md` | launcher-minted CLI session; one-use browser sign-in exchange |
| `runtime-roots.md` | per-launch dev runtime roots, claim ledger, offline pruning, history across roots, strands |
| `cli.md`, `cli-output.schema.json` | CLI, code table, workspace files, status |
| `debug-session.md`, `debug-readiness.schema.json` (defines the `xverse.dx-session/1.0` projection, incl. readiness) | descriptor, phases, sandbox, templates, RSP filter, lifecycle, interfaces, tests |
| `ide-templates.md`, `ide-templates/*.template` | VS Code |
| `evidence-dev.md` | evidence, projection rules, generic surfaces |
| `junit-mapping.md` | DX4 |

Reinterpretations of the addendum (IDs unchanged; "addendum said" → "now"):

| # | Addendum said | Now |
| --- | --- | --- |
| 1 | readiness reports `attach:{host,port}` | a Unix socket path (`debug-session.md` §4) |
| 2 | a fixed loopback GDB port | no host port at all (P1) |
| 3 | command `xverse dx`, `open-studio` | `xverse-dx`, `studio` (`cli.md`) |
| 4 | a UI "mode selector" between lanes | lane fixed at project creation + badge (§7.11) |
| 5 | concurrent dev sessions | one active dev session per Studio (`debug-session.md` §3) |
| 6 | an idle lease | disconnect, attach timeout and lease bound a session (`debug-session.md` §7) |
| 7 | reruns of dev runs | disabled (`evidence-dev.md` §5) |
| 8 | HDK carries XDL resources, SVD, templates | HDK is data only, no SVD/templates; platform descriptions pinned (`hdk.md`) |
| 9 | HDK records source commit/dirty | a client-side claim recorded with the admission (`elf-admission.md`) |
| 10 | GDB filtering as a security control | accident prevention for a same-user threat model (§8) |
| 11 | "stop at entry" | zero RAM mailbox at the first stop (`ide-templates.md`) |
| 12 | exceptions mapped per type | any unexpected exception exits 4 `DX_INTERNAL_ERROR` (`cli.md` §3) |
| 13 | CLI authentication tied to the dev lane | launcher-minted local client session, independent of the dev lane (§7.3) |
| 14 | a dedicated dev Profile | the registered experiment-lite profile with closed parameters (D-DX20) |
| 15 | local HDK selection in the Studio UI | the HDK is selected only by the operator at launch (`--dx-hdk`, `--dx-hdk-trust`, policy `allowedHdks`) and shown read-only in the panel and status; changing it is a restart plus `xverse-dx retarget` (§7.5) |
