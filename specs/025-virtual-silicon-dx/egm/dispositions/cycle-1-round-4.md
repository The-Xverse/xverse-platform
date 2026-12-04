# Dispositions — EGM cycle 1, round 4 → successor 4 (final repair before the confirmation round)

Reports (retained unedited): `egm/reviews/cycle-1/round-4/{comprehension,design_critic,implementation_readiness}.md` (0/2/8, 0/12/15, 1/10/10). This is the last repair under the closing rule in `egm/review-status.md`. All orchestrator decisions are applied.

Facts verified against the code for this successor (read-only):
- Studio `capability_digest()` is `digest(provider_descriptors())`, and `ProviderDescriptor` requires `implementationDigest`.
- `_owned_main` imports `create_app` at call time; `main()` takes no arguments; `default_root()` exists.
- uvicorn 0.41.0 handles SIGINT/SIGTERM but not SIGHUP. A second SIGINT forces exit and skips the lifespan shutdown. Captured signals are re-raised with the previous handlers.
- The middleware requires a session only under `/api/`, enforces the exact Origin on every mutation, and sets a CSP `script-src 'self'`. The login cookie attributes were read.
- Preflight returns 200 with `diagnostics[]`; start returns 422 `ADMISSION_REJECTED` with `diagnostics`; a dispatch Problem becomes only the run reason `PROVIDER_TASK_PREPARATION_FAILED`. The Problem body shape and `Projects.mutate(pid, revision, transform, origin)` were read.
- Formal `hardwareVerification.enrolledBuilds` and the formal ledger `owner-claims.json` were read. The run-export route is `POST /api/v1/runs/{runId}/exports`.
- Renode 1.17.0 embeds IronPython 2.7.12. Verilator 5.032 source-tree `LICENSE`/`Artistic` were located and hashed. `bundle-manifest.json` has a top-level `buildReceiptDigest`.
- The 024 reference templates are unchanged up to `97bc52dd8` (A-004, formal traces only).

## Implementation readiness

| ID | Sev | Change |
| --- | --- | --- |
| I-01 | Blocker | The cycle is removed. DX-T006 tests use only HTTP and launcher subprocesses (stated in DX-T006). NS-17 keeps the server behavior and moves its CLI clause to CL-09 (DX-T005). NS-19 stops through `POST …/commands`, with its CLI clause in CL-28. The RT cases are gone (D-03). Order: DX-T004 → DX-T006 → DX-T005 → {DX-T007, DX-T008} → DX-T009 (`tasks.md`, `design.md` §13, Studio 003, traceability `dependsOn`). |
| I-02 | Major | The seam is bound to `_owned_main` (`design.md` §3.2, §7.2). CN-01 pins it with an exact failure message. LA-05 now tests the DX/maintenance refusal instead. |
| I-03 | Major | DX output goes to **stderr** only, so stdout is byte-identical to `xverse-studio` (LA-04). |
| I-04 | Major | Hand-off is specified (`design.md` §7.2): a separate DX parser with `add_help=False, allow_abbrev=False` runs `parse_known_args` on a copy of argv, alongside a read-only mirror of the Studio options DX needs. `sys.argv = ["xverse-studio", *rest]` is set and restored in `finally`. `prog` is `xverse-studio`. Help, data-root default via `default_root()` and the maintenance-option rule are defined. LA-10 checks that no option is a prefix of another; CN-07 checks the mirror against Studio's option set. |
| I-05 | Major | The retirement mode is removed (D-03). The new offline prune mode has its exact option rules and messages in `design.md` §7.2, owned and tested by LA-11 in DX-T006; `test_dx_launcher.py` is shared by DX-T004 and DX-T006. |
| I-06 | Major | `cli.md` §3.2 maps Studio's real responses:<br>• preflight `diagnostics[]` (first error code in the table, else `PREFLIGHT_BLOCKED`);<br>• `ADMISSION_REJECTED` `diagnostics`;<br>• dispatch failures through the run reason plus the binding's recorded dev code (`dispatch_refusals` → projection `reasonCodes`; `debug-session.md` §10.0, `evidence-dev.md` §4).<br>The error object keeps `httpStatus` and `serverCode`. CL-20, CL-24 and CL-34 are restated on these shapes, and DP-03's observable is defined the same way. |
| I-07 | Major | `cli.md` §6.1 and `cli-output.schema.json` `$defs/dxInputsRequest` give the camelCase wire shape, ranges, `irqConnected` source and `retargetHdk`. The `sessionInputsDigest` preimage is exactly that object. `dev-xdl.md` §3–§4 maps it to `SessionInputs`. |
| I-08 | Major | Each command has its own result `$defs` (`retargetResult`, `studioResult`, `prepareResult`, …). `retirementResult` is removed and the launcher prune output is closed by `pruneResult`. CL-11 validates every result against its own type. |
| I-09 | Major | HDK tests move outside the checked directory (`HDKT:` = `examples/rtl-cosim/virtual-hdk/tests/`). The explicit DX-T003 order is: commit all `HDK:` files, run the whole suite on the clean commit, re-commit after any `HDK:` fix, build the HDK from the final commit. |
| I-10 | Major | `hdk.md` §6.4 section 3 takes its text from the Verilator 5.032 source tree `LICENSE` (LGPL-3.0) and `Artistic` (Artistic-2.0); sizes and SHA-256 are recorded and the size budget is shown. The GPL-3.0 text is not shipped (stated limitation). T3-12 verifies every section's text; `VERILATOR_SRC` is added to the test environment. |
| I-11 | Major | DX-T008 depends on DX-T005 (`tasks.md`, `design.md` §13, traceability). |
| I-12 | Nit | XS-05 cites `POST /api/v1/runs/{runId}/exports` and `GET /api/v1/exports/{operationId}`. |
| I-13 | Nit | `Projects.mutate` signature corrected. The DX route compares texts and calls `mutate` only on change (`dev-xdl.md` §4). |
| I-14 | Nit | `HdkIdentity`, `AdmissionRecord`, `MappedDevSources`, `HdkEnrollment`, `load_policy`, `enroll_hdk` and a single `install_dx(app, ctx: DxContext)` are defined. The enrollment order (policy → HDK checks → socket base → runtime root) is in `hdk.md` §7 and tested by PH-22. |
| I-15 | Nit | `dxOwnerGeneration` is the `launcherInstanceId` created at enrollment, so it is available from DX-T004. |
| I-16 | Nit | The LA-02 Autoverse fixture is an empty `tmp_path` directory, which yields an `UnavailableProvider` for both launchers. |
| I-17 | Nit | `uv sync --frozen` after the `pyproject.toml` edit (`tasks.md` DX-T004, `design.md` §7.2/§12, `cli.md` §1). |
| I-18 | Nit | Test-ownership rule added to `tasks.md` Rules. FP-03 is written by DX-T006. IT-06 runs in DX-T007 (a real session exists since DX-T006). |
| I-19 | Nit | CL-23's tracked variant uses a `git init` fixture. |
| I-20 | Nit | Builder step 2 checks the top-level `buildReceiptDigest`; T3-9/T3-11 re-pin it. |
| I-21 | Nit | The probe sequence is one ordered list with limits and failure codes (`fail(0x0eu)` for the masked-phase poll), plus the new `firmware-probe-live-irq` build (`tasks.md` DX-T003). |

## Design critic

| ID | Sev | Change |
| --- | --- | --- |
| D-01 | Major | The dev descriptor is static (`debug-session.md` §2): policy, HDK, root, `installationDigest` and pause values move to `GET /api/v1/dx/status`. The residual is stated precisely in DX-FR-001 and `design.md` §2.3: formal snapshots under `xverse-studio-dx` with the dev lane differ from `xverse-studio` only in `capabilityDigest`, and that value is stable across dev edits. New XS-07 checks this, and DX-AC01 (c) is added. |
| D-02 | Major | One-use browser sign-in exchange (`local-client-credential.md` §6, `design.md` D-DX08/§7.3/§8):<br>• the authenticated `POST /api/v1/dx/browser-sign-in` issues a 32-byte token valid for 120 s, single use, held in memory;<br>• `GET /dx/sign-in` (outside `/api/`) serves a static form page (CSP-compatible);<br>• `POST /dx/sign-in` (exact Origin enforced by Studio's middleware) sets Studio's login cookie.<br>`xverse-dx studio --open` uses it. No formal edit. Tests LC-19…LC-24 and CL-33. |
| D-03 | Major | **Adopted:** the retirement machinery is replaced by per-launch dev runtime roots (`contracts/runtime-roots.md`; `claim-retirement.md` deleted).<br>• Each launch gets a fresh root `l-<UTC>-<launch id>` with its own ledger and lock, and a 128-claim cap that refuses with a restart remedy.<br>• No retirement mode, receipts, 64/256 limits or restart step remain.<br>• Old roots are kept (`runtimeRoots.keep`) and removed only by the offline `--dx-prune-runtime-roots` mode, which runs with Studio stopped, checks for no live owner (flock), no unresolved ledger entries and no active run record, and is fingerprinted and interruption-safe.<br>• History across roots is defined, with `DX_RUNTIME_ROOT_PRUNED` after pruning.<br>• Strands no longer block the dev lane; their remaining impact on Studio's four-run limit is stated, and FU-2 is kept.<br>• Quantified comparison in D-DX19. Tests RR-01…RR-10; new DX-AC17 and DX-AC16c. |
| D-04 | Major | DX launcher signal handling (D-DX21, `design.md` §7.2):<br>• SIGHUP is mapped to SIGTERM;<br>• `timeout_graceful_shutdown=10` is injected;<br>• a second Ctrl+C triggers a DX fallback that closes the dev owner (`user-cancel`, cleanup) after uvicorn's force exit;<br>• a third Ctrl+C abandons it (documented).<br>The claim "a clean stop never strands" is replaced by the exact strand conditions. Tests LA-07…LA-09, NS-18, NS-20, NS-21. |
| D-05 | Major | The socket key directory has an `owner.lock`. A stale directory is reclaimed when the lock is free and its contents are safe; a live one returns `RTL_DEV_SESSION_PATH_BUSY` with a remedy, and an unsafe one returns `RTL_DEV_SESSION_PATH_UNSAFE` (`debug-session.md` §5). Tests IS-12 and CL-09 (native, same workspace after a launcher SIGKILL). |
| D-06 | Major | Studio chooses the socket base once (launcher `XDG_RUNTIME_DIR`, otherwise `/tmp/xverse-dx-<uid>`) and publishes it (status `socketBase`, readiness `socketPath`). `ide-init`/`retarget` write the absolute path into `config.json` and `launch.json` (`{{GDB_SOCKET_PATH}}`); the CLI compares against the published value and never recomputes it. The supported VS Code packaging is stated. Tests IS-13, IT-11, CL-35. |
| D-07 | Major | New mode `stepWithPendingIrq`, measured by PA-08 on the live-IRQ probe build (stepping and Step Over while an enabled IRQ becomes pending: exactly one handler entry). Instruction-atomic MMIO is stated as a design assumption (`design.md` §1) and tested by PA-09, whose failure makes all modes `unsupported`. DX-AC09 updated. |
| D-08 | Major | The interpreter is pinned: IronPython 2.7.12, DLL hashes in `sources.md`. A common-subset source rule (`debug-session.md` §6.3) is checked statically by TT-7. MM-10 runs the MM-06…MM-09 corpora inside the pinned Renode and requires decisions byte-identical to CPython. |
| D-09 | Major | `xverse-dx test --create-project` creates and fills the formal project headlessly through public routes only — the same as the browser panel: create from blueprint `m55-rtl-reference`, read `enrolledBuilds`, replace whole-leaf tokens, `PUT` the documents, preflight (`junit-mapping.md` §0.1). It is limited to a disposable root. Test JU-17; DX-AC15 starts from an empty root. |
| D-10 | Major | New `xverse-dx retarget`: keeps `workspaceKey`; supports HDK retargeting through `PUT …/inputs {"retargetHdk": true}`; handles data-root moves (`--new-project`); updates the socket path; regenerates IDE files only if they are unmodified (digest recorded) and otherwise writes previews (`cli.md` §5). Tests CL-31, CL-32. DX-T010 uses it after the HDK 1.1.0 rebuild. |
| D-11 | Major | Moot with D-03: no receipts or bindings span launches. The device number only scopes one launch's SDK host (`design.md` §7.2). |
| D-12 | Major | New seam canary `tests/contract/test_dx_studio_seams.py` (CN-01…CN-08, exact messages; `design.md` §7.13) and FU-4 (ask 024/002 to run it). The DX4 re-baseline re-runs **every** M1-DX case and may update `PAUSE_QUALIFICATION`, which DX-T010 is allowed to edit. The order of M1-DX versus 024 M2 integration is stated. |
| D-13…D-15, D-20, D-27 | Nit | Moot: the retirement machinery, its ledger semantics across launches and its maintenance flags were removed (D-03). |
| D-16 | Nit | The workspace lock waits up to 20 s (`cli.md` §4); CL-07 and CL-29. |
| D-17 | Nit | `ide-init` warns, and `doctor` flags tracked `.vscode` files, because they contain absolute host paths. |
| D-18 | Nit | FU-3 (parametrize the formal runner classes) is recorded; DX-T010 re-runs everything meanwhile. |
| D-19 | Nit | Status never constructs the formal owner: formal claims come from a read-only ledger read (`evidence-dev.md` §6). |
| D-21 | Nit | A 5xx response is ambiguous and keeps `pending.json` (`cli.md` §6); CL-30. |
| D-22 | Nit | `--formal-disposable-root` is accepted only while the root's formal ledger is empty (`design.md` §7.2 message). |
| D-23 | Nit | RC-01 derives the `reference_contract` constants from the pinned `.repl` and `link.ld`. |
| D-24 | Nit | The user-namespace prerequisite is stated in `design.md` §2.1 and the guide; `doctor` reports it on failure. |
| D-25 | Nit | Unchanged: the normative REF-002 text is still unavailable, so dispositions stay `needs_clarification` with the register owner's allocation preserved. Recorded, not narrowed. |
| D-26 | Nit | `LocalClientIssuer.stop()` runs in `finally`; the rollback residual (CLI sessions valid ≤ 24 h) is documented. |

## Comprehension

| ID | Sev | Change |
| --- | --- | --- |
| C-01 | Major | "Formal flags" is defined once in `design.md` §1 as exactly `--renode-root`, `--rtl-reference-bundle`, `--rtl-trust-record`. Per configuration:<br>• dev root: only `--renode-root`; the formal flags are not recommended;<br>• disposable test root: the formal flags plus `--local-client` and `--formal-disposable-root`;<br>• prune mode: `--data-dir`/`--dx-policy` only.<br>All option messages (`design.md` §7.2), `junit-mapping.md` and `cli.md` use the definition. |
| C-02 | Major | See D-09: `junit-mapping.md` §0.1 gives the exact headless creation sequence, and `design.md` §7.12 says how the CLI selects the disposable launcher (`--data-dir` → `dataRootKey`, its own `--port`). |
| C-03 | Nit | "Fence" is redefined for both lanes with remedies; the dev owner states are `available`/`fenced`. |
| C-04 | Nit | `spec.md` §3 uses the design's wording: DX1–DX3 are descriptive groupings, DX2 includes the IDE templates, and pause/MMIO semantics are "measured". |
| C-05 | Nit | One strength everywhere — required for supported use — with the one-line consequence (`spec.md`, `design.md` §2.1, START_HERE). |
| C-06 | Nit | `--allow-mmio-debugger-reads` is named in D-DX06 and DX-FR-008. |
| C-07 | Nit | §2.3 now says "any future formal retirement receipts (FU-1)". |
| C-08 | Nit | Unused vocabulary (`$STUDIO_WT`, D03, S1/S2, A-002) removed. `PAUSE_QUALIFICATION` named wherever cited. §14 has a one-prefix-per-row test table. |
| C-09 | Nit | START_HERE marks `egm/` and 024 paths as external and aligns "background" with the design's "not required". |
| C-10 | Nit | DX-AC16b and L-16b name root R_F and state the dev session run there. |

## Consistency checks run after editing

- Exit-code table totality: re-computed over the enumerated documents with the stated token rule — no missing code.
- Test IDs: all 292 IDs used in acceptance rows resolve to a definition (generator and range-aware search); every declared ID is witnessed by an acceptance row.
- JSON: all JSON files parse; schemas pass the 2020-12 meta-check; all `$ref` resolve; both IDE templates parse after token substitution.
- Task order: dependencies match `tasks.md`, `design.md` §13, Studio 003 and traceability `dependsOn`.
- `design.md` §6 is regenerated from `traceability.json`.
- Allowlist: 76 paths (platform 14, Studio 62); no `SP/` path; `claim-retirement.md` and `DEV/retirement.py` removed; `DEV/roots.py`, `DEV/qualification.py` (DX-T006/T009/T010), the seam canary and the reference-contract test added.

## Not fully closed (recorded)

- **FU-1:** no formal retirement surface.
- **FU-2:** stranded `unknown` runs (bounded only by graceful shutdown).
- **FU-3:** duplicated runner logic.
- **FU-4:** 024/002 adoption of the seam canary.
- **OI-11:** private Studio seams, guarded by the canary only.
- **OI-13:** Cortex-Debug dependency versions recorded, not pinned.
- **OI-14:** Renode console not captured.
- **GPL-3.0 text** not shipped with the notices.
- **REF-002** remains `needs_clarification`.
- **VS Code packaging:** Flatpak/Snap are untested.
