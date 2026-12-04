# Dispositions — EGM cycle 1, round 2 → successor 2

Reports (retained unedited): `egm/reviews/cycle-1/round-2/{comprehension,design_critic,implementation_readiness}.md` (0/4/11, 1/5/13, 1/10/5). Every Blocker and Major is repaired by a design/spec change, not by rewording. Orchestrator facts and decisions applied: final Studio M1 base `ed193be7…` recording code `d2f11311…`; `$STUDIO_WT` defined; P8 recorded as run; D-01, D-02, D-03, D-04, D-05/D-06, I-01, I-02 decisions.

**Structural change behind several repairs (D-DX20).** Successor 1 edited files under `services/studio-api/src/xverse_studio/**` and re-pinned `xverse-xdl`. Both are part of the formal implementation inventory, so every DX change altered the formal `implementationDigest`/`installationDigest` and staled formal retirements (D-02, I-03). Successor 2 puts all Studio code in a separate top-level package `xverse_studio_dx` started by `xverse-studio-dx`. That launcher reuses `create_app`, installs the formal provider unchanged, mounts a DX router before the web catch-all, and mints the CLI session itself. No `SP/` file changes, there is no re-pin and no new XDL profile (the dev lane uses the registered experiment-lite profile with closed parameters). The formal identity is therefore byte-identical (FP-02).

## Comprehension

| ID | Sev | Change |
| --- | --- | --- |
| C-01 | Major | One statement of the bases everywhere: platform `e1eb2ca5164b07c7888577b224ff9194bfea7646`, Studio `ed193be7bfc261cb9b9dd70bedd66e8786f447ed` (records code `d2f11311cf6058de34a0d9e4f2f7fb9376d305d3`), verified with `git log` (`sources.md` §1, `design.md` §2.2/§3.1, `tasks.md` DX-T003 step 0, `START_HERE.md` gate 2, Studio README/tasks, both `traceability.json`). Removed all "SHA recorded later" / "when it exists" wording. `$STUDIO_WT`/`$PLATFORM_WT` defined in `design.md` §1 and `sources.md` header. |
| C-02 | Major | P8 (current argv incl. both `--tmpfs`) recorded as run in `design.md` §3.3, `sources.md` §5 (limits rewritten), `spec.md` §10 (P1–P8), `START_HERE.md`, OI-2. No "not yet probed" wording remains. |
| C-03 | Major | The count is now exact and small: four existing Studio files outside the formal inventory (`pyproject.toml`, `HardwareVerificationPanel.tsx`, `hardware.css`, `App.tsx`), listed in `design.md` §2.3 and `spec.md` §7. Allowlist regenerated: 73 paths (platform 14, Studio 59), with no `SP/` path. |
| C-04 | Major | One role model: the hardware engineer contributes committed HDK sources and the qualified M0 bundle and has no runtime presence; the host operator runs `build_hdk.py`, trust, policy, launch and retirement (`design.md` §2.1, `spec.md` §2). |
| C-05 | Nit | Vocabulary entries for `SP/`/`SDX/`/`DEV/`, STV/RV, S1/S2, A-002 (withdrawn), SDK, model tiers, v1.0/v1.1/v1.2 (`design.md` §1). |
| C-06 | Nit | "024 D03 single-apphost rule" entry now states it governs only the formal lane; the dev lane launches an owned `bwrap` (D-DX10). |
| C-07 | Nit | §7.7 states the lease arithmetic (3600 − startup − cleanup − margin ⇒ ≤ 3540) and labels the 300 s run wall bound as a product decision. |
| C-08 | Nit | Route table recounted: twelve endpoints, each on its own path, all under `/api/v1/dx` (`design.md` §7.6). |
| C-09 | Nit | DX1–DX3 marked descriptive. DX-AC06 belongs to DX2, and DX-AC12's Studio clause to DX3. M1-DX closes AC01–14, 16a–e and 17 (`design.md` §2.2, `acceptance.md`). |
| C-10 | Nit | DX4's 024 M2 dependency is stated as a scheduling gate with its reason (`design.md` §2.2, `junit-mapping.md`). |
| C-11 | Nit | `acceptance.md` taxonomy adds UNSUPPORTED (only AC09, counts only with recorded user acceptance) and NOT_RUN-expected (AC16d). |
| C-12 | Nit | `design.md` §14 lists the evidence fields inline (operative list in `tasks.md` Rules). |
| C-13 | Nit | File name kept for link stability; `design.md` §17 and the schema description state that it defines the `xverse.dx-session/1.0` projection including readiness. Partially addressed: no rename. |
| C-14 | Nit | Each decision D-DX01–D-DX20 has alternatives (`design.md` §5). |
| C-15 | Nit | Re-pin procedure withdrawn (no re-pin). No host-specific personal path remains in normative text (`sources.md` §6). |

## Design critic

| ID | Sev | Change |
| --- | --- | --- |
| D-01 | Blocker | New D-DX19 and contract `contracts/claim-retirement.md`. The dev lane uses the public SDK recovery API that exists at the unchanged pin `ba3439a7…` (`inspect_recovery` → `HostRecoveryPermit` → `retire_released`, `recovery_status`; `sources.md` §1 records the file hash). It is exposed as an explicit plan/apply maintenance operation: routes `/api/v1/dx/maintenance/retirements/plans[/{id}[/apply]]` with a fingerprint, 300 s expiry and permit construction, plus CLI `xverse-dx maintenance retire-released --plan/--apply`. Owner states: `available`, `retirement-required` (`RTL_DEV_RETIREMENT_REQUIRED`) and `fenced` (`RTL_DEV_OWNER_RECOVERY_REQUIRED` for predecessors without released cleanup). Receipts are recorded as Studio records. The binding identity is defined in §2–§3 of the contract. The dev `installationDigest` v2.0 excludes policy and trust bytes/paths, so policy edits do not stale receipts (RT-03, PH-04). Kernel/code changes do stale them, and the plan re-retires them (RT-04, OI-8). Capacity is never restored, so `design.md` §11 is recomputed. Acceptance: new DX-AC17 "restart → retire → new dev session" (RT-01…RT-03, RT-06…RT-08, L-17). Formal lane: allocated follow-up FU-1 (`claim-retirement.md` §7, `design.md` §7.8/§16), because providing that surface would require 024/002 edits. |
| D-02 | Major | (a) Formal identity: D-DX20 as above. FP-02 checks the formal `implementationDigest` against a step-0 record and the formal `installationDigest` plus readiness/fence facts on the same retained data root for `xverse-studio` vs `xverse-studio-dx`. BD-01…BD-03 guard the boundary (DX-AC01). (b) `test`: refuses early unless the formal readiness `resources` and `ownership` are `available` and remaining capacity is ≥ 2 (`DX_TEST_FORMAL_UNAVAILABLE` when fenced, because capacity is then not trusted; `DX_TEST_FORMAL_CAPACITY` otherwise). It consumes "at most two" claims under stable keys (`junit-mapping.md` §0, D-DX18, JU-12, JU-14). |
| D-03 | Major | `.repl` files are stated to be interpreted by Renode (D-DX04). Both are pinned to the reviewed digests in `SDX/reference_contract.py` (`sources.md` §1). Builder step 6 refuses with `HDK_PLATFORM_UNREVIEWED` (T3-9), enrollment check 8 with `DX_HDK_PLATFORM_UNREVIEWED` (PH-14), and `cpu-prepare` re-checks them. The manifest schema pins both digests (`hdk.md`, `hdk-manifest.schema.json`). |
| D-04 | Major | `debug-session.md` §6.3 rewritten: strict grammar for `m/M/x/X` (anything else starting with these letters is refused, so the filter fails closed), 32-bit normalization (`a ≥ 2³²`, `n ≥ 2³²`, `a+n > 2³²` refused), a single writer lock for all client-socket writes, NAK (`-`) after an injected reply resends it, a 16 KiB packet bound, the no-ack mode rule, and a differential subset note against the Renode 1.17 stub. Tests MM-06…MM-08 (MM-08 is a ≥ 200-input differential corpus). The filter is a plain-Python constant `RSP_FILTER_SOURCE` executed under CPython by the tests. |
| D-05 | Major | `cli.md` §6: `pending.json` stores `sessionInputsDigest`, and adoption requires firmware, kind and session inputs to be equal (so an `allow` session is never adopted by `refuse`; CL-21). Definitive non-2xx refusals delete `pending.json` (CL-20). Only transport ambiguity keeps it. The replay is bounded to one attempt. `session.json` is written immediately after 2xx with `phase:"starting"`, so an interrupted wait is stopped on the next invocation (CL-22). |
| D-06 | Major | `local-client-credential.md` rewritten: the session is minted by the launcher (no exchange route), valid 24 h, rotated every 12 h keeping current and previous (≤ 2 live), issued digests purged at start and at stop, CLI re-reads the file once on 401 (LC-07, LC-08, LC-10, LC-16, CL-17). Claims corrected in `design.md` §11 ("CLI sessions ≤ 2 live"). |
| D-07 | Nit | Thread-lifetime invariant is normative (`debug-session.md` §3; NS-10 now 60 s with `lease-expired`). |
| D-08 | Nit | `design.md` §11 row "Project revisions" (one `mutate` per F5 with changed inputs, none when unchanged; DP-07); retirement through the retention service. |
| D-09 | Nit | P8 consistent everywhere (see C-02). |
| D-10 | Nit | `cli.md` §3.1: every other HTTP status (405, 415, 426, 428, …) maps to 4 with `details.serverCode`. The test enumerates codes from all contracts and asserts the fallback. |
| D-11 | Nit | System Control Space region removed from `postAttachCommands` with a justification (SysTick COUNTFLAG clears on read); template, `ide-templates.md`, `design.md` §7.9 updated. |
| D-12 | Nit | Clocking model stated as unknown (OI-6). New PA-05 witness (probe-delay build) classifies transaction- vs time-driven and records the result, and the pause limitation text follows it. |
| D-13 | Nit | `elf-admission.md` §5 and D-DX17 state that the existing retention apply removes the Studio run directory; dev Argus sources under `<RR>` are kept (FR-07). |
| D-14 | Nit | `test` records the Scenario case leaves and restores them in `finally` with a revision-checked PUT (JU-15). |
| D-15 | Nit | `k`/`vKill` are not relayed: ack, then close → `debugger-detached`. `R`/`vRun` are refused. `D` is relayed, then the connection closes → `debugger-detached` (`debug-session.md` §6.3; MM-07; AC11 (j)). |
| D-16 | Nit | See C-15. |
| D-17 | Nit | `config.json` is validated on every read: regular file, owner euid, mode 0600, not tracked by git, exact schema; otherwise `DX_CONFIG_UNSAFE` (`cli.md` §4; CL-23; `design.md` §8). |
| D-18 | Nit | `design.md` §8 restates the `--local-client` delta as a convenience, not a new capability (a same-UID process can already write `studio.sqlite`). |
| D-19 | Nit | The dev descriptor is constant for the launcher's lifetime, and fence/retirement states never change it (`claim-retirement.md` §4, `design.md` §3.2). XS-06 shows that a dev fence or failed session never makes a formal preflight stale (AC13 (f)). |

## Implementation readiness

| ID | Sev | Change |
| --- | --- | --- |
| I-01 | Blocker | `--local-client` and `LocalClientIssuer` moved into DX-T004 (`tasks.md`, `implementation-files.json`, both traceability files). DX-T004 tests that need a CLI session (FP-02 phase C, SC-02, LC) and the DX-T006 native tests (NS-17) use it. |
| I-02 | Major | Schema copies `SDX/schemas/{dev-policy,hdk-trust,hdk-manifest,dev-session-parameters,debug-readiness,cli-output}.schema.json` are allowlisted (DX-T004), with byte equality checked by SCH-01 against `$DX_PLATFORM_CONTRACTS`. |
| I-03 | Major | FP-02 redefined so it is neither a tautology nor always failing: (1) formal `implementationDigest` vs a step-0 record made before any DX file exists; (2) the formal `installationDigest` and readiness on the same retained data root under `xverse-studio` and `xverse-studio-dx`, so the host binding of the data root is equal by construction. |
| I-04 | Major | MM-03 uses `*(unsigned(*)[7])0x40000000`, which needs no debug type (`debug-session.md` §8). |
| I-05 | Major | `hdk.md` §6.4 defines the `LICENSE-NOTICES.md` grammar (4 sections, SPDX line each; Verilator `LGPL-3.0-only OR Artistic-2.0` from `verilated.h`, recorded in `sources.md` §6). New refusal `HDK_NOTICES_INVALID` (T3-10). The schema requires exactly 4 notices. |
| I-06 | Major | `design.md` §7.2 defines the dev `hostBindingDigest` preimage and `HdkEnrollment.verify_current()` (ordered re-checks), and the installation identity v2.0 preimage. |
| I-07 | Major | The blueprint is removed. `contracts/dev-xdl.md` gives the five resources as exact edits E1–E8 of the 024 templates, the token values, the `dev_xdl.py` functions and the mapper rules. DP-01 compares `documents()` with that derivation. |
| I-08 | Major | DX-T011 edits no HDK roster file (guide only, in the Studio repository). The HDK README is created at DX-T003 only (allowlist task list). |
| I-09 | Major | FR-08 (`maxAdmittedFirmware=3` → 4th admission `DX_FIRMWARE_STORE_FULL` → prune → 201) is in DX-AC16c. |
| I-10 | Major | `debug-session.md` §7.2: `result-invalid` maps to `DX_READY_INVALID`, `DX_ATTACH_INVALID` or `DX_OBSERVATION_INVALID` by marker. A new `startup-failed` row maps to `DX_STALE_MARKER` or `DX_STARTUP_REFUSED`. Schema enums updated. |
| I-11 | Major | DX-T008 is frontend only: `DeveloperSessionPanel.tsx` and `dxApi.ts` are new, and three existing UI files are modified. The UI-10 test (`tests/contract/test_dx_ui_types.py`) checks the TS types against the schema copies. No backend file belongs to DX-T008. |
| I-12 | Nit | Obsolete: with D-DX20, no existing test or script is edited. |
| I-13 | Nit | Dangling test replaced by NS-16/E-20 (`elf-admission.md`). |
| I-14 | Nit | URI rules stated (`dev-xdl.md` §2). `evidence.sourceId`/`status` rows and provenance field sources added (`evidence-dev.md`). Repository root rule (`hdk.md`, `tasks.md`). Sample targets are in `ALL` (`tasks.md` DX-T003). |
| I-15 | Nit | PH-16…PH-19, E-21…E-24 and T3-10 added. The successor-1 flags `--local-client-ttl`/`--local-client-max-sessions` no longer exist; all launcher messages are verbatim in `design.md` §7.2 and tested by LA-01. |
| I-16 | Nit | `cli.md` §7 harness: an HTTP proxy rewriting Host/Origin plus a credential file pointing at the proxy; a fault binding installed in `installed_providers` of an in-process DX app; a fixture-written `config.json`. JU-11 is an automated native test that fails when its prerequisites are absent. DP-03 sets ownership to `unknown` ("not-installed"). |

## Traceability

`implementation-files.json` and both `traceability.json` were regenerated. Each acceptance row's test IDs are parsed from `acceptance.md`, and every declared case ID (LA, BD, SC, SCH, LC, PH, E, FR, DP, FP, XS, OW, RT, TT, MM, NS, IS, PA, EV, CL, IT, UI, JU, T3, SW) is witnessed by at least one acceptance case (generator check: none missing, none undeclared). The REF-002 dispositions are unchanged: 227 selected IDs, all `needs_clarification`.

## Not fully closed (recorded, not hidden)

- **FU-1:** there is no formal-lane retirement surface. After a restart, the formal owner stays fenced until a 024/002 amendment provides one; `xverse-dx test` refuses (`DX_TEST_FORMAL_UNAVAILABLE`) rather than misreport.
- **OI-11:** mounting the DX router depends on the pinned FastAPI/Starlette route-list behavior (SC-01…SC-03).
- **OI-8:** kernel or DX upgrades stale dev receipts. They can be re-retired up to the SDK's 8 receipts per claim; after that a new runtime root is needed.
- **C-13:** the schema file is not renamed.
- **Accepted residuals unchanged from round 1:** second-F5 attach race (D-DX11) and no browser sign-in handoff (the CLI never mints browser logins).
