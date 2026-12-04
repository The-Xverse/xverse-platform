# Dispositions — EGM cycle 1, confirmation round (round 5) → successor 5 (final; implementation follows)

**Reports:** retained unedited at `egm/reviews/cycle-1/round-5/{comprehension,design_critic,implementation_readiness}.md`. Findings per report (Blocker/Major/Nit): comprehension 0/4/4, design critic 1/6/11, implementation readiness 1/5/12.

**Closing rule:** under the rule recorded in `egm/review-status.md`, no further review round follows. Every Blocker and Major below is repaired, and most Nits are too. All orchestrator decisions are applied.

**Facts re-verified read-only for this successor:**
- **Branch heads:** platform `feature/024` is at `67ae3c52b` (RV-T005 successor r1, A-002 successor 1 still **proposed**, A-003, A-004). Bundles `m2r1-none` and `m2r1-vcd` keep the `m0-final` `.repl` digests. The Studio branch head is still `ed193be7`.
- **Studio internals:**
  - `PLATFORM_REVISION` is in `xverse_studio/xdl/__init__.py`.
  - The lifespan calls `runs.shutdown()` last.
  - `_terminal_after_exit` requires matching `ownerDigest`, `pid` and `createTime`.
  - The CSP is `script-src 'self'`, and every response carries `Referrer-Policy: no-referrer`.
  - The preflight route is `/api/v1/projects/{projectId}/preflights` with `Selection{revision, providerId, refs}`.
  - The Problem body is `{code, message, requestId, retryable, …details}`.
  - The store is `Store(root)` with `.tx()`, `.get()` and `.put()`.
- **uvicorn 0.41.0:** after serving, `capture_signals` re-raises the captured signal inside `uvicorn.run`.

## Blockers

| ID | Change |
| --- | --- |
| D-01 / I-01 | The developer lane takes the DX-owned `--dx-renode-root`. The DX parser consumes it and never forwards it. The formal flags are forwarded to Studio only as the complete trio, and Studio enforces "all or none".<br>Updated in: `design.md` §1 "Formal flags", §2.1, §4.1, §7.2 (option table, rules 1–6), §7.12; `hdk.md` §7 (enrollment signature, check 7); START_HERE; Studio README.<br>All launches are updated: LA-03 is now the dev-only launch (no formal flags; formal not enrolled, dev available); the L-12/L-17 launch line is stated in DX-T009; DX-AC17 (1) uses the full dev options. |

## Majors

| ID | Change |
| --- | --- |
| D-02 / I-05 | Browser sign-in now uses a URL fragment plus a same-origin script (`local-client-credential.md` §6; D-DX08; §7.3; §8).<br>• The CLI opens `http://127.0.0.1:<port>/dx/sign-in#<token>`.<br>• `GET /dx/sign-in` serves a static page with no inline script. It loads `/dx/sign-in.js`, which Studio's CSP `script-src 'self'` allows (pinned by CN-05; the route was added).<br>• The script removes the token from history, then `fetch`es `POST /dx/sign-in` with JSON `{"token": …}`, `credentials: "same-origin"` and `referrerPolicy: "same-origin"`, so `Origin` is sent despite `no-referrer`.<br>• The server parses the body with `await request.body()` (≤ 1 KiB) and strict JSON with exactly one key. There is no form parsing and no `python-multipart`. It answers 204 with Studio's login cookie, and the page navigates to `/`.<br>Tests: LC-19/20/22 updated; LC-25 covers bad bodies; Playwright UI-11 (DX-T008) runs the real exchange in headless Chromium, checking CSP, Origin, cookie, history and reuse. |
| D-03 / C-01 / C-02 | The dev session now closes inside Studio's owned scope (`design.md` §7.2 "Shutdown order", bound to `d2f11311`; D-DX21).<br>• `dx_uvicorn_run` wraps the original `uvicorn.run` in `try/finally: dx_close()`. `dx_close` closes the dev owner and stops the issuer **before** `own_root` releases the root lock.<br>• Every DX stderr write ignores `OSError` (EIO/EPIPE), and each `dx_close` step runs in its own `try`.<br>• The terminal-record semantics at the next start are defined: reconciliation plus `_terminal_after_exit` conditions, and the Studio run directory is independent of the dev runtime root.<br>• There is now one statement of which shutdowns strand, used by DX-FR-010, D-DX21, §7.8, §11 and `runtime-roots.md` §7:<br>  – a dev session strands only on a hard kill, power loss or a third Ctrl+C;<br>  – formal and Autoverse runs keep `xverse-studio`'s behavior, including stranding on a force exit.<br>• Exit statuses are defined.<br>Tests: NS-20 updated; NS-23 (relaunch refused until `dx_close` finished); NS-24 (real pty hang-up); LA-08 exits 130. |
| D-04 | The DX launcher refuses any argv token that is a strict prefix of a Studio or DX long option, with an exact exit-2 message. Full names are required.<br>DX reads `--data-dir` and `--port` only in their exact forms, and only for messages. The authoritative root and port come from Studio's resolved `root`/`allowed_hosts` inside `dx_create_app`. The disposable-root ledger check, the credential-directory containment check and the `baseUrl` all run there, before serving.<br>Tests: LA-10 (`--data`, `--po`, `--local`, `--dx-hdk-t`, `--formal-d`), LA-12 (`=` and separate-token forms; port from `allowed_hosts`), LA-13 (disposable guard on the real root). |
| D-05 | The cookie-sharing consequence is stated (§7.3, §8 row, `local-client-credential.md` §6).<br>• Supported interactive use is one interactive Studio instance per browser profile: the development instance for developers.<br>• Disposable formal instances are headless only (§7.12).<br>• A second interactive instance needs another browser profile, or uses `localhost` vs `127.0.0.1`.<br>• The guide states this. |
| D-06 | New offline mode `xverse-studio-dx --dx-settle-dead-dev-runs plan|apply` (Studio stopped, data-root lock held; `runtime-roots.md` §7, `design.md` §7.8).<br>• It acts only on dev runs whose owner is provably gone: root lock held by the mode, the run's runtime-root `owner.lock` free, no process with the recorded pid/createTime, `backend-task` kind.<br>• It writes, through Studio's own `Store` transaction API (CN-09), `failed` / cleanup `unknown` (never `released`) / `DX_OWNER_GONE_SETTLED`, `stateVersion + 1`, and sets the operation to `failed`.<br>• It is fingerprinted, and formal records are untouched (FU-2 remains for formal/Autoverse).<br>Tests RR-11…RR-13, including freeing a `RESOURCE_BUSY` slot. Schema `settleResult` added; codes `DX_SETTLE_PLAN_STALE`/`DX_SETTLE_FAILED` added to the table. |
| D-07 | Base pins are updated (`design.md` §2.2, §3.1; `sources.md` §1; START_HERE; tasks step 0): platform `67ae3c52b` (with A-002 marked proposed), and the Studio branch head `ed193be7` (unchanged).<br>• BD-01 reads the SDK pin from Studio's `PLATFORM_REVISION`; DX-T010 step 0 re-records it.<br>• M2 re-baseline uses `m2r1-none`.<br>• Integration rule: M1-DX merges into `main` only after the 024 M1 platform work (and any accepted A-002) and the 002 M1 work are accepted and integrated, merging only DX's own commits (§13, START_HERE gate 3). |
| I-02 | DX project create is create-or-get by exact name (the CLI names it `<basename> (DX) <workspaceKey>`). It sends no Idempotency-Key and is never inside `Store.idempotent`, whose transaction would deadlock `Projects.create`. The inputs PUT is idempotent by content, also without a key (`dev-xdl.md` §4, `cli.md` §5/§6).<br>Routes that do use `Store.idempotent` (admission, retention) pass the transaction `db` to every `Store.put` (`elf-admission.md` A11, §5). |
| I-03 | `retarget` and CL-31/CL-32 move to DX-T007, which owns `SDX/cli/ide.py`. DX-T005 builds no IDE files (tasks, design §13, cli status line, Studio 003 tasks). |
| I-04 | DX-T010 depends on DX-T009 (and therefore on DX-T005/T007/T008) and on the accepted, integrated 024 M2. Its step 0 starts from the M1-DX candidate (tasks, design §13, traceability `dependsOn`, Studio 003). |
| I-06 | The preflight is `POST /api/v1/projects/{projectId}/preflights` with body exactly `{"revision", "providerId"}`, with the revision source and `REVISION_CONFLICT` handling defined (`cli.md` §3.2; `junit-mapping.md` §0 uses the same form). |
| C-03 | A separate dev data root is the supported configuration (§2.1, spec Goals, START_HERE). Both lanes on one root is accepted by the launcher but not supported. It is used only as a named test fixture in DX-AC01 (a, b) and DX-AC16b, and those rows say so. |
| C-04 | The M0-DX pass condition is stated inside the package (`design.md` §2.2 row and §1 "EGM", START_HERE gate 1): this successor repairs every confirmation-round Blocker and Major, with dispositions recorded. This is the closing rule, not convergence. No separate user acceptance is needed for M0-DX; user acceptance is required for the final candidates (DX-AC16e, DX-AC16f). |

## Nits

| ID | Change |
| --- | --- |
| C-05, I-12 | Prune class precedence is defined (`unreadable` > `live` > `active-run` > `unresolved` > `kept-recent` > `removable`). RR-04 is now an explicit five-root fixture. |
| C-06 | Glossary entries added for Autoverse, Snapshot, `m55-rtl-reference`/`rtl_cosim` and `DEV/`. "Case selection" is defined as the Scenario case leaves. |
| C-07 | §4.1 and D-DX13 state the restart cadence (128 sessions ≈ 3 days at 40/day). |
| C-08 | The §11 "Stranded runs" row lists what moving to a new data root costs and when it is needed (formal/Autoverse only; dev strands are settled). |
| D-08 | `test` checks run in a fixed order: disposable root, then project (`--project`, or headless reuse-or-create when it is omitted; `--create-project` is removed), then capacity preflight. Every refusal writes the skipped-case JUnit file (`junit-mapping.md` §0/§0.1). |
| D-09, I-10 | Studio 003 plan sentence corrected (the CLI mints a sign-in token); duplicate FU-2 removed. DX-T009 is no longer a task for `test_dx_formal_preservation.py`. |
| D-10 | `dev-policy.schema.json` description no longer cites `claim-retirement.md`. |
| D-11 | BD-04 applies Studio's `check_architecture.inspect_source` to every DX module. |
| D-12 | `doctor sandbox` probes the bwrap path published in status `policy.bwrapPath` (schema field added). |
| D-13 | Zero-claim roots (failed launches) do not count toward `keep`. |
| D-14 | In-launch rotation at 128 claims is evaluated and rejected in D-DX13, with the reason. |
| D-15 | F5 latency budget set: median ≤ 8 s, measured by NS-22. Closure re-checks are cached per launch by `(dev, ino, size, mtime_ns)` (§11). |
| D-16 | The RSP filter constants are `bytearray` values built from integers. `!` is on the allow-list. |
| D-17 | Path-based I/O is recorded as accepted residual OI-16. |
| D-18 | Reinterpretation 15 added (local HDK selection in the UI → launcher-selected HDK plus `retarget`). |
| I-07 | Hand-off mechanics are exact: token rules, `=` forms, valueless flags, values that start with `--`, port from `allowed_hosts`, and `installed_providers=None` handling. |
| I-08 | CN-07 compares the full `STUDIO_OPTIONS` constant with `xverse-studio --help`. |
| I-09, I-13 | `DX_SAMPLE_WORKSPACE` added. Every test environment variable has an exact value or derivation. |
| I-11 | Exit statuses defined for every shutdown path. `DxShutdown` subclasses `BaseException`. |
| I-14 | DX-T010 retargets the L-07 scratch copy, never the committed sample workspace. |
| I-15 | SC-02 is scoped to `/api/v1/dx/*`; the `/dx/sign-in` routes are covered by the LC cases. |
| I-16 | The validator is named: `jsonschema.Draft202012Validator`, with no format checker, accepted as a transitive dependency. |
| I-17 | CL-20 uses a named fault binding (ready at preflight, busy at the start recheck). |
| I-18 | The `launcherInstanceId` lifecycle is defined: generated once at launch, regenerated on a root-name collision before `DxContext` and the credential file are built, and used by the credential without the dev lane. |

## Consistency checks after editing

- **Exit-code table:** totality recomputed with the stated token rule; no code missing. New codes are classified: `DX_SETTLE_*` (L), and `DX_SIGN_IN_INVALID` / `DX_OWNER_GONE_SETTLED` as informational.
- **Test IDs:** all 306 acceptance test IDs resolve to definitions; every declared ID is witnessed.
- **JSON:** all JSON parses; schemas pass the meta-schema check; all `$ref`s resolve; both IDE templates parse after token substitution.
- **Task dependencies:** identical in `tasks.md`, `design.md` §13 and traceability `dependsOn`. `design.md` §6 is regenerated from `traceability.json`.
- **Allowlist:** 76 paths (platform 14, Studio 62).

## Not fully closed (recorded)

- **FU-1:** no formal retirement surface exists.
- **FU-2:** formal and Autoverse strands cannot be settled; dev strands are settled by the offline mode.
- **FU-3:** formal runner logic is duplicated in DX.
- **FU-4:** the seam canary is not yet run by 024/002.
- **OI-11:** private Studio seams are guarded only by the canary CN-01…CN-11.
- **OI-13:** Cortex-Debug dependencies are not pinned.
- **OI-14:** the Renode console is not captured.
- **OI-15:** strand frequency is unmeasured.
- **OI-16:** DX I/O is path-based, not anchored.
- **A-002:** still proposed. Re-inventory at DX-T003 step 0 if `feature/024` or the 002 branch moved.
- **GPL-3.0 text:** not shipped.
- **REF-002:** stays `needs_clarification`.
