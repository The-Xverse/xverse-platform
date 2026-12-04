# Contract — developer session lifecycle, sandbox, GDB endpoint and module interfaces

Status: PLANNED. Requirements: DX-FR-006, DX-FR-007, DX-FR-008, DX-FR-009, DX-FR-010. Tasks: DX-T004 (descriptor, admission, projection route), DX-T006 (owner, per-launch runtime roots, session, sandbox, templates, qualification constant, evidence writer). Acceptance: DX-AC07…DX-AC11, DX-AC14. Projection schema: [`debug-readiness.schema.json`](debug-readiness.schema.json). `SDX/` = `services/studio-api/src/xverse_studio_dx/` (DX package, outside the formal inventory); `DEV/` = `SDX/provider/`.

## 1. Scope
One dev session = one Studio run of provider `renode.verilator.dev`. `kind=run` runs the firmware for a bounded virtual interval without debugger and records the four RAM mailbox words. `kind=debug` exposes one GDB connection through a Unix socket and records the mailbox words when the session ends. Neither kind produces a firmware verdict or case assessment.

## 2. Descriptor (`DEV/adapter.py::RenodeVerilatorDevProvider.descriptor()`)

```json
{"providerId": "renode.verilator.dev", "providerVersion": "0.1.0", "contractVersion": "1.0", "discoveryVersion": "1.0",
 "name": "Renode + Verilator M55/APB3 developer session", "maturity": "prototype", "available": true,
 "hostCompatible": "<platform.system()=='Linux' and machine()=='x86_64'>", "supportedHostOS": ["Linux"], "architectures": ["x86_64"],
 "evidenceScope": "exploratory_developer", "implementationDigest": "sha256:…",
 "realizationClasses": ["simulated"], "targetClasses": ["process"], "hostExecutionClass": "native-process",
 "supportedXdlVersions": ["xverse.io/xdl/v1alpha1"], "clockDomains": ["host-monotonic"],
 "operations": ["start", "stop", "cancel"],
 "capabilityRecords": [<one per operation: targetClass "process", legalStates as the formal adapter, parametersSchema closed empty object, authorityRequirements ["native-backend-owned", "developer-policy"], physicalEffects false, maxDurationSeconds 3540>],
 "limits": {"maxDurationSeconds": 3540, "maxConcurrentRuns": 1, "maxStartupSeconds": 10, "maxCleanupSeconds": 5, "maxClaimsPerRuntimeRoot": 128},
 "limitations": ["Exploratory developer lane: observations only, never a firmware verdict or case assessment.",
                 "Reference M55/APB3 contract on Linux x86_64 only.",
                 "The GDB endpoint is a same-user local Unix socket; GDB or monitor commands the developer sends can change simulation state and are not audited.",
                 "Debugger access to the IP register aperture is refused unless the developer opts in; opted-in reads advance RTL time. Studio never reads MMIO.",
                 "Pause, step and pending-interrupt behavior is qualified per mode; see GET /api/v1/dx/status pauseQualification."],
 "developerSession": {"contractVersion": "1.0", "laneNamespace": "org.xverse.studio.rtl-dev", "experimentProfile": "io.xverse.experiment/0.1",
                      "sessionSchema": "xverse.dx-session/1.0", "firmwareAdmission": "local-inbox/1.0", "statusRoute": "/api/v1/dx/status"}}
```
**Static descriptor rule.** Every value above is a constant of the DX package except `implementationDigest` (changes only with installed code) and `hostCompatible`/`available` (constant for a launch). Policy limits, `runEnabled`/`debugEnabled`, HDK identities, the runtime root name, `installationDigest` and `pauseQualification` are **not** in the descriptor; they are served by `GET /api/v1/dx/status` and readiness facts. Studio's capability digest therefore changes only with DX/Studio code or dev-lane availability (XS-06, XS-07). `laneNamespace` is a label naming the dev resource namespace; it is not an XDL profile, not registered and not part of any schema; the only profile used is `io.xverse.experiment` 0.1 (`dev-xdl.md`). `pauseQualification` (served by status) is the constant `PAUSE_QUALIFICATION` in `DEV/qualification.py`, created by DX-T006 with all four modes (`breakpointHalt`, `instructionStep`, `pendingIrqHalt`, `stepWithPendingIrq`) `"unqualified"`; DX-T009 (and DX-T010 at its re-baseline) may edit only this constant, setting each mode `"qualified"` (its PA cases PASS) or `"unsupported"` (measured deviation, listed as a limitation; DX-FR-007). The edit changes the dev `implementationDigest`, so the editing task re-runs NS-01, NS-09, UI-02, UI-03, EV-01, XS-06, XS-07 and R-1 on the edited candidate. The limitation strings contain the aperture only in words (no hexadecimal address).

## 3. Phases (the 024 nine-phase graph, unchanged names)

| Phase | Dev effect |
| --- | --- |
| `fw-prepare` | Copy the store `firmware.elf` into `<run>/firmware/firmware.elf`, re-hashing in chunks against the admission digest (`RTL_DEV_SOURCE_CHANGED`). |
| `ip-prepare` | Copy the enrolled HDK `model/libVtop.so` into `<run>/ip/libVtop.so`, re-hashing (`RTL_DEV_INSTALLATION_CHANGED`). |
| `fw-start`, `ip-start` | Activate bindings; no process. |
| `cpu-prepare` | Create `<run>/cpu/`; copy the selected platform file from the HDK installation, re-checking its digest against `reference_contract.PLATFORM_DIGESTS`; render `run.resc` and `session.py` from `session_templates.py` (§6.1); create `child-env` (reused A-001 helpers); for `debug` create the socket directory (§5); freeze generated-script identity `xverse.rtl-dev-generated-scripts/1.0` (024 manifest rule, members `run.resc`, `session.py`); construct the `FixedProcessInstallation` (§4). |
| `cpu-start` | Re-check scripts, `child-env`, socket directory; any marker file present before launch → `RunFailure("RTL_DEV_SOURCE_CHANGED", "STALE_MARKER")` (startup failure, run `failed`, stopReason `startup-failed`, reason `DX_STALE_MARKER`); launch on the backend-task thread, which stays alive until cleanup completes (PDEATHSIG is delivered when the forking thread exits); `configure(b"")`. |
| `cpu-ready` | Within 10 s from backend-task entry: valid `ready.json`, child `running`, and for `debug` `gdb.sock` is `S_ISSOCK`, owner euid, mode 0600, in its 0700 directory. |
| `fw-ready`, `ip-ready` | `ready.json` digests equal the frozen values. |

## 4. Sandbox launch
`FixedProcessInstallation(executable=Path(policy.sandbox.bwrapPath), arguments=sandbox.build_argv(...)[1:], working_directory=<run>/cpu, environment=tuple(sorted(closed_child_environment(child_env, "none", None, None).items())), files=(bwrap pin, renode apphost pin (trust `apphostSha256`), run.resc, session.py, platform file, staged firmware, staged model))`.

Arguments, exact order (`<cpu>` = `<run>/cpu`, `<R>` = the socket base chosen at enrollment (§5), `<sock>` = socket directory, `<renode>` = enrolled apphost):
```text
--unshare-user --unshare-pid --unshare-net --unshare-ipc --unshare-uts --die-with-parent --new-session
--ro-bind / / --dev /dev --proc /proc --tmpfs /tmp --tmpfs <R> --bind <cpu> <cpu> [--bind <sock> <sock>] --chdir <cpu>
-- <renode> --disable-xwt --plain -P -1 --hide-log --hide-analyzers <cpu>/run.resc
```
`--tmpfs <R>` and `[--bind <sock> <sock>]` (bwrap creates the mount point inside the tmpfs) are present for both kinds and debug only respectively; `<R>` is always valid for an enrolled dev lane (§5). Every path matches `^/[A-Za-z0-9_./-]+$` (`RTL_DEV_SANDBOX_UNAVAILABLE`). Process tree: outer bwrap (owned) → bwrap init → renode; native tests assert exactly three processes.

## 5. Socket base, socket directory (debug only) and witness
**Socket base `<R>` (chosen once at enrollment, published):** the launcher's `XDG_RUNTIME_DIR` if set and an absolute, real directory owned by euid with mode 0700; otherwise `/tmp/xverse-dx-<euid>` (created 0700 if absent; must be a real directory owned by euid with mode 0700). Neither usable → `UnavailableProvider("renode.verilator.dev","RTL_DEV_RUNTIME_DIR_UNAVAILABLE")`. `<R>` is published as `socketBase` in `GET /api/v1/dx/status`; the per-session socket path `<R>/xverse-dx/<workspaceKey>/gdb.sock` is published as readiness `debug.attach.socketPath`. The CLI and the VS Code configuration use only these published values (`cli.md` §5, `ide-templates.md` §3); no client recomputes them from its own environment.

**Directory checks (`sandbox.prepare_socket_directory(base, workspace_key) -> (Path, lock_fd)`), before launch:** (1) `<R>/xverse-dx` created 0700 if absent, verified real/owned/0700 (else `RTL_DEV_RUNTIME_DIR_UNAVAILABLE`); (2) `len(os.fsencode(<R>/xverse-dx/<key>/gdb.sock)) ≤ 107` (`RTL_DEV_SOCKET_PATH_TOO_LONG`; also at preflight); (3) key directory `<D> = <R>/xverse-dx/<key>`: if absent, create it 0700 (exclusive) and create `<D>/owner.lock` (0600, `O_EXCL|O_NOFOLLOW`); if present, it is **reclaimed** only when it is a real directory owned by euid with mode 0700 whose entries are a subset of {`owner.lock` (regular file), `gdb.sock` (socket)} and `flock(owner.lock, LOCK_EX|LOCK_NB)` succeeds (its previous holder — a session of this or an earlier, dead launcher — no longer exists); then a stale `gdb.sock` is unlinked. Lock held by another live session → `RTL_DEV_SESSION_PATH_BUSY` (remedy printed by the CLI: "another session uses this workspace; run `xverse-dx stop`"); any other content or mode → `RTL_DEV_SESSION_PATH_UNSAFE` (remedy: inspect and remove the directory). (4) The session keeps the lock fd (host side, never passed into the sandbox) until cleanup ends; the kernel releases it if the launcher dies, so a crash never leaves the directory permanently busy.

Witness after `OwnedChild.stop` returned `released` (`sandbox.wait_socket_refuses(path, deadline) -> bool`): every 20 ms, `connect()` a new `AF_UNIX` stream socket with a 20 ms timeout; `ECONNREFUSED` or `ENOENT` → `True`; still connecting at the shared cleanup deadline → `False` → cleanup `unknown`, reason `DX_SOCKET_STILL_ACCEPTING`, owner fenced. It proves only that the session socket stopped accepting; process absence follows from PID-namespace teardown and is tested natively (NS-12, NS-13). Then `unlink(gdb.sock)` if `S_ISSOCK`, unlink `owner.lock`, `rmdir` the key directory, close the lock fd; under `unknown` nothing is removed and the lock is released only with the process (the next session reclaims the directory per (3) once the lock is free).

## 6. Session templates, markers and the RSP filter

### 6.1 Templates (DX-package code, `DEV/session_templates.py`)
ASCII `bytes` constants rendered with the reused `execution.render_template` (token set must equal the supplied set; `*_PATH`/`*_DIRECTORY` → path grammar, others → value grammar `[A-Za-z0-9][A-Za-z0-9_.:-]{0,127}`; failures mapped by `dev_code`, §10.5).

`DEV_DEBUG_RESC`:
```text
:name: X-Verse developer session (debug, template v1)
mach create "m55-rtl-developer"
using sysbus
machine LoadPlatformDescription @%%PLATFORM_PATH%%
ip SimulationFilePathLinux @%%MODEL_PATH%%
sysbus LoadELF @%%FIRMWARE_PATH%%
machine StartGdbServer 3333 false
include @%%SESSION_SCRIPT_PATH%%
```
`DEV_RUN_RESC`: identical without the `StartGdbServer` line and with `(run, template v1)`.

| Template | Tokens | Values |
| --- | --- | --- |
| `DEV_DEBUG_RESC`, `DEV_RUN_RESC` | `PLATFORM_PATH`, `MODEL_PATH`, `FIRMWARE_PATH`, `SESSION_SCRIPT_PATH` | `<cpu>/<platform file>`, `<run>/ip/libVtop.so`, `<run>/firmware/firmware.elf`, `<cpu>/session.py` |
| `DEV_SESSION_DEBUG_PY` | `OUTPUT_DIRECTORY`, `SOCKET_PATH`, `RUN_ID`, `SNAPSHOT_ID`, `SESSION_NONCE`, `PLAN_DIGEST`, `INPUT_SEMANTIC_DIGEST`, `INSTALLATION_DIGEST`, `FIRMWARE_DIGEST`, `MODEL_DIGEST`, `WATCHDOG_MILLISECONDS`, `MMIO_POLICY` | `<cpu>`, `<sock>/gdb.sock`, run ID, snapshot ID, 32-hex nonce, four `sha256:` digests + model digest, decimal `(leaseSeconds+30)*1000`, `refuse`/`allow` |
| `DEV_SESSION_RUN_PY` | `OUTPUT_DIRECTORY`, `RUN_ID`, `SNAPSHOT_ID`, `SESSION_NONCE`, `PLAN_DIGEST`, `INPUT_SEMANTIC_DIGEST`, `INSTALLATION_DIGEST`, `FIRMWARE_DIGEST`, `MODEL_DIGEST`, `WATCHDOG_MILLISECONDS`, `VIRTUAL_DURATION_SECONDS` | as above; watchdog `(wallTimeoutSeconds+30)*1000`; virtual duration = `virtualDurationNs / 1e9` formatted with exactly 9 fractional digits (e.g. `0.110000000`) |

Behavior of the session scripts (IronPython; structure of 024 `capture.py.in`: constants, `_publish` = `File.WriteAllText(tmp)` + `File.Move`, sorted compact JSON builders, `Stopwatch` watchdog):
- Constants: RAM reads only — `verdictWord 0x20000000`, `irqCount 0x20000004`, `mailboxResult 0x20000008`, `stage 0x2000000C`; `ReadDoubleWord` used only on these. The aperture bounds used by the RSP filter are written as decimal integers `1073741824` and `1073742080`.
- Debug script: `clr.AddReference("System")`, `("System.Net.Sockets")`, `("System.Net.Primitives")`; bind `UnixDomainSocketEndPoint("%%SOCKET_PATH%%")`, `File.SetUnixFileMode(path, UserRead|UserWrite)`, `Listen(1)`; start background accept thread; publish `ready.json`; start background stop-wait thread; return immediately (keeps the monitor thread free). Accept thread: first connection → TCP connect `127.0.0.1:3333`, start client→stub pump (through the RSP filter, §6.3) and stub→client pump, publish `attach.json` `attached`; when either side closes → close both, publish `detached`; later connections are closed at once and `rejected` incremented (re-published).
- Run script: publish `ready.json`; `monitor.Parse('emulation RunFor "%%VIRTUAL_DURATION_SECONDS%%"')`; read the four words; publish `observation.json` (`phase:"after-run"`); wait on the include thread for `stop.json`.
- Stop wait (both): every 10 ms compare `stop.json` (≤ 1 KiB) byte-exactly; on match the debug script reads the four words and publishes `observation.json` (`phase:"at-stop"`); then `monitor.Parse("quit")`. Watchdog expiry → `quit` without observation.

### 6.2 Markers (closed; validated by `DEV/session.py`)

| File | Exact fields | Max |
| --- | --- | --- |
| `ready.json` | `schemaVersion:"xverse.dx-ready/1.0"`, `runId`, `snapshotId`, `sessionNonce`, `planDigest`, `inputSemanticDigest`, `installationDigest`, `firmwareDigest`, `modelDigest`, `sessionKind`, `socket` (`"gdb.sock"` / `null`) | 4 KiB |
| `attach.json` | `schemaVersion:"xverse.dx-attach/1.0"`, `runId`, `sessionNonce`, `sequence` (int ≥ 1, strictly increasing), `state` (`attached`/`detached`), `rejected` (int ≥ 0), `refusedMmio` (int ≥ 0), `unsupported` (int ≥ 0) | 1 KiB |
| `observation.json` | `schemaVersion:"xverse.dx-observation/1.0"`, `runId`, `snapshotId`, `sessionNonce`, `firmwareDigest`, `modelDigest`, `phase` (`after-run`/`at-stop`), `words:{verdictWord, irqCount, mailboxResult, stage}` (u32) | 4 KiB |
| `stop.json` (owner) | `schemaVersion:"xverse.dx-stop/1.0"`, `runId`, `sessionNonce` | 1 KiB |

Wrong identity, unknown field, duplicate key, over-size or non-increasing `sequence` → intent `result-invalid` with reason `DX_READY_INVALID` (ready.json), `DX_ATTACH_INVALID` (attach.json) or `DX_OBSERVATION_INVALID` (observation.json). Markers present before launch → `cpu-start` refusal (§3).

**Session log (diagnostics).** Renode's own stdout/stderr are discarded by `FixedProcessInstallation` (limitation). The session script appends bounded diagnostic lines (phase reached, caught IronPython exceptions, forwarder accept/close events; no addresses read from the aperture, no secrets) to `<cpu>/session.log`, truncated at 64 KiB; after cleanup its SHA-256 is recorded in `dx-provenance.json` `sessionLogDigest` and the file is retained as an Argus artifact `dx-session-log.txt`, so `DX_READY_MISSING`/`startup-timeout` carry the last phase reached.

### 6.3 RSP filter (forwarder, layer 2 of the MMIO policy)
**Interpreter and source rule.** The forwarder and filter run inside Renode 1.17.0's embedded IronPython (`IronPython.dll` reports "IronPython 2.7.12 final 0", SHA-256 `cc1676903e84d585423a2933a72bdc0834a668c13f8554e16f22254b847d6881`; `Renode.deps.json` lists package `IronPython/2.7.8`), i.e. Python 2.7 semantics. `RSP_FILTER_SOURCE` is written in the subset whose semantics are identical in Python 2.7 and CPython 3.13: only `bytearray` objects for packet data (indexing yields `int` in both), `int` arithmetic with `//` (never `/`), explicit hexadecimal parsing by a digit table (never `int(bytes…)`/`str(bytearray)`), no `bytes`/`str` mixing, no f-strings, no `print`, no `nonlocal`, no integer literals with `_`; a lock object is passed in. TT-7 checks the rule statically (AST of the constant: no `Div`, no `JoinedStr`, no `bytes` literal, no name `bytes`/`print`).

Aperture `A = [1073741824, 1073742080)` (= `0x40000000`–`0x400000ff`). The filter runs on the client→stub byte stream for every session; with `MMIO_POLICY == "allow"` its memory rule is disabled but framing, single-writer and `k`/restart rules still apply.

**Single writer.** Every write to the client socket (relayed stub bytes, injected acks and replies) goes through one function holding one lock; the stub→client pump and the client→stub pump never write the client socket directly.

**Framing.** Outside a packet: `+` is relayed unless `swallow > 0` (then consumed, `swallow -= 1`); `-` immediately after an injected reply (i.e. while `pending_injected` is set) causes the forwarder to resend that injected reply to the client and is not relayed; any other `-` is relayed; `0x03` is relayed. A packet is `$`, payload, `#`, two hex digits. For parsing, `}` followed by byte `c` means `c ^ 0x20`. A packet longer than 16 384 bytes before `#` closes the client connection (→ `debugger-detached`).

**Memory packets (first payload byte `m`, `M`, `x`, `X`), memory rule active:**
1. Strict parse: `<addr>` and `<len>` are 1–16 lowercase-or-uppercase hexadecimal digits with no sign, prefix or whitespace, separated by exactly one `,`; for `M`/`X` the length field is followed by `:`. **Any packet starting with one of these letters that does not match this grammar is refused** (fail closed).
2. Normalization: `a = int(addr,16)`, `n = int(len,16)`. Refuse if `a ≥ 2³²`, `n ≥ 2³²` or `a + n > 2³²` (a 32-bit target would wrap).
3. Refuse if `n > 0` and `[a, a+n)` intersects `A`.
4. Otherwise relay unchanged.
Refuse = do not relay; via the single writer send `+` (unless no-ack mode) and `$E01#a6`; set `pending_injected = E01_REPLY` (module constant `E01_REPLY = bytearray(b"$E01#a6")` built once from ASCII codes in the common subset, i.e. `bytearray([36, 69, 48, 49, 35, 97, 54])`; likewise `EMPTY_REPLY` for `$#00` and `ACK = 43`) until the client's next `+` (or the next client packet); if no-ack mode is not active, `swallow += 1`; `refusedMmio += 1` and re-publish `attach.json`.

**No-ack mode.** After relaying a client `QStartNoAckMode`, the next stub packet with payload `OK` activates no-ack mode for the connection; afterwards no acks are injected or swallowed.

**Kill and restart packets.** `k` and any `vKill;…` packet are not relayed: the forwarder sends `+` (unless no-ack) and, for `vKill`, `$OK#9a`, then closes the client connection (→ `debugger-detached`; the session is stopped by the owner, never by the stub). `R…` and `vRun;…` (restart) are refused with `$E01#a6`. `D` (detach) is relayed; the stub's reply is relayed; the connection then closes normally (→ `debugger-detached`).

**Allow-list (deny by default).** Relayed unchanged: `!` (extended mode; GDB sends it on `target extended-remote` and ignores the reply), `?`, `g`, `G`, `p…`, `P…`, `c…`, `C…`, `s…`, `S…`, `H…`, `T…`, `Z0…Z4`/`z0…z4`, `vCont?`, `vCont;…`, `vMustReplyEmpty`, `qSupported…`, `qAttached…`, `qC`, `qfThreadInfo`, `qsThreadInfo`, `qThreadExtraInfo,…`, `qOffsets`, `qSymbol…`, `qTStatus`, `qXfer:features:read:…`, `qXfer:threads:read:…`, `qXfer:memory-map:read:…`, `qRcmd,…` (monitor commands), `QStartNoAckMode`, `D…` (below), memory packets (above). Every other packet — e.g. `qCRC:` (`compare-sections`), `qSearch:memory:` (`find`, evaluated on the target outside layer 1), `vFile:`, `vAttach;`, `QPassSignals:`, `qGetTLSAddr:`, and any future family — is **not relayed** and answered `$#00` (the RSP "unsupported" empty reply), handled like an injected reply for acks/NAK; counted in `attach.json` `unsupported` (informational). The allow-list covers the packets GDB 15.2 and Cortex-Debug 1.12.1 sent in P5/P8; NS-02 and DX-AC07 confirm it on live sessions (a needed packet missing from the list is a defect fixed by a reviewed amendment, not by relaying unknown packets). Monitor commands can still read MMIO (e.g. `monitor sysbus ReadDoubleWord 0x40000010`); that is a typed developer action, stated in the limitations.

**Differential note (Renode 1.17 stub, source-inspected at DX-T006):** the forwarder grammar is a subset of what the stub accepts; any input the stub would accept but the forwarder does not is refused, never relayed. DX-T006 records the stub's address/length parsing (file and function in Renode 1.17 sources) in `sources.md` and MM-08 asserts the subset property on a corpus of edge inputs.

## 7. Lifecycle and stop

### 7.1 Triggers (owner loop every ≤ 50 ms after `cpu-ready`; first applicable wins via the reused `TerminalIntent`)

| Precedence | Trigger | Kind | Intent |
| --- | --- | --- | --- |
| 1 | Signed `command.json` `cancel` / `stop` (reused `ControlReader`) | both | `user-cancel` / `user-stop` |
| 2 | `OwnedChild.observe() == "exited"` before any intent | both | `unexpected-exit` |
| 3 | Invalid marker | both | `result-invalid` |
| 4 | Valid `observation.json` | run | `run-completed` |
| 5 | `ready` + `wallTimeoutSeconds` elapsed without observation | run | `wall-timeout` |
| 6 | `attach.json` `detached` | debug | `debugger-detached` |
| 7 | No `attached` by `ready` + `attachTimeoutSeconds` | debug | `attach-timeout` |
| 8 | `ready` + `leaseSeconds` elapsed | debug | `lease-expired` |
| — | Not ready by backend-task entry + 10 s | both | `startup-timeout` (startup path) |
| — | SDK run timer (`MPX-RUN-DEADLINE`) before an owner intent | both | `sdk-timeout` |
| — | `OwnedChild.stop` returned `unknown`, or socket witness failed | both | `ownership-unknown` (set at cleanup) |

### 7.2 Stop reason → Studio state and reason codes

| stopReason | Studio state (cleanup `released`) | reasonCodes added |
| --- | --- | --- |
| `run-completed` | `stopped` | — |
| `user-stop` | `stopped` | — |
| `user-cancel` | `stopped` | `DX_CANCELLED` |
| `debugger-detached` | `stopped` | `DX_DEBUGGER_DETACHED` |
| `attach-timeout` | `stopped` | `DX_ATTACH_TIMEOUT` |
| `lease-expired` | `stopped` | `DX_LEASE_EXPIRED` |
| `wall-timeout` | `failed` | `DX_WALL_TIMEOUT` |
| `startup-timeout` | `failed` | `DX_STARTUP_TIMEOUT` (+`DX_READY_MISSING` if no marker) |
| `unexpected-exit` | `failed` | `DX_PROCESS_EXITED_UNEXPECTEDLY` (+`DX_READY_MISSING` before ready) |
| `result-invalid` | `failed` | `DX_READY_INVALID`, `DX_ATTACH_INVALID` or `DX_OBSERVATION_INVALID` (by marker) |
| `startup-failed` | `failed` | `DX_STALE_MARKER` (marker present before launch) or `DX_STARTUP_REFUSED` (any other `cpu-prepare`/`cpu-start` refusal; the `RTL_DEV_*` code is kept in the run record's error) |
| `sdk-timeout` | `failed` | `DX_SDK_RUNTIME_LIMIT` |
| `ownership-unknown` | `failed` | `DX_CLEANUP_UNKNOWN` (+`DX_SOCKET_STILL_ACCEPTING` if the witness failed) |

Any reason with cleanup `failed` → state `failed` + `DX_CLEANUP_FAILED`; cleanup `unknown` → `ownership-unknown`. Informational codes, no state effect: `DX_OBSERVATION_MISSING` (terminal without observation), `DX_CONNECTION_REJECTED` (`rejected > 0`), `DX_MMIO_READ_REFUSED` (`refusedMmio > 0`); `DX_EVIDENCE_INVALID` is added by the projection when retained evidence fails integrity.

### 7.3 Cleanup
Shared 5 s budget from intent: write `stop.json`; poll `observe()` every 10 ms for ≤ min(1 s, remaining); `OwnedChild.stop(deadline)`; on `released` run the socket witness (§5) with the remaining budget, remove the socket directory, reverse staging cleanup, finalize evidence; on `unknown` fence and keep directories. Backend shutdown selects `user-cancel` for an active session. A launcher crash kills the outer bwrap via `--die-with-parent`; the next launch uses a new runtime root, so the crashed launch's `attempted` entry never fences it (the Studio run record of that session becomes a stranded `unknown` run, `runtime-roots.md` §7).

## 8. Pause and MMIO qualification (DX-AC09, DX-AC10)
Clocking model: the reference platform declares the co-simulated IP with `frequency: 1000000` and `limitBuffer: 10` (`platform.repl`); P4 showed debugger bus transactions advance it; whether idle virtual time also advances it is measured by PA-05. Probe firmware (sample workspace, `XVERSE_DX_PROBE=1`): calls `dx_probe_before_start()` immediately before the first `START` write; after it calls `dx_probe_after_start()`, counts `STATUS` polls until `DONE` and stores the count `P` in `mailbox.result` at final success; for the IRQ phase it masks interrupts (`cpsid i`), writes `START|IRQ_ENABLE`, polls `STATUS` until `DONE` (the IP's IRQ is then asserted and pending in the NVIC but not taken), calls `dx_probe_irq_pending()`, then unmasks (`cpsie i`) so `IP_IRQHandler` runs once; final `verdictWord` `0x600d600d` when all internal checks pass (irq count 1, stage 8). All PA cases compare against the unhalted baselines of the same ELF.

Harness `tests/integration/test_dx_pause_native.py` (GDB 15.2 `-nx --batch` over the session socket, generated memory regions applied first). Mode `breakpointHalt` is qualified by PA-01…PA-03, `instructionStep` by PA-06, `pendingIrqHalt` by PA-07, `stepWithPendingIrq` by PA-08; PA-09 tests the instruction-atomic MMIO assumption underlying all modes. DX-AC09 PASS requires PA-01…PA-03, PA-09 and a recorded classification for PA-05…PA-08.

| ID | Session | Debugger actions | Asserts |
| --- | --- | --- | --- |
| PA-01 | two `kind=run` | none | `P_base1 == P_base2` (else record UNSUPPORTED and stop PA-02/03) |
| PA-02 | `kind=debug`, policy `refuse` | `break dx_probe_after_start`, `monitor start`, `continue`, `shell sleep 2`, `delete`, `continue` to end, read mailbox | `P_halt == P_base1` |
| PA-03 | same session as PA-02 | additionally `break dx_probe_irq_armed`, `shell sleep 2` before the final continue | `irqCount == 1`, `stage == 8`, `verdictWord == 0x600d600d` |
| PA-04 | `kind=debug`, `--allow-mmio-debugger-reads` | at the first stop `mem 0x40000000 0x40000100 rw` then `x/1wx 0x40000010` ×3 | `P_read < P_base1` |
| PA-06 (instruction step across MMIO) | `kind=debug`, policy `refuse` | `break dx_probe_before_start`, `monitor start`, `continue`; then `stepi` repeated until the PC has passed the `START` store and at least one `STATUS` load (the harness disassembles `main` to find both instructions; ≤ 64 steps), `shell sleep 1` between steps; `delete`, `continue` to end | `P_step == P_base1`, `irqCount 1`, `stage 8`, `verdictWord 0x600d600d` → mode `instructionStep` qualified; any difference → `unsupported`, recorded with `P_step` |
| PA-07 (halt with pending IRQ) | `kind=debug`, policy `refuse` | `break dx_probe_irq_pending`, continue, `shell sleep 2`, read `NVIC ISPR0` through a region-allowed debug read only if the developer region list includes it (the harness adds `mem 0xe000e200 0xe000e204 ro` for this case), `break IP_IRQHandler`, `continue` | ISPR0 bit 0 set at the halt (IRQ pending, not taken); `IP_IRQHandler` hit exactly once after `continue`; final `P_pend == P_base1`, `irqCount 1`, `stage 8`, `verdictWord 0x600d600d` → mode `pendingIrqHalt` qualified; otherwise `unsupported` |
| PA-08 (step with an enabled pending IRQ) | `kind=debug`, policy `refuse`, probe ELF | `break dx_probe_irq_armed` (interrupts enabled, `START|IP_IRQ_ENABLE` written, before `DONE`); `monitor start`, `continue`; `break IP_IRQHandler`; then `stepi` repeated (≤ 400, `shell sleep 0.2` between) until the PC enters `IP_IRQHandler` or 400 steps; then `next` until back in `main`, `delete`, `continue` to end | `IP_IRQHandler` entered exactly once (by stepping or at the breakpoint), never twice; final `irqCount 1`, `stage 8`, `verdictWord 0x600d600d`, `P_irqstep == P_base1` → mode `stepWithPendingIrq` qualified; otherwise `unsupported` with the observed values |
| PA-09 (no partial APB transfer is observable) | `kind=debug`, policy `refuse`, probe ELF | `break dx_probe_before_id_read` (immediately before the `ldr` of `REG_ID`); `stepi` once; `info registers` (destination register from disassembly), `shell sleep 2`; then `stepi` once over the following `START` store (located by disassembly), `shell sleep 2`, `continue` to end | after the single `ldr` step the destination register already holds `0x58565254` (the load completed within the instruction); after the halt following the store, the run completes with `P == P_base1`, `irqCount 1`, `stage 8`, `verdictWord 0x600d600d`. Design assumption under test: Renode performs each MMIO access to the co-simulated IP synchronously within the executing instruction and GDB halts only between instructions, so a halt can never fall inside an APB transfer. A failure records the assumption as violated and all modes become `unsupported`. |
| PA-05 | two `kind=run` sessions of the probe-delay ELF (`firmware-probe-delay`: identical to the probe build plus a CPU-only delay loop of `XVERSE_DX_PROBE_DELAY=20000` iterations between `START` and the first `STATUS` poll) and the probe ELF | none | records `P_delay` vs `P_base1`; classification recorded in evidence: `time-driven` if `P_delay < P_base1` (RTL advances with virtual time; then PA-02 shows the halt stops virtual time), `transaction-driven` if equal (RTL advances only on bus transactions; then PA-02 shows only that the halt issued no transactions, and the pause limitation text says so). Either outcome is recorded; neither fails the case. |

Harness `tests/integration/test_dx_mmio_native.py` (GDB/MI `--interpreter=mi2 -nx`, debug sessions halted at `dx_probe_after_start`):

| ID | Setup | MI stimulus (simulates watch / hover / expand) | Expected |
| --- | --- | --- | --- |
| MM-01 | generated regions, policy `refuse` | `-data-evaluate-expression "*(unsigned*)0x40000010"` | `^error` "Cannot access memory at address 0x40000010"; `refusedMmio == 0`; final `P == P_base1` |
| MM-02 | generated regions | `-data-read-memory-bytes 0x40000000 16` | `^error`; `P == P_base1` |
| MM-03 | generated regions | `-var-create v * "*(unsigned(*)[7])0x40000000"` then `-var-list-children --all-values v` (expansion of the seven reference registers; needs no debug type) | errors for every child value; `P == P_base1` |
| MM-04 | `mem auto` (regions disabled), policy `refuse` | MM-01..MM-03 stimuli | `^error` replies from the forwarder (`E01`); `refusedMmio ≥ 3`; `P == P_base1`; projection `debug.refusedMmioReads ≥ 3` |
| MM-05 | `mem auto`, policy `refuse` | `-data-read-memory-bytes 0x3ffffffc 8` (straddles the aperture) and `0x20000000 16` | first refused, second succeeds |
| MM-06 | unit test of the filter with packets split at every byte boundary, escaped `}` bytes, no-ack mode, `X` binary payloads | — | identical decisions to the unsplit stream |
| MM-07 | unit test: malformed memory packets (`m40000010`, `m4000,`, `m 40000010,4`, `m+4,4`, `m40000010,4,`, 17-digit address), `m100000000,4`, `mfffffffc,8` (wraps), `M40000010,4:00000000`, `X40000000,0:` (length 0), `k`, `vKill;1`, `R00`, client `-` after an injected reply | — | each refused / relayed / resent exactly per §6.3; `k`/`vKill` close the connection; NAK resends `$E01#a6` |
| MM-08 | differential corpus (≥ 200 generated edge inputs) | — | every input the forwarder relays is accepted by the Renode 1.17 stub parser as recorded at DX-T006, and resolves to an address range the forwarder computed |
| MM-09 | unit test: `qCRC:40000000,100`, `qSearch:memory:40000000;100;00`, `vFile:open:…`, `Qfoo`, `j` | — | none relayed; each answered `$#00`; `unsupported` incremented; a following `g` still relayed |
| MM-10 (native) | the MM-06…MM-09 corpora (incl. the ≥ 200 MM-08 inputs) executed by `RSP_FILTER_SOURCE` **inside the pinned Renode's IronPython** (harness `.resc` loads the constant from a file the test writes, feeds each input through the filter with a recording lock, writes the decisions as JSON lines under `<cpu>`) | — | decisions byte-identical to the CPython run of MM-06…MM-09 |

## 9. Native and static tests (DX-T006)

| File | Cases |
| --- | --- |
| `tests/integration/test_dx_session_native.py` | NS-01 debug session ready; exactly three processes (`bwrap`, `bwrap`, `renode`) with the v1.1 argv (incl. both `--tmpfs`). NS-02 attach, `break main`, `monitor start`, `continue` → stop at `main`; before `continue` mailbox words are 0. NS-03 detach → `stopped`, `debugger-detached`, `released`, no descendant, socket dir removed. NS-04 `attachTimeoutSeconds=10` → `attach-timeout`. NS-05 `leaseSeconds=60`, idle client → `lease-expired`. NS-06 Studio stop while attached → `user-stop`. NS-07 cancel before ready → `user-cancel`, no child. NS-08 GDB SIGKILLed → `debugger-detached`. NS-09 `kind=run` sample v1 → `run-completed`, observation `{0x600d600d,1,0x23456789,8}`; the test's child-subreaper process accounting records no `cmake`, `make`, `verilator` or compiler process between NS-09 and NS-14. NS-10 a debug session with `leaseSeconds=60` stays alive until `lease-expired` although the backend-task thread's other activity (startup) returned within 10 s; the launching thread is alive throughout (invariant §3). NS-11 cooperative stop via marker without SIGTERM (records outcome). NS-12 test SIGKILLs the outer bwrap → renode gone ≤ 2 s, `unexpected-exit`. NS-13 forced SIGTERM path with the socket bound: from a background thread the test sends `monitor python "import time; time.sleep(30)"` through its GDB connection (occupying Renode's monitor thread, so the stop-wait thread's `quit` cannot complete within 1 s), then issues a Studio stop → SIGTERM path, `released`, socket witness passes within the 5 s budget (no product test hook). NS-14 `kind=run` sample v2 → same observation as NS-09, distinct firmware digest, same HDK identity. NS-15 `kind=run` v1 with `irq.connected=false` → `{0xbad00008,0,1,6}`. NS-17 the DX launcher (started by the test as a subprocess with `--dx-*` and `--local-client`) is SIGKILLed while a debug session is ready → renode gone ≤ 2 s (test is child subreaper; process scan), no signal sent by Studio code; the killed session's Studio run record becomes `unknown`/cleanup `unknown` at the next start (stranded); relaunch → a new runtime root is created and a new `debug` session **in the same workspace key** starts (socket directory reclaimed, §5) through HTTP (preflight + `POST /api/v1/runs`); `GET /api/v1/dx/status` `strandedRuns 1`. (The CLI's handling of the orphaned handle is CL-09.) NS-18 SIGHUP to the DX launcher during a ready debug session → session ends `user-cancel`, cleanup `released`, run record terminal before the launcher exits, no strand. NS-19 IDE crash with surviving GDB: the test's GDB client process stays connected after its parent is killed → session continues until a Studio stop command (`POST /api/v1/runs/{id}/commands`, `user-stop`) or the lease; never `unexpected-exit`. NS-20 two SIGINTs to the DX launcher 0.2 s apart during a ready debug session (uvicorn force exit) → `dx_close` closes the session (`user-cancel`, `released`) before the root lock is released; after relaunch the run record is terminal (not `unknown`). NS-22 F5 latency: 10 consecutive `debug` starts (HTTP: inputs PUT, preflight, start, poll) → median time to `ready` ≤ 8 s; recorded with the host identity. NS-23 relaunch attempted while `dx_close` is still running after a double SIGINT (test delays the session's cleanup by a monitor-thread sleep): the new launcher is refused "This data root is owned by another running Studio launcher." until `dx_close` finished; then it starts and the run record is terminal. NS-24 SIGHUP from a real pseudo-terminal: the launcher runs on a pty that the test closes (hang-up, stderr returns `EIO`) during a ready session → session `user-cancel`, `released`, credential file removed, run record terminal after relaunch. NS-21 shutdown with an open browser event stream: SIGTERM → the launcher exits within 10 s (graceful timeout) + cleanup, session `released`. NS-16 (closes E-20) the probe ELF, whose initialized `.data` has LMA≠VMA, reaches `verdictWord 0x600d600d` in a `kind=run` session. |
| `tests/integration/test_dx_isolation_native.py` | IS-01 host `/proc/net/tcp`/`tcp6` show no LISTEN inode owned by sandbox processes; connects to `127.0.0.1:3333` and `[::1]:3333` refused. IS-02 a test listener on host `127.0.0.1:3333` does not affect startup and receives nothing. IS-03 socket 0600, dir 0700, owner euid. IS-04 second GDB connection closed, `rejected == 1`. IS-05 108-byte socket path → `RTL_DEV_SOCKET_PATH_TOO_LONG` at preflight. IS-06 existing key dir → `RTL_DEV_SESSION_PATH_BUSY`. IS-07 launcher `XDG_RUNTIME_DIR` mode 0755 → socket base falls back to `/tmp/xverse-dx-<uid>` (published in status); with that fallback made unusable too (pre-created 0755 by the test) → `RTL_DEV_RUNTIME_DIR_UNAVAILABLE`. IS-08 bwrap digest changed → `RTL_DEV_INSTALLATION_CHANGED`. IS-09 formal run with DX enrolled: formal native inspection (no `socket:` fd, no listener) passes unchanged. IS-10 for every non-loopback IPv4/IPv6 address of the host (`socket.getaddrinfo(socket.gethostname())` plus `ip -o addr` parsed), connect to port 3333 refused. IS-11 from inside the sandbox (Renode monitor `python` command sent through the test's GDB connection), connecting to a host socket created by the test under `$XDG_RUNTIME_DIR` fails (tmpfs hides it). IS-12 stale key directory left by a SIGKILLed launcher (owner.lock free, stale `gdb.sock`) → reclaimed, new session ready; key directory whose lock is held by a live test process → `RTL_DEV_SESSION_PATH_BUSY`; key directory containing an extra file → `RTL_DEV_SESSION_PATH_UNSAFE`. IS-13 launcher without `XDG_RUNTIME_DIR` → `socketBase` `/tmp/xverse-dx-<uid>`, debug session ready, socket path published equals the path GDB attaches to. |
| `tests/integration/test_dx_pause_native.py` | PA-01..PA-09 (§8). |
| `tests/integration/test_dx_mmio_native.py` | MM-01..MM-05, MM-10 (§8). |
| `tests/contract/test_dx_session_templates.py` | TT-1 no integer `Constant` in `[0x40000000, 0x400000ff]` in the AST of any module under `DEV/` (strings excluded); TT-2 in the template constants every `ReadDoubleWord(` argument is one of the four RAM addresses; TT-3 each template's token set equals §6.1; TT-4 the session scripts contain no `import os`, `subprocess`, `System.Diagnostics.Process`; TT-5 `DEV_DEBUG_RESC` contains `machine StartGdbServer 3333 false` once, `DEV_RUN_RESC` none; TT-6 no module under `SDX/` contains the substring `ReadDoubleWord` outside `session_templates.py`; TT-7 common-subset rule of §6.3; MM-06…MM-09 filter unit tests. The filter is the constant `RSP_FILTER_SOURCE` in `session_templates.py`: plain Python that uses only `int`, `bytes`/`bytearray` indexing and a lock object passed in (no .NET or IronPython-specific calls), concatenated verbatim into `DEV_SESSION_DEBUG_PY`; tests `exec` the same constant under CPython. |
| `tests/integration/test_dx_evidence.py` | EV-01 dev source finalized with `dx-observation.json` and `dx-provenance.json`. EV-02 projection after restart without `--dx-*` and with Renode/HDK renamed: same identities, `integrity: valid`. EV-03 tampered observation → `integrity-invalid`. EV-04 `GET …/hardware-result` on a dev run → 404. EV-05 SSE disconnect + resync → same run, no new record. EV-06 after a relaunch (new runtime root), a run of the previous launch still projects from its own root with `integrity valid`. |

## 10. Module interfaces (DX-T006 unless stated)

### 10.0 `DEV/adapter.py::RenodeVerilatorDevProvider` (installed binding; DX-T004, completed by DX-T006)
Mirrors the formal `RenodeVerilatorProvider` and `RenodeVerilatorInputs` (Studio `providers/renode_verilator/{adapter,preparation}.py` at `d2f11311`) with these substitutions; every attribute is required by Studio's `validate_installed_binding` or run service unless marked optional.

| Attribute / method | Dev definition |
| --- | --- |
| `provider_id`, `provider_version`, `controls`, `reruns_enabled`, `shutdown_timeout_seconds` | `"renode.verilator.dev"`, `"0.1.0"`, `("stop","cancel")`, `False`, `15` |
| `installation` | dict = `HdkEnrollment.installation_record()`: `{schemaVersion "xverse.rtl-dev-installation-record/1.0", providerId, installationDigest, implementationDigest, hdkManifestDigest, hdkId, hdkVersion, runtimeRootName, launcherInstanceId, policyDigest, hdkTrustBytesDigest}` (≤ 4 KiB; frozen into run records, not into the descriptor) |
| `inputs` | `RenodeVerilatorDevInputs(enrollment, policy)` in `DEV/preparation.py`: `provider_id`, `implementation_digest`, `installation_digest`, `prepare_effective_configuration(submission, inspection)` (calls `map_dev_sources`, returns `EffectiveConfiguration(submission.documents, C(private configuration))`), `lifecycle_phases(configuration, prepared)` (the nine phases of §3 with `providerId` dev and the policy budget), `validate_runtime(configuration, prepared)` (`verify_current()`); `DevRuntimeRouter(inputs)` dispatches per run (§10.1) |
| `descriptor()` | §2 (constant for the launcher lifetime) |
| `admitted_configuration(documents, compiled)` / `configuration(documents, compiled)` | `{providerId, contractRef, physicalEffects:false, effectiveConfiguration:<private config, dev-xdl.md §5>, effectiveConfigurationDigest, installationDigest, implementationDigest, firmwareAdmissionId, sessionKind}` / same or `None` on refusal |
| `readiness(documents, compiled, provider_id, provider, active_count)` | returns `(checks, diagnostics, configuration or None, limits)`; check keys and statuses exactly as the formal adapter (`backend`, `model`, `capabilities`, `provider`, `artifacts`, `resources`, `ownership`, `target`, `authority`, `clocks`) with dev facts: `capabilities.facts {sessionKind, irqConnected}`; `provider.facts {installationDigest, implementationDigest, hdkManifestDigest, runtimeRootName}`; `artifacts.facts {firmwareAdmissionId, firmwareSha256, hdkManifestDigest}`; `resources` blocked by `RTL_DEV_OWNER_BUSY` (active dev session) or `RTL_DEV_RUN_ROOT_FULL`, facts `{claims {used, remaining, maximum:128}, activeRuns}`; `ownership` = `available` / `blocked` (fence reason) / `unknown` (`not-installed`, before DX-T006), facts `{ownerState}`; `clocks.facts {ipHz:1000000, sourceMapping:"none"}`. Every blocking check also yields a `diagnostics` entry `{code, severity:"error", reason, message, remediation}` whose `code` is the dev code (this is what Studio returns in the preflight body and in `ADMISSION_REJECTED`; `cli.md` §3.2). Never calls an SDK recovery method. |
| `admit_dispatch(root)` / `host_permit(admission, *, runtime_binding_digest, now, deadline)` | as formal: re-reads `<root>/request.json`, re-maps sources, re-verifies the firmware store copy and installation; permit `HostExecutionPermit` with validity `budget + 60` s (`design.md` §7.7) |
| `prepare_backend_task(root)` | `admit_dispatch` then `DevOwner.prepare_task(root, admission)` (§10.1); before DX-T006: `Problem("RTL_DEV_INSTALLATION_UNAVAILABLE", …, 409)`. Studio records any `Problem` here only as run reason `PROVIDER_TASK_PREPARATION_FAILED` (cleanup `complete`); the binding therefore also stores the dev code in `dispatch_refusals[run_id]` (in memory, ≤ 256 entries) and the projection reports it in `reasonCodes` (`evidence-dev.md` §4) |
| `run_metadata(config)` | `{"inputSurface": None, "dxRuntimeRootName": <name>, "dxOwnerGeneration": <launcherInstanceId, 32 hex; available from enrollment, so already in DX-T004>, "dxSessionKind": <kind>, "dxFirmwareAdmissionId": <id>}` (keys read by `evidence-dev.md` §1/§4) |
| `close_backend_owner()` | `DevOwner.close()` |
| `attach_store(store)` (DX-specific, called by `install_dx`) | keeps a read-only reference used to count stranded runs for `GET /api/v1/dx/status` (`store.all("run")`, state `unknown`, any provider) |
| `dx_session_state(run_id)` | `LiveSessionState` or `None` |
| `platform_evidence_binding` | not provided (generic surfaces only) |

### 10.1 `DEV/owner.py` and `DEV/roots.py`
| Item | Signature / state | Raises / codes |
| --- | --- | --- |
| `roots.create_runtime_root(data_root: Path, launcher_instance_id: str, identity: dict) -> RuntimeRoot` | creates `<RR>` per `runtime-roots.md` §2, writes `root.json`, opens and `flock`s `owner.lock`; `RuntimeRoot(name, path, lock_fd)` | `InstallationError("RTL_DEV_RUNTIME_ROOT_UNAVAILABLE", reason)` |
| `roots.inventory(data_root, keep, store_ro) -> list[RootEntry]` / `roots.prune(data_root, plan, fingerprint) -> dict` | prune mode (`runtime-roots.md` §5) | exit codes there |
| `DevClaimLedger(data_root: Path, path: Path)` | `entries: dict[str, str]`; `count() -> int`; `set(run_id, status)`; `discard(run_id)`; file schema `{"schemaVersion":"xverse.rtl-dev-owner-claims/1.0","providerId":"renode.verilator.dev","claims":[{runId,status}]}` (same rules as the formal ledger; one per root) | `InstallationError("RTL_DEV_OWNER_RECOVERY_REQUIRED", "OWNER_RECORD_INVALID"|"OWNER_RECORD_WRITE_FAILED")` |
| `DevRuntimeRouter(inputs)` | `provider_id = "renode.verilator.dev"`, `implementation_digest`, `installation_digest` (property), `contexts: dict[run_id, DevRun]`, `prepare_effective_configuration`, `lifecycle_phases`, `validate_runtime`, `dispatch`, `cleanup`, `observe_runtime` — same contract as the formal `RuntimeRouter` | `ExecutionInputError("RTL_DEV_ORIGINAL_CONTEXT_UNAVAILABLE")` |
| `DevOwner(provider, root: RuntimeRoot)` | `owner_generation` (= `launcherInstanceId`); `runtime_root`, `service_root`, `staging_root`; `state: "available"|"fenced"` (fences latch within the launch); `assert_available()`; `claims_used() -> int`; `capacity() -> {"runtimeRootName","used","remaining","maximum":128}`; `record_attempt(run_id)`; `release_run(run, *, released, claimed)`; `prepare_task(root: Path, admission) -> BackendTask`; `live_state(run_id) -> LiveSessionState | None`; `close() -> bool` (idempotent; cancels an active session as `user-cancel` and waits ≤ its cleanup budget) | `Problem(code, msg, 409)` with `RTL_DEV_OWNER_BUSY`, `RTL_DEV_RUN_ROOT_FULL`, `RTL_DEV_OWNER_RECOVERY_REQUIRED`, `RTL_DEV_SOURCE_CHANGED` |

### 10.2 `DEV/session.py`
| Item | Signature |
| --- | --- |
| `LiveSessionState` (frozen dataclass) | `run_id: str, owner_generation: str, session_kind: "run"|"debug", readiness: "pending"|"ready"|"failed", attach_state: "not-started"|"listening"|"attached"|"detached", rejected: int, refused_mmio: int, socket_path: str|None, workspace_key: str|None, lease_remaining_seconds: int|None, stop_reason: str|None, cleanup: "not_started"|"released"|"failed"|"unknown", reason_codes: tuple[str, ...]` |
| `DevRun(*, provider, admission, runtime_root: Path, staging_root: Path, intent: TerminalIntent)` | `installation_digest() -> str`; `validate_runtime(configuration, prepared)`; `dispatch(phase, configuration, context) -> PhaseReceipt`; `cleanup(phase, configuration, context)`; `observe_runtime(configuration, context)`; `live() -> LiveSessionState`; `facts() -> dict` (provenance inputs) |
| `DevStudioReport(run_root, request, secret, task)` | Same behavior as the formal `StudioReport` (state.json + hash-chained `evidence.jsonl`) with event `source = {"providerId": "renode.verilator.dev", "version": "0.1.0"}`; own class, not a subclass |
| `DevRunDriver(owner, run, service, run_root)` | `execute(task_id) -> int` (0 iff final state `stopped`); `poll_control()`; `request_stop(deadline)`; structure of the formal `RunDriver` (supervisor thread, synchronous public start, single observation loop, settle) |
| `classify_dev(intent_reason, failure_code, facts) -> (stop_reason, reason_codes, cleanup, state)` | §7.2 |
| `dev_code(error) -> str` | §10.5 |

### 10.3 `DEV/sandbox.py`
`build_argv(bwrap: Path, renode: Path, cpu: Path, runtime_dir: Path | None, socket_dir: Path | None) -> tuple[str, ...]`; `runtime_directory_status() -> "valid"|"missing"|"unsafe"`; `socket_path_fits(runtime_dir, workspace_key) -> bool`; `prepare_socket_directory(runtime_dir, workspace_key) -> Path` (raises `RunFailure` with `RTL_DEV_*` codes of §5); `wait_socket_refuses(path, deadline) -> bool`; `remove_socket_directory(path) -> None`.

### 10.4 `DEV/evidence.py` (DX-T004 creates `project_session`/`read_retained`; DX-T006 adds the writer)
`DevEvidenceWriter(data_root, runtime_root, *, run_id, snapshot_id, plan_digest, input_semantic_digest)` with `open(plan)`, `attach_observed(state, sequence, rejected, refused_mmio, elapsed_ns)`, `stop_observed(stop_reason, elapsed_ns)`, `retain(observation: bytes | None, provenance: bytes)`, `finalize(cleanup, reason_codes)`; `read_retained(data_root, run) -> RetainedDevEvidence | None`; `project_session(run, snapshot, admission, live: LiveSessionState | None, retained: RetainedDevEvidence | None) -> dict`. The binding exposes `dx_session_state(run_id) -> LiveSessionState | None` (returns `None` until DX-T006 installs the owner), which `SDX/api.py` passes as `live`.

### 10.5 Code mapping
`dev_code(error)`: `RTL_INSTALLATION_CHANGED→RTL_DEV_INSTALLATION_CHANGED`, `RTL_INSTALLATION_UNAVAILABLE→RTL_DEV_INSTALLATION_UNAVAILABLE`, `RTL_ARTIFACT_UNAVAILABLE→RTL_DEV_STAGING_UNAVAILABLE`, `RTL_SOURCE_CHANGED→RTL_DEV_SOURCE_CHANGED`, `RTL_ARTIFACT_MISMATCH→RTL_DEV_SOURCE_CHANGED`, other → `RTL_DEV_INSTALLATION_UNAVAILABLE`. SDK codes: `MPX-RUN-LIMIT→RTL_DEV_RUN_ROOT_FULL`; `MPX-ACTIVE-RUN-CONFLICT`, `MPX-START-CONFLICT→RTL_DEV_OWNER_BUSY`; `MPX-ORIGINAL-OWNERSHIP-UNAVAILABLE→RTL_DEV_OWNER_RECOVERY_REQUIRED` (cannot occur with a per-launch root; fences); `MRX-CURRENT-INSTALLATION-MISMATCH`, `MPX-RUNTIME-ROOT-CHANGED→RTL_DEV_OWNER_RECOVERY_REQUIRED`; `MPX-INSTALLATION-MISMATCH→RTL_DEV_INSTALLATION_CHANGED`; `MPX-PREPARATION-STALE`, `MPX-PERMIT-TIME→RTL_DEV_SOURCE_CHANGED`; `MPX-RUN-DEADLINE→sdk-timeout`; `MPX-RUNTIME-EXITED→unexpected-exit`; `MPX-RUNTIME-UNKNOWN→ownership-unknown`;  any other `MPX-*`/`MRX-*` → `RTL_DEV_INSTALLATION_UNAVAILABLE`.

### 10.6 Maintenance mode
`SDX/launcher.py` `--dx-prune-runtime-roots` calls `roots.inventory`/`roots.prune` (Studio stopped). No route, no Studio record. There is no retirement module.
