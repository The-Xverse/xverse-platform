# Contract — `xverse-dx` command-line client

Status: PLANNED. Requirements: DX-FR-004, DX-FR-005, DX-FR-009, DX-FR-010, DX-FR-012, DX-FR-014. Tasks: DX-T005 (core), DX-T007 (`ide-init`, `retarget`), DX-T010 (`test`). Output schema: [`cli-output.schema.json`](cli-output.schema.json) (Studio copy `SDX/schemas/cli-output.schema.json`; one `$defs` result type per command, §5). Acceptance: DX-AC04, DX-AC05, DX-AC06, DX-AC11, DX-AC12, DX-AC15, DX-AC16c, DX-AC17.

## 1. Packaging and name
Console script `xverse-dx = "xverse_studio_dx.cli.main:main"` in `services/studio-api/pyproject.toml` (installed with `uv sync --frozen`). Modules `SDX/cli/{__init__,main,client,workspace,ide,junit}.py` import only the standard library and `xverse_studio_dx.cli.*` (`test_cli_imports_stdlib_only`). No collision with `xdl`, `xverse-argus`, `xverse-studio`, `xverse-studio-dx`.

## 2. Global options and conventions
- `--json`: exactly one `xverse.dx-cli-output/1.0` object on stdout (`result` validated by the command's `$defs` type); diagnostics on stderr (≤ 200 lines).
- `--data-dir DIR`: flag; else `config.json.dataDir`; else Studio's default root (`$XDG_DATA_HOME/xverse-studio`, else `~/.local/share/xverse-studio`). The data root selects the launcher: the credential is located by its `dataRootKey` (`local-client-credential.md` §4), so a dev launcher and a disposable formal launcher on another root and port are addressed by `--data-dir` alone.
- `--workspace DIR` (default cwd). `--local-client-dir DIR` (else `$XVERSE_DX_LOCAL_CLIENT_DIR`, else the default of `local-client-credential.md` §3).
- HTTP: 10 s per request; headers per `local-client-credential.md` §4; on 401 re-read the credential once and retry once; `Idempotency-Key` per §6.
- Never writes secrets; never prints cookie/CSRF.
- SIGINT/SIGTERM during a wait: no stop is sent; the handle stays (phase `starting` or `ready`); exit 5 `DX_CANCELLED` with the run ID.

## 3. Exit codes

| Code | Meaning |
| --- | --- |
| 0 | success (`debug`: session ready; never "firmware passed") |
| 1 | `test` completed; ≥ 1 required case failed its assessment; no error/skip |
| 2 | invalid usage or local input |
| 3 | admission, identity, policy or revision conflict |
| 4 | unavailable, runtime failure, capacity, timeout; any unexpected exception (`DX_INTERNAL_ERROR`) |
| 5 | cancelled, stop not confirmed, cleanup not settled |

### 3.1 Total code table
Every listed code → exit. A server code not listed maps by HTTP status: 400, 404, 409, 412, 413, 422 → 3; 401, 403 → 4 (`DX_AUTH_FAILED`); 429, 5xx, transport → 4; any other status (e.g. 405, 415, 426 `API_VERSION_INCOMPATIBLE`, 428 `IDEMPOTENCY_REQUIRED`) → 4, with the server code kept in `error.details.serverCode`. `test_code_table_is_total` collects every code-shaped token inside backticks matching `^(DX|RTL)_[A-Z0-9]+(?:_[A-Z0-9]+)*$` or equal to one of the generic codes below, excluding bare prefixes and the environment-variable names of `tasks.md` (`RTL_BUNDLE`, `RTL_BUNDLE_M2`, `RTL_TRUST_CANDIDATE`, `DX_HDK`, `DX_HDK_TRUST`, `DX_BWRAP`, `DX_PLATFORM_CONTRACTS`, `DX_SAMPLE_WORKSPACE`), from `design.md`, `cli.md`, `elf-admission.md`, `local-client-credential.md`, `runtime-roots.md`, `dev-xdl.md`, `junit-mapping.md` and `debug-session.md` §3/§5/§10.5 and asserts each is in exactly one row below, and that the fallback covers 405/415/426/428. Codes only printed by the launcher's offline modes are marked (L); the CLI never receives them, but they are listed so the table is total.

| Exit | Codes |
| --- | --- |
| 1 | `DX_TEST_FAILED` |
| 2 | `DX_USAGE`, `DX_WORKSPACE_INVALID`, `DX_CONFIG_MISSING`, `DX_CONFIG_UNSAFE`, `DX_ELF_OUTSIDE_WORKSPACE`, `DX_ELF_NOT_REGULAR`, `DX_OUTPUT_EXISTS`, `DX_OUTPUT_UNWRITABLE` (E-35), `DX_TASKS_JSON_UNSUPPORTED`, `DX_BUILD_TASK_UNKNOWN` |
| 3 | `DX_ELF_TOO_LARGE`, `DX_FIRMWARE_TOO_LARGE`, `DX_ELF_REJECTED`, `DX_FIRMWARE_DIGEST_MISMATCH`, `DX_HDK_NOT_ALLOWED`, `DX_FIRMWARE_STORE_CORRUPT`, `DX_RETENTION_PLAN_STALE`, `DX_PRUNE_PLAN_STALE` (L), `DX_TEST_ROOT_NOT_DISPOSABLE`, `DX_FORMAL_PROJECT_AMBIGUOUS`, `DX_SETTLE_PLAN_STALE` (L), `DX_INPUTS_INVALID`, `DX_SESSION_STALE`, `DX_ATTACH_PATH_MISMATCH`, `DX_SESSION_UNSUPPORTED`, `DX_RETARGET_CONFLICT`, `NOT_FOUND`, `STATE_CONFLICT` (after 3 attempts), `REVISION_CONFLICT`, `PREFLIGHT_BLOCKED`, `PREFLIGHT_STALE`, `ADMISSION_REJECTED`, `IDEMPOTENCY_CONFLICT`, `RTL_DEV_PROFILE_UNSUPPORTED`, `RTL_DEV_FIRMWARE_UNKNOWN`, `RTL_DEV_POLICY_LIMIT`, `RTL_DEV_SOURCE_CHANGED`, `RTL_DEV_INSTALLATION_CHANGED`, `RTL_DEV_SOCKET_PATH_TOO_LONG`, `RTL_DEV_SESSION_PATH_BUSY`, `RTL_DEV_SESSION_PATH_UNSAFE` |
| 4 | `DX_STUDIO_UNREACHABLE`, `DX_CREDENTIAL_MISSING`, `DX_CREDENTIAL_UNSAFE`, `DX_AUTH_FAILED`, `DX_UNAVAILABLE`, `DX_NOT_CONFIGURED`, `DX_INBOX_UNSAFE`, `DX_INBOX_FULL`, `DX_FIRMWARE_STORE_FULL`, `DX_WORKSPACE_BUSY`, `DX_READY_TIMEOUT`, `DX_SESSION_FAILED`, `DX_DISPATCH_REFUSED`, `DX_TEST_INCOMPLETE`, `DX_TEST_FORMAL_CAPACITY`, `DX_TEST_FORMAL_UNAVAILABLE`, `DX_FORMAL_PROJECT_UNAVAILABLE`, `DX_SIGN_IN_UNAVAILABLE`, `DX_GDB_NOT_FOUND`, `DX_INTERNAL_ERROR`, `DX_STUDIO_UNVERIFIED` (E-18), `DX_STORE_UNAVAILABLE` (E-7, E-18), `DX_ROOT_IN_USE` (L), `DX_PRUNE_FAILED` (L), `DX_SETTLE_FAILED` (L), `RESOURCE_BUSY`, `PROVIDER_UNAVAILABLE`, `PROVIDER_TASK_PREPARATION_FAILED`, `RTL_DEV_INSTALLATION_UNAVAILABLE`, `RTL_DEV_POLICY_CHANGED`, `RTL_DEV_OWNER_BUSY`, `RTL_DEV_OWNER_RECOVERY_REQUIRED`, `RTL_DEV_RUN_ROOT_FULL`, `RTL_DEV_RUNTIME_ROOT_UNAVAILABLE`, `RTL_DEV_RUNTIME_DIR_UNAVAILABLE`, `RTL_DEV_SANDBOX_UNAVAILABLE`, `RTL_DEV_STAGING_UNAVAILABLE`, `RTL_RUN_ROOT_FULL`, `RTL_OWNER_BUSY`, `RTL_OWNER_RECOVERY_REQUIRED` |
| 5 | `DX_CANCELLED`, `DX_STOP_UNCONFIRMED`, `DX_CLEANUP_UNKNOWN`, `DX_CLEANUP_FAILED` |
| — | never an exit code: `DX_SESSION_ORPHANED` (stderr warning); informational codes shown in status, doctor, projection or JUnit only: `DX_HDK_PLATFORM_UNREVIEWED` and every other `DX_HDK_*`/`DX_POLICY_*`/`DX_SANDBOX_*` enrollment code (status `unavailableCode`; a session request then fails with `PROVIDER_UNAVAILABLE`), `DX_LOCAL_CLIENT_STATE_INVALID`, `DX_SIGN_IN_INVALID` (browser only), `DX_OWNER_GONE_SETTLED` (run reason), `DX_RUNTIME_ROOT_PRUNED`, `DX_SOCKET_STILL_ACCEPTING`, `DX_STALE_MARKER`, `DX_STARTUP_REFUSED` (E-13, E-18), `DX_TEST_NOT_STARTED` and the other projection reason codes of `debug-readiness.schema.json` |

### 3.2 Mapping Studio's real responses
Studio does not return provider codes as HTTP error codes; the CLI derives the reported code as follows (CN-04 pins the Problem body shape `{code, message, requestId, retryable, …details}`):
1. **Preflight** `POST /api/v1/projects/{projectId}/preflights` with body exactly `{"revision": <the revision returned by the inputs PUT (or by `GET /api/v1/projects/{projectId}` when no PUT was needed)>, "providerId": "renode.verilator.dev"}` (no refs; Studio's `Selection` model) → 200 with `status`; 412 `REVISION_CONFLICT` → re-`GET` the project once and, if its firmware and session inputs still equal this invocation's, retry once with the new revision, else exit 3. If `status != "ready"`: reported code = the `code` of the first entry of `diagnostics` with `severity == "error"` whose code is in §3.1; if none qualifies, `PREFLIGHT_BLOCKED` (exit 3). Example: a dev diagnostic `RTL_DEV_RUN_ROOT_FULL` → exit 4.
2. **Start** `POST /api/v1/runs` → 422 `ADMISSION_REJECTED` with a `diagnostics` array: same rule over that array, fallback `ADMISSION_REJECTED` (exit 3); 409 `RESOURCE_BUSY` / `PREFLIGHT_STALE` as their own codes; any other non-2xx per §3.1 fallback.
3. **Dispatch** (after a 2xx start): if the run becomes `failed` with run reason `PROVIDER_TASK_PREPARATION_FAILED`, the reported code is the first entry of the projection's `reasonCodes` that is an `RTL_DEV_*` code (the dev binding records it, `debug-session.md` §10.0); none → `DX_DISPATCH_REFUSED` (exit 4).
4. The reported code, the HTTP status and the original server code are all kept in the JSON `error` object (`code`, `httpStatus`, `serverCode`).

## 4. Workspace files (`<workspace>/.xverse-dx/`, directory 0700)

| File | Mode | Schema (`$defs`) | Lifecycle |
| --- | --- | --- | --- |
| `.gitignore` | 0644 | content `*\n` | `ide-init` |
| `config.json` | 0600 | `workspaceConfig` (`projectId`, `dataDir`, `workspaceKey`, `socketPath`, `hdkId`, `hdkVersion`, `irqConnected`, `buildTaskLabel`, `elfPath`, `armToolchainDir`, `xverseDxPath`, `generatedLaunchSha256`, `generatedTasksSha256`) | `ide-init`, `retarget`; validated on every read: regular file, owner euid, mode 0600, not tracked by git (`git -C <workspace> ls-files --error-unmatch .xverse-dx/config.json` must fail; if `git` is absent the check is skipped with a stderr warning), exact schema — else exit 2 `DX_CONFIG_UNSAFE` |
| `lock` | 0600 | empty; `flock(LOCK_EX)` for `prepare`, `run`, `debug`, `stop`, `retarget`, `maintenance`, waiting up to 20 s (polling every 100 ms) so a VS Code `postDebugTask` stop can finish before the next `preLaunchTask` | still busy after 20 s → 4 `DX_WORKSPACE_BUSY` |
| `pending.json` | 0600 | `workspacePending` | §6 |
| `session.json` | 0600 | `workspaceSession` (`runId`, `ownerGeneration`, `phase: starting|ready`, `socketPath`) | written immediately after the 2xx of `POST /api/v1/runs` with `phase:"starting"`; `debug` rewrites it with `phase:"ready"` and the published `debug.attach.socketPath`; deleted when the run is observed terminal by any command |
| `session/firmware.elf` | 0400 | admitted ELF copy | `debug` (ready); deleted with `session.json` |
| `ide/launch.json`, `ide/tasks.json`, `ide/tasks.json.before` | 0600 | previews / pre-merge copy | `ide-init`, `retarget` |

## 5. Commands
Policy-dependent defaults are `min(default, policy maximum)` from `GET /api/v1/dx/status`. Result `$defs` per command: `doctorResult`, `ideInitResult`, `retargetResult`, `prepareResult`, `sessionResult` (`run`, `debug`, `status`, `stop`), `studioResult`, `testResult`, `firmwarePruneResult`.

### `doctor [--workspace DIR] [--json]`
Checks in order (`{id, status, detail}`): `python`, `credential`, `studio`, `dev-provider`, `hdk`, `policy`, `capacity` (current root's claims of 128, number and total size of dev runtime roots vs `runtimeRoots.keep`, `strandedRuns`, formal claims and ownership, `formalDataRoot`, firmware store; `warn` below 16 claims, roots > keep, ≥ 1 stranded run (detail: "each occupies one of Studio's four active-run slots"), or store > 90 %; `fail` at 4 stranded runs with the remedy "use a new data root"), `owner` (`fail` when fenced, remedy "restart the launcher"), `socket` (published `socketBase` is a real 0700 directory owned by euid; `config.json.socketPath` equals the path for this workspace under the published base, else `warn` "run `xverse-dx retarget --write`"), `sandbox` (status `sandbox == "valid"`; then `<policy.bwrapPath> --unshare-user --unshare-net --ro-bind / / -- /bin/true` with the bwrap path published in status `policy.bwrapPath` (the binary sessions use), `fail` with the user-namespace prerequisite text of `design.md` §2.1), `gdb` (`--version` contains `15.2`, else `warn`), `cortex-debug` (`~/.vscode/extensions/marus25.cortex-debug-1.12.1*/package.json` version, else `warn`), `workspace` (`xverseDxPath` and `armToolchainDir` exist; `warn` if `.vscode/launch.json` or `.vscode/tasks.json` is tracked by git, since they contain absolute host paths). Dependencies: `credential` fail → `studio` and all server checks `fail` "skipped: credential unavailable"; `studio` fail → server checks `fail` "skipped: studio unreachable"; dev provider unavailable → `hdk`, `policy`, `owner`, `socket`, `sandbox` `fail` with the code. Exit 0 if no `fail`, else 4.

### `ide-init --build-task LABEL --elf RELPATH [--project ID] [--irq-disconnected] [--write] [--merge-tasks] [--workspace DIR] [--json]`
Unless `--project`: `POST /api/v1/dx/projects {"name": "<workspace basename> (DX) <workspaceKey>", "irqConnected": !irq_disconnected}` — create-or-get by exact name (`dev-xdl.md` §4), so a retried `ide-init` never creates a second project. Reads `socketBase` and the HDK identity from `GET /api/v1/dx/status`. Writes `config.json` (new random `workspaceKey` only when no config exists; `socketPath = <socketBase>/xverse-dx/<workspaceKey>/gdb.sock`; absolute `dataDir`, `xverseDxPath`, `armToolchainDir`) and IDE files per `ide-templates.md` §3, recording the SHA-256 of each file it generated. Stderr notes that `.vscode/launch.json` and `.vscode/tasks.json` contain absolute host paths and should not be committed.

### `retarget [--data-dir DIR] [--project ID | --new-project] [--write] [--workspace DIR] [--json]` (DX-T007)
Rebinds a workspace after an HDK upgrade, a socket-base change or a data-root move, keeping `workspaceKey`:
1. `GET /api/v1/dx/status` of the selected data root → HDK identity, `socketBase`.
2. Project: `--project ID` → that project; else `config.projectId` if `GET /api/v1/projects/{id}` succeeds on this root; else (404, data-root move) `--new-project` required → `POST /api/v1/dx/projects` (otherwise exit 3 `DX_RETARGET_CONFLICT` "project not on this data root; pass --new-project or --project").
3. HDK: if the project's HDK/model leaves differ from the enrolled HDK, `PUT /api/v1/dx/projects/{id}/inputs {"retargetHdk": true}` with `If-Match` (one revision; `dev-xdl.md` §4).
4. Config: new `dataDir`, `projectId`, `hdkId`, `hdkVersion`, `socketPath` (computed from the published base and the kept key).
5. IDE files: for each of `.vscode/launch.json`, `.vscode/tasks.json`: if its SHA-256 equals the recorded `generated…Sha256`, it is regenerated (with `--write`) and the new digest recorded; otherwise the new version is written to `.xverse-dx/ide/` as a preview and stderr explains the one line to change (`gdbTarget`). Without `--write` nothing is written; the result lists the planned changes.

### `prepare [--elf RELPATH] [--workspace DIR] [--json]`
Lock → stage + admit (`elf-admission.md` §2) → `GET /api/v1/projects/{projectId}` → `PUT /api/v1/dx/projects/{projectId}/inputs` `{"firmwareAdmissionId": <id>, "session": null}` with `If-Match` (no revision if nothing changed). On 412: re-`GET` once and retry once if the project's firmware and session inputs still equal the pre-attempt values; otherwise exit 3 `REVISION_CONFLICT`. Result `{admission, projectId, revision}`.

### `run [--elf RELPATH] [--virtual-ns N=110000000] [--wall-seconds N=30] [--workspace DIR] [--json]`
Lock; handle step (as `debug` step 1); resolve `pending.json` (§6); stage + admit; one `PUT …/inputs` with firmware and run session inputs (§6.1); preflight with `providerId:"renode.verilator.dev"` (not ready → §3.2); write `pending.json`; `POST /api/v1/runs` (non-2xx → §3.2); on 2xx write `session.json` (`starting`), delete `pending.json`; poll `GET /api/v1/dx/runs/{runId}/session` every 250 ms until terminal or `wallSeconds + 30` s (4 `DX_READY_TIMEOUT`, handle kept). Outcome by projection: `run-completed` + cleanup `released` → 0; `user-stop`/`user-cancel` + `released` → 5 `DX_CANCELLED`; state `failed` with cleanup `released` or `not-acquired` → 4 with the code of §3.2 (3.) or `DX_SESSION_FAILED`; cleanup `unknown`/`failed` → 5; cleanup `in-progress`/`not_started` → keep polling. Handle deleted at terminal.

### `debug [--elf RELPATH] [--lease-seconds N=1800] [--attach-timeout N=120] [--allow-mmio-debugger-reads] [--workspace DIR] [--json]`
1. Lock. Handle: if `session.json` exists, `GET …/session` (this read also makes Studio reconcile the run): terminal → delete handle and ELF copy; active and same `ownerGeneration` → `stop` (require cleanup `released` or `not-acquired`, else exit 5); **different `ownerGeneration`** (started by a previous launcher, never owned by the current backend): if the state is terminal or `unknown`, delete the handle and ELF copy, print `DX_SESSION_ORPHANED: run <id> was started by a previous Studio launcher (state <state>, cleanup <cleanup>); handle discarded.` and continue (an `unknown` run remains a stranded Studio run, `runtime-roots.md` §7); otherwise re-read once after 1 s and, if still neither terminal nor `unknown`, exit 3 `DX_SESSION_STALE` ("Studio has not reconciled run <id> yet; retry."). 404 → delete handle.
2. Resolve `pending.json` (§6).
3. Stage + admit; one `PUT …/inputs` with firmware and debug session inputs (§6.1); preflight (§3.2); write `pending.json`; `POST /api/v1/runs` (§3.2); on 2xx write `session.json` (`starting`), delete `pending.json`.
4. Poll ≤ 30 s until `readiness.status == ready` (else 4 `DX_READY_TIMEOUT`, or the failure code per `run`; handle kept so the next invocation stops the run).
5. The published `debug.attach.socketPath` must equal `config.json.socketPath` (the path written into `launch.json`); else stop the run and exit 3 `DX_ATTACH_PATH_MISMATCH` with the remedy "run `xverse-dx retarget --write`". The CLI never derives the path from its own environment.
6. Copy the admitted ELF to `session/firmware.elf` (verify SHA-256); rewrite `session.json` with `phase:"ready"` and `socketPath`; exit 0.

### `status`, `stop`, `studio`
`status [--run-id ID | --workspace DIR]`: `GET /api/v1/dx/runs/{runId}/session`; deletes the handle when terminal; exit 0, or by §3.1 (404 `NOT_FOUND`, 422 `DX_SESSION_UNSUPPORTED` → 3).
`stop [--run-id | --workspace] [--wait-seconds N=15]`: (1) `GET /api/v1/runs/{runId}` → `stateVersion`, `state`; terminal → (3); (2) `POST /api/v1/runs/{runId}/commands` body `{"kind": "stop", "expectedStateVersion": <stateVersion>}` with one `Idempotency-Key` per attempt; on 409 `STATE_CONFLICT` re-read and retry with a **new** key (≤ 3 attempts; a key is reused only for transport retries of the same body); (3) poll `GET …/session` every 250 ms ≤ N s; exit 0 iff terminal and cleanup `released` or `not-acquired`; 5 otherwise. A run with a different `ownerGeneration` is handled as in `debug` step 1 (no command is sent).
`studio [--open]`: without `--open` prints `http://<host>/?project=<projectId>&run=<runId>`; with `--open` calls `POST /api/v1/dx/browser-sign-in` and opens the returned one-use `signInUrl` in the default browser (`webbrowser.open`), which signs the browser in and lands on Studio (`local-client-credential.md` §6); the deep link is printed for use after sign-in. 404 from the mint route → 4 `DX_SIGN_IN_UNAVAILABLE` ("start the launcher with --local-client").

### `test --suite reference-formal --junit PATH [--project ID] [--enrollment-id ID] [--data-dir DIR] [--json]`
`junit-mapping.md` (§0 order: disposable-root check, project selection or headless creation when `--project` is omitted, capacity preflight). Requires a launcher on that data root with the formal flags, `--local-client` and `--formal-disposable-root`; otherwise exit 3 `DX_TEST_ROOT_NOT_DISPOSABLE` with a skipped-case JUnit file. E-35 (1): before any request the output path is checked (it must not exist, its parent must be an existing directory writable by this user); otherwise exit 2 `DX_OUTPUT_UNWRITABLE` (stderr `xverse-dx: DX_OUTPUT_UNWRITABLE: cannot write the JUnit file <path> (<reason>); nothing was started.`), nothing is started and no claim is used. If the file still cannot be written after the cases ran (the directory changed meanwhile), the result stays in the JSON output and the command exits 4 `DX_TEST_INCOMPLETE` naming the write error.

### `maintenance firmware-prune (--plan [--keep-newest N=1] [--include-inbox] | --apply PLAN_ID)`
`elf-admission.md` §5.

## 6. Idempotency, `pending.json` and handle lifecycle
Keys: start `dx-<32 hex>` stored in `pending.json`; admission and retention requests: fresh `dx-<32 hex>` each (their routes run inside Studio's `Store.idempotent` transaction and pass its `db` to every `Store.put`); DX project create (create-or-get by name) and inputs PUT (content-compared, `If-Match`) send **no** Idempotency-Key and are never wrapped in `Store.idempotent` (`dev-xdl.md` §4); stop: per attempt as in §5.

`pending.json` = `{schemaVersion, idempotencyKey, projectId, snapshotId, preflightId, firmwareSha256, sessionKind, sessionInputsDigest, createdAtUtc}` with `sessionInputsDigest = H(C(session))`, where `session` is exactly the §6.1 object sent in the inputs PUT. Written immediately before `POST /api/v1/runs`. After the request:
- **2xx** → write `session.json` (`starting`), delete `pending.json`.
- **Definitive refusal** = a 4xx response with a Problem body (e.g. `ADMISSION_REJECTED`, `RESOURCE_BUSY`, `PREFLIGHT_STALE`) → delete `pending.json`, exit per §3.2.
- **Ambiguous** = transport failure, timeout, or any 5xx (Studio may have created the run) → keep `pending.json`, exit 4 (`DX_STUDIO_UNREACHABLE` or the 5xx code).

Resolution at the start of the next `run`/`debug` (before staging):
1. `GET /api/v1/runs?projectId=<projectId>` (pages of 200); find the run with `snapshotId == pending.snapshotId`.
2. Found, active: adopt only if `firmwareSha256`, `sessionKind` and `sessionInputsDigest` all equal what this invocation will request (an `allow` session is never adopted by a `refuse` request); adopt = write `session.json` (`starting`), continue polling. Otherwise `stop` it (generation-checked) and continue fresh.
3. Found with a current-launch projection of `unknown` → keep the pending record and return
   exit 5, `DX_CLEANUP_UNKNOWN`. Send neither Start nor Stop. The next invocation rechecks the
   same snapshot. A matched run that later has an active, same-generation projection can be
   adopted under step 2. A terminal match can continue fresh. An unknown prior-launch
   projection follows the existing restart behavior.
4. Not found and all three values equal → replay `POST /api/v1/runs` with the stored key and body once: 2xx → adopt; definitive refusal → continue fresh; ambiguous → keep `pending.json`, exit 4. Not found and any value differs → continue fresh.
5. `pending.json` is deleted before any fresh start.

### 6.1 Inputs request (`cli-output.schema.json` `$defs/dxInputsRequest`; server and client)
JSON, camelCase, no additional properties:
- `firmwareAdmissionId`: `"fwa-…"` or `null` (unchanged).
- `session`: `null` (unchanged) or one of
  - run: `{"kind":"run","irqConnected":bool,"virtualDurationNs":int 1000000..1000000000,"wallTimeoutSeconds":int 1..300}`;
  - debug: `{"kind":"debug","irqConnected":bool,"workspaceKey":"w-<16 hex>","attachTimeoutSeconds":int 10..600,"leaseSeconds":int 60..3540,"mmioDebuggerReads":"refuse"|"allow"}`.
  Ranges are the schema maxima; the server additionally applies the policy maxima (`RTL_DEV_POLICY_LIMIT`). The CLI fills `irqConnected` from `config.json.irqConnected` (set by `ide-init --irq-disconnected`) and `workspaceKey` from `config.json`.
- `retargetHdk`: `true` replaces the project's HDK and model leaves by the currently enrolled HDK (`dev-xdl.md` §4); default `false`; may be combined with the other fields.

## 7. Tests (`tests/contract/test_dx_cli.py`)
Harness: a real DX app (`create_app` + `install_dx`) served by `uvicorn` on an ephemeral port in a thread; the credential file is produced by a real `LocalClientIssuer`; `config.json` is written by the fixture with a fixed `workspaceKey`, `socketPath` from the app's published base, `buildTaskLabel:"build firmware-v1"`, `armToolchainDir` = dirname of `shutil.which("arm-none-eabi-gdb")`, `xverseDxPath` = the console script under test, mode 0600; fixture workspaces are not git repositories (git check skipped with its warning) except the tracked variant of CL-23, which runs `git init` and `git add .xverse-dx/config.json` in its workspace. Ambiguous-transport cases (CL-06, CL-15, CL-19, CL-30) use a test proxy: an HTTP/1.1 relay (`http.server` + `http.client`) on another ephemeral port that forwards each request with `Host` and `Origin` rewritten to Studio's values and can drop the response of the Nth request after Studio processed it, or answer 502 itself; the fixture rewrites the credential file's `baseUrl`/`host` to the proxy. Fault cases install a test-only binding for `renode.verilator.dev` in `installed_providers` of the in-process app (cleanup `unknown`; a permanently `reconciling` run; a dispatch refusal). Native cases use the real dev provider (DX-T006 done).

| Case | Stimulus | Expected |
| --- | --- | --- |
| CL-01 | every command `--json`, Studio down | one JSON object, exit 4 `DX_STUDIO_UNREACHABLE` |
| CL-02 | unknown flag | exit 2 `DX_USAGE` |
| CL-03 | `prepare` twice, same ELF | same `admissionId`; second issues no revision |
| CL-04 | `prepare` while the browser changed Scenario `metadata.description` | one retry; both kept; exit 0 |
| CL-05 | `prepare` while the browser changed the firmware artifact | exit 3 `REVISION_CONFLICT` |
| CL-06 | `debug` with the `POST /runs` response dropped, then `debug` again (same ELF, same flags) | one run; adopted; `pending.json` gone |
| CL-07 | concurrent `debug`, same workspace, the first holding the lock > 20 s (test hook keeps the lock) | second exits 4 `DX_WORKSPACE_BUSY` after ≈ 20 s |
| CL-08 | `stop` with fault binding (cleanup `unknown`) | 5 `DX_CLEANUP_UNKNOWN`; handle kept |
| CL-09 | native: launcher SIGKILLed during a ready `debug` session, relaunched; `debug` again in the same workspace | `DX_SESSION_ORPHANED` on stderr; handle and ELF copy deleted; new session ready on the reclaimed socket directory; no command sent to the old run |
| CL-10 | injected exception | 4 `DX_INTERNAL_ERROR` |
| CL-11 | every command's output | `result` valid against its `$defs` type in the Studio schema copy (registry incl. `debug-readiness.schema.json`) |
| CL-12 | scan of workspace files, stdout, stderr | no cookie/CSRF/sign-in token |
| CL-13 | pending run ended by attach timeout before the next `debug` | resolved as terminal; fresh run |
| CL-14 | pending run active with old firmware; developer rebuilt | old run stopped; new run with the new digest |
| CL-15 | pending start never reached Studio; preflight expired | replay → definitive refusal → fresh start succeeds |
| CL-16 | handle names a terminal run | handle and ELF copy deleted; new session |
| CL-17 | `status` loop for 600 s with credential rotation every ~1 s (test setting of `ROTATE_BEFORE_SECONDS`) | all exit 0 |
| CL-18 | `run` ending `user-cancel` | 5 `DX_CANCELLED` |
| CL-19 | `stop` response dropped, then `stop` again | second reports terminal, exit 0 |
| CL-20 | fault binding whose readiness is ready at preflight and returns `RTL_DEV_OWNER_BUSY` at `Runs.start`'s readiness recheck → start refused 422 `ADMISSION_REJECTED` with that diagnostic | `pending.json` deleted; reported code `RTL_DEV_OWNER_BUSY`, exit 4; `serverCode` `ADMISSION_REJECTED` |
| CL-21 | pending active run started with `--allow-mmio-debugger-reads`; next `debug` without it | not adopted; that run stopped; new run `refuse` |
| CL-22 | SIGINT during readiness wait; next `debug` | handle `starting` present → old run stopped; new session ready |
| CL-23 | `config.json` mode 0644 / tracked by git (`git init` fixture) / symlink | exit 2 `DX_CONFIG_UNSAFE` |
| CL-24 | preflight 200 `blocked` with diagnostic `RTL_DEV_RUN_ROOT_FULL` (fixture ledger with 128 entries) | reported code `RTL_DEV_RUN_ROOT_FULL`, exit 4; stderr names the restart remedy |
| CL-25 | handle with another `ownerGeneration`, run still `reconciling` on two reads (fault binding) | exit 3 `DX_SESSION_STALE` |
| CL-26 | `test` against a launcher without `--formal-disposable-root` | exit 3 `DX_TEST_ROOT_NOT_DISPOSABLE`; JUnit file with both cases skipped (DX-T010) |
| CL-27 | `stop` with one `STATE_CONFLICT` (state changed between read and command) | second attempt uses a fresh key and the new `stateVersion`; exit 0 |
| CL-28 | native: debug session whose GDB stays connected after its parent process died; `xverse-dx stop` | `user-stop`, cleanup `released`, exit 0 |
| CL-29 | `debug` started while a `stop` holds the lock for 3 s | `debug` waits, then succeeds |
| CL-30 | `POST /runs` answered 502 by the proxy after Studio created the run; `debug` again | `pending.json` kept after the first; second adopts the run |
| CL-31 (DX-T007) | `retarget --write` after the launcher is restarted with an HDK 1.1.0 (fixture HDK, allowed in policy) | one revision `retargetHdk`; config `hdkVersion 1.1.0`, `workspaceKey` unchanged; unmodified `launch.json` regenerated; next `run` succeeds |
| CL-32 (DX-T007) | `retarget --write --new-project` against a new data root | new dev project created; config `dataDir`, `projectId`, `socketPath` updated; a user-modified `launch.json` is left unchanged and a preview written |
| CL-33 | `studio --open` (browser opening monkeypatched to capture the URL) | URL matches `^http://127\.0\.0\.1:\d+/dx/sign-in\?t=`; POSTing the token with the exact Origin yields a session cookie (LC-19) |
| CL-34 | dispatch refused by a fault binding (dev code `RTL_DEV_INSTALLATION_UNAVAILABLE`) | run reason `PROVIDER_TASK_PREPARATION_FAILED`, projection cleanup `not-acquired` with that reason code; CLI reports `RTL_DEV_INSTALLATION_UNAVAILABLE`, exit 4 |
| CL-35 | `config.json.socketPath` differs from the published path | run stopped; exit 3 `DX_ATTACH_PATH_MISMATCH`; stderr names `xverse-dx retarget --write` |
| CL-36 | Start response times out while the original current-launch run is awaiting dispatch and a retry observes unknown | exit 5 `DX_CLEANUP_UNKNOWN`; keep the same pending record and send neither Start nor Stop; after dispatch settles adopt that same run and clear pending |
| LC-08, LC-16 | `local-client-credential.md` §7 through the real CLI client | as specified there |
| `test_code_table_is_total`, `test_cli_imports_stdlib_only` | — | as §1/§3.1 |
