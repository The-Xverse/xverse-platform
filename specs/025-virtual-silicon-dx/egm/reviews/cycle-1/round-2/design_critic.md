# Design Critic Goldfish — DX cycle 1 round 2

Mode: REVIEW. Target: frozen `reviews/DX/cycle-1/round-2/target/` (platform 025 + Studio 003 allocation). Standard: `feature-spec-standard.md`. Read-only context: addendum `packages/vsdx/xverse-dx/`, platform worktree `platform-024` (`fb5b95a3a`+), Studio worktree `studio-002` at `d2f11311`. No `egm/` directory, prior report, or disposition was read.

Abbreviations: `T/` = `target/platform/025-virtual-silicon-dx/`; `S/` = `studio-002/services/studio-api/src/xverse_studio/`; `PX/` = `platform-024/src/xverse/maestro/execution/`.

---

## Blocker

### DXC1R2-D-01 — After any Studio restart the dev lane cannot start a session. The design never deals with the SDK's predecessor-claim rule.
- **Severity:** Blocker
- **Location:** `T/design.md` §5 D-DX13 (l.191), §7.7 (l.263–265), §11 (l.318), §4.1 step 4 (l.163), §7.11 (l.279), §12 (l.336); `T/contracts/debug-session.md` §10.5; `T/acceptance.md` DX-AC14, DX-AC16b/c; `T/tasks.md` OW-01..04.
- **Evidence (actual code):**
  - `PX/runtime.py::start` (l.331–341): "A predecessor process's claim does not carry its original resource handles. Do not grant new activation while any such run is unknown." … `foreign = [key for key in root_claims(self) if self._claim_path(key) not in known_claims]` … `if any(not verified(self, key) for key in foreign): raise ExecutionInputError('MPX-ORIGINAL-OWNERSHIP-UNAVAILABLE')`. After a restart, every earlier claim in the service root counts as foreign. `verified()` (`PX/recovery.py` l.660–674) is true only when a public retirement receipt exists.
  - The formal provider states this outright (`S/providers/renode_verilator/adapter.py` l.77–78): "After a backend restart, earlier claims fence new runs until each is retired by explicit host maintenance through the public SDK recovery retirement; M1 has no Studio surface for it and capacity is never restored." The formal owner also fences at construction with `PRIOR_CLAIMS_NOT_RETIRED` (`owner.py::_recognize_retirements`).
- **Design text:** D-DX13 says only "When full, refusal `RTL_DEV_RUN_ROOT_FULL`; capacity is restored only by the operator explicitly choosing a new `runtimeRootName`". §11 estimates "Dev claims per runtime root 128 ≈ 3 working days". §10.5 maps `MPX-ORIGINAL-OWNERSHIP-UNAVAILABLE → RTL_DEV_OWNER_RECOVERY_REQUIRED` but never says when this happens. The design itself requires restarts in several places: policy edits ("Read once at launcher start; any change requires a restart", `dev-policy.schema.json`), root rename, "a developer who never signed in must restart Studio" (§7.11), rollback (§12), and every workstation reboot.
- **Consequence:** The first session started after any clean restart with the same `runtimeRootName` is refused. The design names no maintenance operation that clears this: §12 only says "a fenced dev owner requires inspection … as for formal owners", and no route or CLI calls `retire_released`. In practice the operator must pick a new runtime root at every launch. That makes the capacity analysis, the `doctor`/panel "remaining capacity" figure and DX-FR-014's "daily loop" claims wrong. There is a second trap: retirement receipts are bound to `binding_digest`, which includes each provider's `installationDigest` (`PX/recovery.py` l.216–230). The dev `installationDigest` includes `policyDigest` and `implementationDigest` (§7.2), so any retirement made before a policy edit or DX upgrade goes stale afterwards (`RETIREMENT-STALE`). No acceptance case covers "clean stop → restart → new dev session". DX-AC14/EV-02 test only historical reads, NS-17 tests only the `attempted`-claim fence, and OW-01 tests only renaming the root.
- **Recommendation:** Choose and specify one mechanism, with an alternatives entry:
  - (a) A host-maintenance route plus `xverse-dx maintenance retire-released (--plan|--apply)` that calls `PublicExecutionService.retire_released(inspection, HostRecoveryPermit)` for released prior claims under the *current* binding. Document that it never restores the 128 claims, and spell out how a policy or implementation change makes earlier receipts stale.
  - (b) An explicit per-launch root rule (the launcher refuses `--dx-*` when the chosen root already holds claims, with a remediation message), and recompute §11 on that basis.
  
  Either way, add OW and NS cases plus an acceptance clause: clean shutdown → restart → `xverse-dx run` succeeds (or fails with the documented code and remediation). Correct §11, D-DX13 and the release-guide scope in DX-T011.

---

## Major

### DXC1R2-D-02 — The recurring change to the formal `installationDigest` and the `xverse-dx test` claim budget have unexamined effects on the formal lane
- **Severity:** Major
- **Location:** `T/design.md` §2.3 "Consequences that are not edits" (l.85), D-DX18 (l.196), §11 (l.319); `T/contracts/junit-mapping.md` §0; `T/acceptance.md` DX-AC01, DX-AC15.
- **Evidence:**
  - §2.3: "every DX change … yields a new formal `installationDigest`. Trust records, receipts, bundles and retained M0/M1 evidence are unaffected."
  - SDK retirement verification compares `recoveryBindingDigest` against `binding_digest(service)`, which includes `(provider_id, installation_digest)` (`PX/recovery.py` l.219–227, l.671). Every formal retirement created on an existing data root therefore becomes `RETIREMENT-STALE` once DX is installed or updated. The formal owner then fences with `PRIOR_CLAIMS_NOT_RETIRED`.
  - Independently of DX, formal `test` on any data root that has been restarted is fenced by the same predecessor rule as D-01.
  - The capacity pre-check reads `resources.facts.executionCapacity.remaining`. When the formal owner is fenced, `adapter.readiness` keeps its default `capacity = self.execution_capacity(0)` (i.e. `remaining: 128`) because `claims_used()` raises (`S/providers/renode_verilator/adapter.py` around l.246–253). So the D-DX18 guard passes, and every case is then reported `skipped`.
  - D-DX18 says "consumes exactly two formal claims". A start that writes a claim and then fails, followed by a fresh key, can consume more.
- **Consequence:** The claim "formal behavior preserved" (DX-FR-001/013) is checked only on a fresh launch (DX-AC01, FP-01/02). It is not checked on a data root with prior formal claims or retirements, which is exactly where DX's identity change bites. For local use (not CI), `test` gives a misleading capacity answer and fails as all-skipped after any restart.
- **Recommendation:**
  - Extend the §2.3 consequence analysis to cover SDK recovery bindings and retirements, historical rerun (024 STV-T009), and comparison.
  - Add an FP/AC case: a pre-DX data root with released formal claims (with and without retirements) → restart with DX → the documented formal outcome.
  - In `test`, refuse early on `resources.status == blocked` or `ownership != available` (not only on capacity), with a distinct code.
  - Reword "exactly two" to "at most two per invocation under stable keys".
  - State plainly that `test` is for disposable or freshly launched data roots.

### DXC1R2-D-03 — The HDK is not "data only": `.repl` files are interpreted by Renode, and Studio's hard-coded map and aperture are not tied to them
- **Severity:** Major
- **Location:** `T/contracts/hdk.md` §1 (l.7), §7; `T/design.md` D-DX04 (l.182), D-DX16 (l.194), §17 item 14; `T/spec.md` DX-FR-002.
- **Evidence:**
  - `hdk.md` §1: "it contains **no script, template or command**: nothing in the HDK is executed or interpreted, except … `model/libVtop.so`".
  - D-DX16: "the HDK cannot change GDB isolation or MMIO behavior".
  - The roster ships `platform/platform.repl` and `platform-no-irq.repl`, which Renode loads through `machine LoadPlatformDescription @%%PLATFORM_PATH%%` (`debug-session.md` §6.1). The Renode platform-description language is interpreted and can carry executable content (Python peripherals with inline or file scripts, `init` blocks that run monitor commands, `using` includes). It also defines the memory map.
  - Enrollment (§7) checks only digests, layout and schema. Nothing checks the `.repl` content or ties it to the constants that Studio code hard-codes: the ELF rules' ROM/RAM/MAILBOX (`elf-admission.md` §3), the aperture bounds `1073741824/1073742080` in the forwarder, and the `mem` allow-list in the IDE template.
  - Trust and policy admit up to 4 HDK releases and versions (`hdk-trust.schema.json` `maxItems: 4`).
- **Consequence:** An operator-trusted HDK v1.x from a hardware engineer can map the IP elsewhere, or add code or monitor actions. The MMIO filter and region list would then guard the wrong range, and the ELF rules would validate against the wrong map, all while the documents say the HDK cannot affect these things. That misleads the operator's trust decision, which is the only control in D-DX04.
- **Recommendation:** Do one of the following:
  - Pin the two platform files to Studio-known digests: equality with the formal-enrolled bundle members, or with digests recorded in `provenance/build-receipt.json` and cross-checked against `derivedFrom.buildReceiptDigest`.
  - Or parse the `.repl` against a closed grammar: only the five reference peripherals at their exact addresses and sizes; no `init`, `Python`, `script`, `filename` or `using`.
  
  Correct the §1, D-DX04 and D-DX16 wording, and add PH tests (modified `.repl` → refused; moved aperture → refused).

### DXC1R2-D-04 — The RSP filter fails open on parse failure and does not normalize addresses
- **Severity:** Major
- **Location:** `T/contracts/debug-session.md` §6.3 (l.103–108), §8 MM-06; `T/design.md` D-DX06, §7.9; `T/spec.md` DX-FR-008.
- **Evidence:**
  - §6.3: "If parsing fails, the packet is relayed unchanged (the stub answers with its own error)."
  - Only a strict-hex `<addr>,<len>` form is described. There is no rule for addresses ≥ 2³², for `addr+len` wrap-around, or for any spelling that Renode 1.17's stub parser accepts but the forwarder rejects (prefixes, whitespace, case).
  - DX-FR-008 promises that the forwarder "refuses aperture memory packets", and §7.9 calls the guarantee enforced.
  - The injected `+`/`$E01#a6` is written to the client socket from the client→stub pump while the stub→client pump also writes, and no single-writer rule is stated.
  - A client `-` (NAK) after an injected reply is relayed to the stub, which would retransmit an unrelated packet.
- **Consequence:** Whether layer 2 holds depends on the forwarder and the stub parsing identically, and that is neither specified nor tested. Fail-open is the wrong default for the only layer that does not rely on GDB settings. Concurrent writers can corrupt framing.
- **Recommendation:**
  - For `m/M/x/X`, refuse (`E01`) any packet that does not parse strictly.
  - Reject `addr ≥ 2³²` or `addr+len > 2³²`.
  - Serialize all writes to the client socket behind one lock.
  - Handle a client `-` after an injected reply by re-sending the injected reply.
  - Add these cases to MM-06, plus a differential check against the pinned stub's parser, recorded from source inspection of Renode 1.17.

### DXC1R2-D-05 — The `pending.json` and handle lifecycle has gaps: it can stall, adopt the wrong session, or orphan a run
- **Severity:** Major
- **Location:** `T/contracts/cli.md` §5 `debug` (l.68–74), §6 (l.91–99); `cli-output.schema.json` `$defs.workspacePending`; `T/spec.md` DX-FR-004 ("idempotent and non-wedging retries").
- **Evidence and gaps:**
  1. **Definitive refusals.** "`pending.json` … deleted immediately after a 2xx response". A definitive non-2xx on the original `POST /runs` is not covered: `RTL_DEV_OWNER_BUSY`, `RESOURCE_BUSY` (cap 4, `S/runs/service.py` l.585), `PREFLIGHT_STALE`, or a 422 policy refusal. Step 4 of the replay handles only "`PREFLIGHT_STALE`, `ADMISSION_REJECTED`, 404 → continue fresh". The outcome of a replay that returns any other refusal (e.g. busy) is unspecified, so the next invocations can keep replaying and failing.
  2. **Adoption checks too little.** Step 2 adopts an active run when "`pending.firmwareSha256` equals … and `sessionKind` equals". The schema stores no session parameters, so a pending run started with `mmioDebuggerReads: "allow"` (or another lease, attach timeout, virtual duration or wall time) is adopted by an invocation that asked for `refuse`. That defeats DX-FR-008's "explicit opt-in" for *this* session.
  3. **Orphaned runs.** For `debug`, `session.json` is written only at step 6 (after ready) and `pending.json` is deleted right after the 2xx. If the CLI is interrupted (SIGINT behavior §2) or exits with `DX_READY_TIMEOUT` between the 2xx and ready, no record of the active run remains. The next F5 gets `RTL_DEV_OWNER_BUSY` (one session per Studio) until attach-timeout (default 120 s, up to 600 s). `run` writes its handle "while polling", so the two commands behave differently.
- **Recommendation:**
  - Add `sessionParametersDigest` (or the full `session` object) to `workspacePending` and require equality for adoption.
  - Delete `pending.json` on any definitive non-2xx, keeping it only for transport ambiguity. Specify the replay outcome for every refusal class: busy/policy → delete and exit with the code.
  - Write `session.json` (state `starting`) immediately after the 2xx for `debug` as well, so the next invocation's step-1 logic can stop the run.
  - Add CL cases for each of these.

### DXC1R2-D-06 — CLI session lifetime versus wait bounds; the "per-start rotation" and "bounded sessions" claims are inaccurate
- **Severity:** Major
- **Location:** `T/contracts/local-client-credential.md` §3 (l.30), §4.1 steps 3–5, §5 (l.61); `T/design.md` §7.2 table (l.233), §8 (l.289); `T/contracts/cli.md` §2, §5 `run`/`test`.
- **Evidence:**
  - TTL is configurable from 60 to 3600 s (`--local-client-ttl`), and on 401 "one re-exchange, then `DX_AUTH_FAILED` exit 4". But `run` polls for up to `W + 30` = 330 s and `test` for up to 2 × 90 s plus setup. With TTL 60, a supported `run --wall-seconds 300` loses its session twice and exits 4 while the run carries on. Eviction under concurrency (`max_live_sessions` can be 1) causes the same failure. LC-17 and CL-17 test only sequential use.
  - `issued` is in memory only ("`issued: OrderedDict[session_digest → expiresAt]`"), while session records persist in `studio.sqlite` (`S/api/app.py` l.326–333; `store.put("session", …)`). After a restart, CLI sessions from the previous launch stay valid until their `expiresAt`. They are not counted toward the bound, not purged by step 3, and get 404 on `DELETE` ("Otherwise … respond 404"). "Rotation: a new secret … per launcher start" therefore does not revoke existing CLI sessions.
- **Recommendation:**
  - Re-exchange whenever an unexpired-in-time call gets 401 (bounded by a count per command), or require `ttl ≥` the maximum CLI wait (≥ 360 s) and validate this at launch.
  - At `publish()`, purge every stored session record created by a previous launcher instance (tag records, e.g. with `issuer: local-client`, using a shape change that `valid_session` already rejects, or keep a separate kind), or document the survival explicitly.
  - Add LC cases: TTL 60 with a long poll; concurrent exchanges at `max=1`; restart with an old cookie.

---

## Nit

### DXC1R2-D-07 — PDEATHSIG is per thread; the invariant is only implied
- **Location:** `T/contracts/debug-session.md` §3 `cpu-start` ("launch on the backend-task thread"), §9 NS-10.
- **Issue:** `--die-with-parent` fires when the thread that called `Popen` exits (`FixedProcessInstallation.launch` uses `subprocess.Popen`, `PX/process.py`).
- **Recommendation:** State as a normative invariant that the launching thread lives until cleanup completes. Extend NS-10 from 5 s to a lease longer than any SDK or worker thread recycle interval, e.g. NS-05's 60 s.

### DXC1R2-D-08 — Project revisions grow with every F5, and this is not in §11 or covered by maintenance
- **Location:** `T/contracts/dev-xdl.md` §3; `cli.md` `prepare`/`debug`.
- **Issue:** Each new ELF makes 2–3 committed project revisions (Deployment, Scenario firmware, Scenario `session`). Each revision is a full directory plus a history seal (`S/projects/service.py` l.238–289). That is roughly 100 revisions per day under the §11 assumption, with no bound, contrary to DX-FR-010's "bound … stores". Frequent revision bumps also give a concurrent browser editor 412s.
- **Recommendation:** Coalesce into one Scenario write where possible, and list revision growth and its maintenance in §11.

### DXC1R2-D-09 — Probe P8 status is inconsistent across documents
- **Location:** `T/sources.md` §5; `T/design.md` §3.3; `T/START_HERE.md` vs. `T/design.md` §16 OI-2.
- **Issue:** `sources.md` §5 says "the v1.1 argv … is not yet probed", and §3.3/START_HERE list P1–P7. OI-2 cites P8, and `probe-summary.json` contains `P8-argv-v11`.
- **Recommendation:** Reconcile the documents.

### DXC1R2-D-10 — The "total" code table is not total
- **Location:** `T/contracts/cli.md` §3.1.
- **Issue:** The fallback mapping covers 400/401/403/404/409/412/413/422/429/5xx but not statuses Studio actually returns: 426 `API_VERSION_INCOMPATIBLE`, 428 `IDEMPOTENCY_REQUIRED` (`S/storage/core.py` l.169–173), 405, 415.
- **Recommendation:** Add a default row for these statuses (e.g. any other 4xx → 4) and include them in `test_code_table_is_total`.

### DXC1R2-D-11 — The System Control Space region is admitted without justification
- **Location:** `T/contracts/ide-templates.md` §2 `postAttachCommands`; D-DX06.
- **Issue:** `mem 0xe0000000 0xe0100000 rw` allows debugger reads of the whole SCS. The addendum's DX-FR-008 lists read-to-clear registers in general, not only the IP. Read-sensitive SCS registers (e.g. SysTick CSR COUNTFLAG) are not discussed.
- **Recommendation:** Narrow the region to the NVIC/SCB ranges GDB actually needs, or record why the reference model's SCS reads have no side effects.

### DXC1R2-D-12 — The pause oracle assumes an RTL clocking model that is not stated
- **Location:** `T/contracts/debug-session.md` §8 PA-01..03; P4.
- **Issue:** P4 found that "each debugger APB read advances the RTL clock", which suggests the RTL advances per bus transaction. If so, `P_halt == P_base1` holds trivially and says nothing about how virtual time and RTL time are coupled.
- **Recommendation:** Document the co-simulation clocking model (`frequency`/`limitBuffer`) and add a witness that tells transaction-driven and time-driven progress apart.

### DXC1R2-D-13 — The retention service does delete bytes
- **Location:** `T/design.md` D-DX17; `T/contracts/elf-admission.md` §5; `T/sources.md` §6.
- **Issue:** The documents say the service "never deletes bytes". In fact retention apply runs `shutil.rmtree` on the Studio run directory (`S/retention/service.py` ~l.709–715), which removes the dev run's report and state files.
- **Recommendation:** Correct the rationale, and state what a retired dev run loses versus what stays under `<RR>`.

### DXC1R2-D-14 — `xverse-dx test` changes the user's formal project and does not restore it
- **Location:** `T/contracts/junit-mapping.md` §2.
- **Issue:** Two Scenario PUTs per invocation leave the project on `irq-disconnected`, so a later browser run executes the negative case.
- **Recommendation:** Restore the original leaves in a `finally` (revision-checked), or require a dedicated test project, and state the side effect.

### DXC1R2-D-15 — RSP `k`/`D` handling is unspecified
- **Location:** `T/contracts/debug-session.md` §6.3, §7.2.
- **Issue:** `k` (kill) is "relayed unchanged". If the Renode stub ends emulation on `k`, the session is classified `unexpected-exit`/`failed`, not as a user detach.
- **Recommendation:** Specify the forwarder's handling of `k`/`D` and the resulting stop reason.

### DXC1R2-D-16 — Host-specific personal path in a normative procedure
- **Location:** `T/design.md` §7.1.
- **Issue:** `GIT_CONFIG_VALUE_0=…` is shown with `url.file://<HOME>/xverse-platform.insteadOf`.
- **Recommendation:** Use a placeholder (`$PLATFORM_WT`), for public safety and portability.

### DXC1R2-D-17 — `config.json` is a trust input but is not checked on read
- **Location:** `T/contracts/cli.md` §4 (config.json mode 0600).
- **Issue:** The CLI takes `dataDir` and `workspaceKey` from the workspace file but does not check its owner or mode on read. A cloned repository can force-add `.xverse-dx/config.json`, since `.gitignore` does not stop a tracked file.
- **Recommendation:** Validate owner euid, mode 0600 and that the file is not tracked by git, or refuse with `DX_WORKSPACE_INVALID`.

### DXC1R2-D-18 — The threat-delta analysis is inaccurate
- **Location:** `T/design.md` §8 (l.289); `local-client-credential.md` §2.
- **Issue:** The text says that before this feature "a same-user process usually could not mint a Studio session". A same-user process can already insert a `session` record into the user-writable `studio.sqlite`.
- **Recommendation:** Restate the delta as convenience rather than a new capability. This is consistent with the stated same-UID model.

### DXC1R2-D-19 — The global capability digest couples the two lanes
- **Location:** `T/contracts/debug-session.md` §2; `S/runs/service.py` l.155–156.
- **Issue:** `capability_digest = digest(all provider descriptors)`, and `Runs.start` refuses with `PREFLIGHT_STALE` when it changes. Any live or dynamic field in the dev descriptor (availability on fence, a re-measured `installationDigest`) would invalidate formal preflights, including in the middle of a `test` suite.
- **Recommendation:** State that the dev descriptor is constant for the launcher's lifetime, and test that a dev fence or failed session does not make a formal preflight stale.

---

## Standard-compliance notes (no separate finding)
Problem, goals/non-goals, architecture, per-decision alternatives, risks (§16), failure semantics, limits, compatibility and rollback are all present. The alternatives for D-DX13 do not consider the SDK's own retirement mechanism (D-01). The risk table does not list the restart fence, retirement staleness, or `.repl` interpretation (D-01..D-03).

## Counts
- Blocker: 1
- Major: 5
- Nit: 13
- Total: 19
