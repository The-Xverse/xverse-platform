# Dispositions — EGM cycle 1, round 1 → successor 1

Reports (retained unedited): `egm/reviews/cycle-1/round-1/{comprehension,design_critic,implementation_readiness}.md` (0/6/10, 0/8/12, 1/13/11). Every Blocker and Major is repaired by a design/spec change; Nits are repaired except where stated. Orchestrator decisions 1–10 (successor instructions) are applied as noted.

## Comprehension

| ID | Sev | Change |
| --- | --- | --- |
| C-01 | Major | `design.md` §2.2 milestone table (original M0/M1/M2, M0-DX, DX1–DX7, M1-DX, DX4) with content, status, tasks, cases; explicit meaning of "DX2 unavailable" and the DX-AC09 UNSUPPORTED rule; `spec.md` §3 summary. |
| C-02 | Major | `design.md` §1 rewritten as a self-contained glossary (Studio, XDL, Profile/blueprint, Provider, Preflight, Frozen inputs, Maestro/service root/claim, Argus source, formal lane incl. receipt/trust/verdict/assessment, fence, A-001, D03, nine phases, `C`/`H`, M0 bundle, EGM, REF-002/SADS, DX addendum, run meanings). |
| C-03 | Major | `design.md` §2.3 single definition of the preserved boundary (= `forbiddenPaths`) and a table of the 16 shared Studio files with the preserved formal behavior of each; old "84 paths not modified" wording removed; recurring formal identity change stated. |
| C-04 | Major | DX-AC16 split into DX-AC16a–f, each tagged M1-DX or DX4 (`acceptance.md`); referenced in `spec.md` §6, `design.md` §2.2/§6/§13, `tasks.md`, traceability. |
| C-05 | Major | Deployment model (one workstation, one UID; roles not separate accounts; multi-user non-goal): `design.md` §2.1, `spec.md` §2. |
| C-06 | Major | `design.md` §4.1 setup and daily loop: operator one-time steps, developer per-workspace steps, per-F5 loop, maintenance, with commands and contract links. |
| C-07 | Nit | Original M0/M1/M2 rows with "verified"/"delivered" evidence in §2.2. |
| C-08 | Nit | HDK now 9 roster files + manifest = 10 files, stated in `hdk.md` §2, §11 limits, T3-1. |
| C-09 | Nit | P7 row in §3.3; `spec.md` §10 says P1–P7; OI-2/OI-4 keep the original risk text next to the closure. |
| C-10 | Nit | Endpoint count stated precisely ("nine endpoints on seven paths") in `design.md` §7.6 and Studio README. |
| C-11 | Nit | `debug-session.md` §7.1 trigger table for both kinds (new `wall-timeout` for run kind, triggers for `startup-timeout`, `sdk-timeout`, `ownership-unknown`), §7.2 complete reason→state mapping incl. informational codes; `cli.md` `run` exit per outcome. |
| C-12 | Nit | "DX addendum" defined in `design.md` §1 and `spec.md` header. |
| C-13 | Nit | REF-002, SADS, EGM, HDK expanded (§1, START_HERE). |
| C-14 | Nit | 413 mapped (`cli.md` §3.1). |
| C-15 | Nit | `design.md` §7.2: dev lane independent of formal enrollment *outcome*; §12 rollout says `--dx-*` needs the formal flags. |
| C-16 | Nit | Run meanings separated in §1 ("Session"). |

## Design critic

| ID | Sev | Change |
| --- | --- | --- |
| D-01 | Major | Orchestrator decision 3. Templates moved out of the HDK into `DEV/session_templates.py` (Python constants covered by the dev `implementationDigest` and static tests TT-1..TT-6); HDK is data only (9 files); `hdk.md` §1/§2/§4 and schema updated; D-DX16; reinterpretation (14). |
| D-02 | Major | Orchestrator decision 4. Two enforced layers: generated GDB memory regions (allow-list with `inaccessible-by-default on`; `mem … none` verified unsupported in GDB 15.2, recorded in `sources.md` §6) and a forwarder RSP filter refusing `m/M/x/X` into the aperture unless opt-in (`debug-session.md` §6.3, policy `allowMmioDebuggerReads`, profile `mmioDebuggerReads`); DX-FR-008 reworded to the enforced guarantee; DX-AC10 adds MM-01..MM-06 (MI evaluate / read-memory / var-create+children, regions off, straddle, split-packet unit test); projection `refusedMmioReads`. |
| D-03 | Major | Orchestrator decision 5. Logout route `DELETE /api/v1/session/local-client`, CLI logout in `finally`, oldest-first eviction instead of 429, expired-record purge; LC-08/LC-15..LC-17, CL-17. |
| D-04 | Major | Orchestrator decision 5. `cli.md` §6 `pending.json` lifecycle: resolved before staging by run lookup on `snapshotId`; adopt only if active and same firmware/kind; stop and restart on firmware change; deleted on terminal/stale/refused; never replayed into a different firmware; `run` has the same rule; CL-13..CL-15. |
| D-05 | Major | Orchestrator decision 6. Dev claims: operator-selected `runtimeRootName` (no automatic epochs; consistent with 024 no-rotation); firmware store/inbox: plan/fingerprint/apply maintenance route modelled on the existing retention service (`elf-admission.md` §5); dev run records through the existing retention service (FR-07); CLI removes its inbox file on transport failure; capacity reported in status/doctor/panel; time-to-exhaustion table (`design.md` §11). |
| D-06 | Major | Orchestrator decision 7. Local client credential is a launcher option (`--local-client`) independent of `--dx-*`; file at `<data-root>/local-client.json`; LC-18; `junit-mapping.md` states formal-only operation. |
| D-07 | Major | Orchestrator decision 8. Socket witness polls every 20 ms until the cleanup deadline; states it proves socket closure only; NS-13 forces the SIGTERM path with the socket bound; `--sync-fd` recorded as alternative needing an SDK change. |
| D-08 | Major | D-DX18 and `junit-mapping.md` §0: two formal claims per invocation, early refusal `DX_TEST_FORMAL_CAPACITY` below 2, stable per-case keys, disposable-data-root CI pattern; DX-FR-012 states the bound; JU-12/JU-13. |
| D-09 | Nit | Only `H(file bytes)` and the secret digest are retained (`local-client-credential.md` §3). |
| D-10 | Nit | Accurate delta (bootstrap unlinked, Yama `ptrace_scope=1`) stated in `local-client-credential.md` §2 and `design.md` §8. |
| D-11 | Nit | Total code→exit table `cli.md` §3.1 with fallback by HTTP status and `test_code_table_is_total`. |
| D-12 | Nit | Lease cap 3540 s with arithmetic; `sdk-timeout` stop reason (also I-08). |
| D-13 | Nit | Generic surfaces inventoried (`design.md` §3.2) with dispositions and XS-01..XS-05 (`evidence-dev.md` §5). |
| D-14 | Nit | Residual race accepted explicitly under one-session-per-Studio and the workspace lock (D-DX11). Not further mitigated (a nonce handshake would need Cortex-Debug support). |
| D-15 | Nit | Recurring formal identity change stated (`design.md` §2.3, §12; OI-8). |
| D-16 | Nit | §8 states host pathname-socket exposure; argv adds `--tmpfs /tmp` and `--tmpfs $XDG_RUNTIME_DIR`; IS-11. |
| D-17 | Nit | Expired CLI session records purged on exchange and deleted on logout. |
| D-18 | Nit | Browser sign-in limitation recorded (`design.md` §7.11, `cli.md` `studio`, release guide). No handoff added. |
| D-19 | Nit | Workspace key is now 16 random hex stored in `config.json`. |
| D-20 | Nit | `dataDir` persisted in `config.json` and used by generated tasks via `--workspace`; `doctor` adds a functional bwrap probe. |

## Implementation readiness

| ID | Sev | Change |
| --- | --- | --- |
| I-01 | Blocker | Orchestrator decision 9. One owner for `GET …/dx-session`: DX-T004 (projection over run record, admission, retained evidence and `binding.dx_session_state`); DX-T006 supplies live state; DX-T005 now depends on DX-T004 **and** DX-T006 and its CL tests run against the real stack (CL-08 uses an in-test fault binding); allowlist/traceability aligned. |
| I-02 | Major | `hdk.md` §3 gives the exact source path and check for every manifest field (trust build entry fields, `verification.inputs.toolIdentityDigest == H(C(tools)) == approvedToolIdentityDigest`, archive digest = builder constant equal to Studio `RENODE_ARCHIVE_SHA256`, closure digest recomputed, apphost = `renode` entry); T3-5 restated. |
| I-03 | Major | `hdk.md` §6.1 refusal protocol (exit 2/3, one stderr line, codes, nothing written), §6.3 DT_NEEDED algorithm and Studio comparison expression, §5 fixed candidate `trustId`/`operatorNote`. |
| I-04 | Major | Sample builds in `tmp_path`; in-tree `build/` is git-ignored (verified); dirty check scoped to two paths; T3-6 uses a temporary `git worktree`. |
| I-05 | Major | Separate debug/run script templates; per-template token table with exact values (`debug-session.md` §6.1); `dev_code` maps reused-helper codes to `RTL_DEV_*`. |
| I-06 | Major | Orchestrator decision 1. Bases `fb5b95a3a` / `d15369db` + `d2f11311`; DX-T003 step 0 rebase and helper re-check; formal identity carriers not reused (`DevClaimLedger`, `DevStudioReport`, `DevRuntimeRouter`, `DevRunDriver`, `classify_dev`) with exact schemas/codes; SDK code mapping table. |
| I-07 | Major | Orchestrator decision 2. Development-time re-pin with scoped `GIT_CONFIG_*` insteadOf, portable URL kept, limitation stated (`design.md` §7.1); PR-08 builds the wheel with `uv build --wheel` and inspects it with `zipfile`; venv creation command in DX-T003 step 0. |
| I-08 | Major | Orchestrator decision 10. `leaseSeconds ≤ 3540` (schema, policy, CLI default `min`), arithmetic in `design.md` §7.7; `sdk-timeout` stop reason with `DX_SDK_RUNTIME_LIMIT`. |
| I-09 | Major | `debug-session.md` §10 per-module interface tables (classes, signatures, state, codes), `LiveSessionState` shape, SDK→`RTL_DEV_*` table. |
| I-10 | Major | Static scan defined on AST integer constants (strings excluded) and `ReadDoubleWord` placement; descriptor limitation text contains no hexadecimal address; TT-1..TT-6 in `tests/contract/test_dx_session_templates.py` (allowlisted). |
| I-11 | Major | Exact case IDs for every clause: IS-10 (non-loopback addresses), FP-04 and XS-01..05 (AC13 c–e), NS-09/NS-14 process accounting (AC12), CL-19 and NS-17 (AC11 d, h), PH-05..PH-15 one per mutation, PA-01..04 each with one relation; traceability `caseIds` exact lists. |
| I-12 | Major | Sample workspace ships a strict-JSON `.vscode/tasks.json` (configure + build tasks); `ide-init --merge-tasks` (explicit, strict JSON only, backup copy) and build-label check; CMake mechanism (`project(... NONE)`, `find_program` + custom commands) specified; live demo uses a scratch copy. |
| I-13 | Major | Replay dispositions per outcome (`cli.md` §6) and terminal-handle behavior (`debug` step 1). |
| I-14 | Major | FP-01 names the exact formal test files run by subprocess; FP-02 uses `dx-t004-pre-dx-formal-identity.json` recorded at DX-T004 step 0 and an exact recomputation. |
| I-15 | Nit | Full profile tuple and keyed values (`tasks.md` DX-T004 step 2). |
| I-16 | Nit | 429 removed (eviction); LC-01 message corrected. |
| I-17 | Nit | Canonical and Studio `tasks.md` file lists regenerated from the allowlist. |
| I-18 | Nit | IT-06 names the MI records and accepts PC `0x5c` or `0x5d` (recorded). |
| I-19 | Nit | Environment variables named in `tasks.md`; PR-02 payload values given. |
| I-20 | Nit | `format:"json"`, skip-if-unchanged rule and leaf JSON-pointer table (`dev-xdl.md` §3). |
| I-21 | Nit | `install_from_launcher(..., policy_path: Path)`; content refusals → `UnavailableProvider`, argument-shape errors → `parser.error` (`design.md` §7.2). |
| I-22 | Nit | JUnit `type` for transport failures and NOT_RUN code source defined; `design.md` §7.12 points to the contract only. |
| I-23 | Nit | Mapper rule `sessionKind == session.kind` with `SESSION_KIND_MISMATCH`. |
| I-24 | Nit | `doctor` dependency rules (`cli.md` §5). |
| I-25 | Nit | OI-3 rule: any additional file found needs an amendment before editing. |

## Findings not fully closed
- D-14 (Nit): per-session attach identity is accepted as a residual risk rather than mechanically enforced.
- D-18 (Nit): no browser handoff; documented limitation only.
- C-09/OI-2: the v1.1 argv (two added `--tmpfs` mounts) has not been probed; NS-01 qualifies it at DX-T006.
- I-06: `d2f11311` is a placeholder until the M1 repair successor exists (OI-9); helper signatures are re-checked at DX-T003 step 0.
