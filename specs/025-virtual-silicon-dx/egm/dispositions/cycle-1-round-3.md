# Dispositions — EGM cycle 1, round 3 → successor 3

Reports (retained unedited): `egm/reviews/cycle-1/round-3/{comprehension,design_critic,implementation_readiness}.md` (0/2/11, 0/10/16, 1/13/5). Every Blocker and Major below is repaired by a design or specification change. Orchestrator facts and decisions applied:
- platform `feature/024` now has RV-T005 (`136218553`, `2467adcac`, `85a8a051c`), A-003 (`f351115f8`) and A-004 (`97bc52dd8`);
- bundles `m2-none` and `m2-vcd` exist, and both have the same `.repl` digests as `m0-final` (verified);
- the round-3 decisions for I-01, D-01…D-10 and I-02/D-03.

Two exploratory measurements were added. Both are retained in the package (`probes/`), recorded in `probe-summary.json` and listed in `sources.md` §5:
- **P9:** the cost of SDK predecessor verification with 127 retired claims. It used the SDK's own fixture provider, and the installed SDK modules are byte-identical to the Studio pin. Result: about 3.3 ms per claim, linear.
- **P10:** static compilation of the new normative dev XDL templates under the experiment-lite profile alone. Result: valid for both session kinds.

## Implementation readiness

| ID | Sev | Change |
| --- | --- | --- |
| I-01 | Blocker | DX-AC01 is split into two parts, per the decision. (a) On a retained root with prior formal runs, the formal identity and readiness under `xverse-studio-dx` must equal a relaunch with `xverse-studio`; both are fenced by the existing 024 post-restart rule (FP-02). (b) The formal oracle runs on a **fresh** data root with no formal claims: new FP-03 (native, DX-T006) and L-01. The formal-retirement limitation (FU-1) and its consequences are now stated in `spec.md` §1, `START_HERE.md` ("Know this first"), `design.md` §1/§2.1/§7.8/§7.12, and `claim-retirement.md` §8. L-16b and DX-AC16b were aligned. |
| I-02 | Major | `claim-retirement.md` §2: the dev owner's ledger `<RR>/owner-claims.json` is the authoritative predecessor list. It mirrors the formal `owner-claims.json`: an entry is recorded before each SDK start, and entries the SDK refused before claiming are discarded (RT-10). `root_claims` is not used; the binding header lists the exported names only. If a claim is missing from the ledger, the owner fences with `UNLEDGERED_CLAIM`. `design.md` §7.8 and `debug-session.md` §10.1 were updated. |
| I-03 | Major | `claim-retirement.md` §3 is bound to the pinned SDK behavior. The receipt file name embeds the binding digest, so after a binding change `recovery_status` returns `absent`; `unverified` occurs only for a stale receipt under the same name. RT-04 now expects `absent` and spells out its mechanics (`uv build --wheel` into `tmp_path`, a fresh venv, launch). |
| I-04 | Major | The `const` was removed from the two `.repl` digests in `hdk-manifest.schema.json`. Check 8 now owns the reviewed-digest rule (`hdk.md` §7 check 3 note), so PH-14 reaches `DX_HDK_PLATFORM_UNREVIEWED`. |
| I-05 | Major | `hdk.md` §6.2 was renumbered with explicit positions: platform descriptions at step 7, notices parse at step 8, and the `HDK_IO`/`HDK_LIMIT` rule. T3-9 lists every re-pin needed: receipt template, bundle-manifest members, and the trust build digests. T3-10 commits its edit inside a temporary worktree. New T3-11 covers the receipt and model binding. |
| I-06 | Major | `evidence-dev.md` §4 now sources `cleanup` from the provider first (live state, then retained `run-finalized`). If neither is available, it maps the run-record value: `complete`→`not-acquired`, `in_progress`→`in-progress`, and so on. The schema enum and the CLI exits were updated (`cli.md` `run`/`stop`). |
| I-07 | Major | The five dev XDL templates are now **normative contract files**: `contracts/dev-xdl/*.xdl.template.json`, with `SHA256SUMS` and a reproducible `derive_dev_xdl.py`. They compile statically (P10). The exact E5/E6/E7 content lives in the files. DP-01 compares against them, and `dev_xdl.py` embeds them byte-identically. |
| I-08 | Major | New `debug-session.md` §10.0 is the full binding table for `RenodeVerilatorDevProvider`: attributes, `installation` record, `RenodeVerilatorDevInputs`, readiness check keys and facts, `admit_dispatch`/`host_permit`, `run_metadata` keys, `attach_store`, `close_backend_owner`, and no `platform_evidence_binding`. |
| I-09 | Major | Tests are re-placed: LC-08 and LC-16 run with a `CredentialClient` fixture in DX-T004 and through the real CLI in DX-T005. LC-15 moves to DX-T010 and FR-07 to DX-T006. FR-02 uses a blocking test-only binding registered in `installed_providers`, with no product hook (`elf-admission.md`, `tasks.md`). |
| I-10 | Major | FP-03 is defined as the fresh-root formal oracle run under `xverse-studio-dx` (DX-T004 list, completed in DX-T006). It appears in DX-AC01 and is removed from DX-AC13. |
| I-11 | Major | DX-AC17 is now an exact six-step command sequence, with the expected exit and the plan, receipt and claim values after each step. It is aligned with RT-01…RT-03 and uses launcher maintenance. |
| I-12 | Major | `pauseQualification` now lives in the new `DEV/qualification.py`, which is allowlisted for DX-T006 and DX-T009 (DX-T009 may edit only that constant). The cases to re-run after the edit, and the need for a new root or retirement, are stated in `debug-session.md` §2 and `tasks.md` DX-T009. |
| I-13 | Major | New `evidence-dev.md` §6 gives a field-by-field derivation for `dxStatus`, including values without a dev provider and before DX-T006. `formalOwnership` comes from the formal binding's public `claims_used()`. A route error table was added to §4 (404 `NOT_FOUND`, 422 `DX_SESSION_UNSUPPORTED`). The schema was aligned. |
| I-14 | Major | LC-12 procedure: start with `--local-client`, SIGKILL the launcher, run `xverse-studio --backup-full`, then assert. |
| I-15 | Nit | The policy and trust schema descriptions are corrected (not part of the identity; `xverse-studio-dx` flags). |
| I-16 | Nit | `stop` request sequence inlined (`stateVersion` source, key per attempt, `STATE_CONFLICT` retry). New CL-27. |
| I-17 | Nit | `ROTATION_CHECK_SECONDS` and `ROTATE_BEFORE_SECONDS` are named. Dev enrollment creates `dx/`, `dx/inbox/` and `dx/firmware/` (`hdk.md` §7 check 12; PH-21). |
| I-18 | Nit | DX-T007 and DX-T010 now have model and done conditions; `run` defaults are stated. |
| I-19 | Nit | (a) T3-10/T3-11 are in DX-AC02. (b) The HDK output directory is named. (c) The T3-6 commit prerequisite is stated. (d) The toplevel check is a path comparison. (e) Prefixes are now `dxfrp-` and `dxrp-`. (f) §10.6 follows §10.5. (g) The FR-04 route was fixed. (h) UI-10 compares nested types. (i) Notices free text is the full license text. |

## Design critic

| ID | Sev | Change |
| --- | --- | --- |
| D-01 | Major | `xverse-dx test` requires an operator-designated disposable formal data root: launcher flag `--formal-disposable-root`, reported as `formalDataRoot` in `/api/v1/dx/status`. Otherwise it exits 3 `DX_TEST_ROOT_NOT_DISPOSABLE` and starts nothing. The claim consumption and the post-restart fence consequence are documented in `junit-mapping.md` §0, `design.md` D-DX18/§7.12, `spec.md` DX-FR-001/DX-FR-012 and the guide scope. Checks: JU-16, CL-26, DX-AC15. DX-FR-001 is reworded to "identical to a relaunch with `xverse-studio`". |
| D-02 | Major | Receipt capacity is restated against the real SDK rule: ≤ 256 receipts per root across all binding generations, ≤ 8 per claim. The dev root cap is 64 claims, so a full root affords 4 generations. A DX `RetirementLedger` counts receipts. Hitting the limit gives plan status `limit-reached`, exit 4 `RTL_DEV_RETIREMENT_LIMIT`, with the remedy "new `runtimeRootName`". Receipt counts are reported by status and `doctor`. Every event that starts a new generation is listed in §4.1 (R). Checks: RT-09, RT-04. |
| D-03 | Major | Same as I-02: ledger only, no `root_claims`, ledger entries the SDK refused before claiming are discarded (RT-10). |
| D-04 | Major | Retirement is now a **launcher maintenance mode with Studio stopped** (`--dx-retire-released plan|apply`). It holds the root lock, so there is no HTTP route, no store transaction and no SDK lock contention; the retirement routes and the CLI command are removed. Owner state is computed once and cached, and routes never call SDK recovery methods. Startup cost: measured (P9) and bounded by a 64-claim cap per dev root, re-measured with real sources by NS-18. `MRX-REGISTRATION-BUSY` maps to `RTL_DEV_OWNER_BUSY` (RT-11). |
| D-05 | Major | Rotation is driven by the wall clock: a check every 60 s rotates when less than 12 h of validity remains or the file is missing or changed, so suspend and logout are handled. The credential directory defaults to `${XDG_STATE_HOME:-~/.local/state}/…`, which is kept across logout (not `$XDG_RUNTIME_DIR`). New LC-17 (wall-clock jump without monotonic advance) and LC-18 (deleted directory). |
| D-06 | Major | A handle from a previous launcher is verified against the current backend: if the run is terminal or `unknown`, the handle is discarded with `DX_SESSION_ORPHANED`; otherwise `DX_SESSION_STALE` after one re-read (CL-09, CL-25). Stranded `unknown` runs are acknowledged as existing Studio behavior: they stay ACTIVE, count toward the four-run cap and cannot be retained away. The dev lane bounds them to two (`RTL_DEV_STRANDED_RUNS`), so the formal lane keeps at least two slots (NS-20). Remedy: a new development data root. Settlement in Studio is allocated follow-up FU-2. A clean stop never strands, because Studio's shutdown cancels runs and closes owners (verified at the base). |
| D-07 | Major | XS-03 now asserts existing behavior with no formal edit: the lane is visible only in `configuration.providerIdentity` (`providerId`, `evidenceScope`), and no verdict or assessment appears for the dev side. The unlabelled identity block is a documented limitation. XS-05 asserts the existing export `report.json.evidenceScope`. |
| D-08 | Major | The DX launcher **delegates** to the unchanged `xverse-studio` `main()` with every non-DX flag forwarded (formal, Autoverse, backup/restore/migration). DX injection replaces `create_app` in-process for the duration of the call (`design.md` §7.2). Tests: LA-02 compares installed providers with `xverse-studio` including Autoverse, LA-05 checks the seam, LA-06 runs backup through both launchers. The Studio README now points to the canonical flag table. |
| D-09 | Major | New DX-T010 step 0: rebase onto the accepted 024 M2 pair; re-record the formal identity baseline; re-run FP, BD and R-1; rebuild the HDK from `m2-none` (version 1.1.0); confirm the `.repl` digests (verified identical now); retire or use a new root; re-run the affected NS/RT/EV cases and L-17. M1-DX evidence is not carried over. The M2 facts are in `sources.md` §1 and `design.md` §2.2/§3.1. |
| D-10 | Major | Pause qualification is now per mode (`breakpointHalt`, `instructionStep`, `pendingIrqHalt`). New PA-06 single-steps (`stepi`) across the `START` store and a `STATUS` load. New PA-07 halts with the IP IRQ pending but masked and checks ISPR0, a single handler entry and `P`. New probe hooks were added to the sample firmware. Each mode is classified `qualified` or `unsupported` (DX-FR-007), and DX-AC09 was updated. |
| D-11 | Nit | See I-15. |
| D-12 | Nit | The RSP filter is now an allow-list (deny by default): unknown families such as `qCRC`, `qSearch:memory` and `vFile` get the empty reply `$#00` and are counted in `unsupported`; new MM-09. |
| D-13 | Nit | Enrollment check 9 binds the receipt to the manifest, the model and the platform templates (`DX_HDK_PROVENANCE_MISMATCH`, PH-20). Builder step 4 checks the model against the receipt (T3-11). |
| D-14 | Nit | DX-T009 records the versions and VSIX hashes of the Cortex-Debug dependencies, and DX-AC07 is valid only for that recorded set (OI-13, `ide-templates.md` §1). |
| D-15 | Nit | `profileNamespace` is replaced by `laneNamespace` (`org.xverse.studio.rtl-dev`), with text stating it is not a profile. |
| D-16 | Nit | See I-17. |
| D-17 | Nit | `design.md` §8 now has a "Second F5" row describing the race and its bound. |
| D-18 | Nit | `design.md` §11 justifies the load figures and quantifies 2.5× the rate (100 sessions/day ≈ 0.6 day per root). It also states that old roots grow without bound, with a `du` check in the guide. |
| D-19 | Nit | Early refusals of `test` now write a JUnit file with both cases skipped (JU-12, JU-14, JU-16). |
| D-20 | Nit | D-DX08 now gives a rejection reason for each alternative. |
| D-21 | Nit | See I-19 (e). |
| D-22 | Nit | RAM-executed code is listed as a limitation (`elf-admission.md`). |
| D-23 | Nit | DX-FR-010 is reworded: the session ends when the GDB connection closes, otherwise the lease bounds it. New NS-19 and DX-AC11 (k). |
| D-24 | Nit | The session script keeps a bounded `session.log`, retained as an artifact with `sessionLogDigest`. Renode's own console remains a stated limitation (OI-14). |
| D-25 | Nit | `tasks.json` calls `xverse-dx` by absolute path (`{{XVERSE_DX}}`); `doctor` warns when that path is missing (IT-10). |
| D-26 | Nit | The coupling between browser sign-in, restart and retirement is stated in `design.md` §4.1 and §7.11 and in the guide scope. |

## Comprehension

| ID | Sev | Change |
| --- | --- | --- |
| C-01 | Major | See I-01 and D-01. The formal post-restart fence is defined in the `design.md` §1 vocabulary and stated at the entry points (`spec.md` §1, `START_HERE.md`). DX-FR-001 is reworded. DX-AC01 is split and states which root each part uses. |
| C-02 | Major | `profileNamespace` is removed. `laneNamespace` is defined as a descriptor-only label (`debug-session.md` §2, `design.md` §1 "Developer lane"), and the only profile is `io.xverse.experiment`. |
| C-03 | Nit | The "DX2 unavailable" sentence now describes an operator setting. The 024 M2 status is stated (platform RV-T005 delivered; Studio M2 not delivered). |
| C-04 | Nit | Vocabulary entries were added for "Pause qualification" and `P`, and `acceptance.md` references them. |
| C-05 | Nit | DX-FR-012, §7.12 and START_HERE state the launcher requirement (`--local-client`, `--formal-disposable-root`; no `--dx-*`). |
| C-06 | Nit | `<RR>` is added to the §1 "Dev runtime root" entry. |
| C-07 | Nit | `design.md` §14 has a test-ID family table (prefix → defining file → module). |
| C-08 | Nit | Vocabulary entries were added for bootstrap, socket witness / PID-namespace teardown and observation. §7.11 now links a restart to retirement. |
| C-09 | Nit | §17 reinterpretations are now a table with "addendum said" and "now" columns and the governing section. |
| C-10 | Nit | `spec.md` §7 and `design.md` §2.3 list the new files by repository. |
| C-11 | Nit | The design header marks `egm/` and 024 references as external context. |
| C-12 | Nit | `spec.md` §6 and `design.md` §14 distinguish recorded MI replays (not acceptance) from live MI stimuli (acceptance where named). |
| C-13 | Nit | §2.2 notes that task IDs are stable and that order follows dependencies (DX-T006 before DX-T005). |

## Traceability

The allowlist and both traceability files were regenerated: 74 paths (platform 14, Studio 60; new `DEV/qualification.py`; launcher shared by DX-T004 and DX-T006). Every declared case ID is witnessed by an acceptance row, and none is undeclared. REF-002 is unchanged (227 `needs_clarification`). All JSON files and schemas validate, every `$ref` resolves, and the dev templates reproduce byte for byte from the 024 templates.

## Not fully closed (recorded)

- **FU-1:** formal retirement surface. DX works around it (fresh root for DX-AC01 b; disposable root for `test`) but does not fix it.
- **FU-2:** stranded `unknown` runs cannot be settled without a 002 amendment. DX bounds its own contribution to two per data root.
- **OI-11:** delegation to `xverse-studio` `main()` relies on its call-time import of `create_app` (LA-05 checks it), and router mounting relies on the pinned FastAPI/Starlette route list (SC-01…SC-03).
- **OI-12:** P9 measured fixture sources, not real dev sources; NS-18 re-measures and the 64-claim cap is the margin.
- **OI-13:** Cortex-Debug dependency versions are recorded, not pinned.
- **OI-14:** Renode's own console output is not available.
- **Accepted residuals:** the second-F5 race and the pre-existing browser sign-in limitation.
