# EGM review — Design Critic Goldfish — DX cycle 1, round 1

- **Mode:** REVIEW (document audit), persona `agents/design_critic.md`, standard `resources/document_standards/feature-spec-standard.md`.
- **Target (frozen, read-only):** `reviews/DX/cycle-1/round-1/target/` — platform `025-virtual-silicon-dx/` (START_HERE, spec, design, contracts/*, tasks, acceptance, implementation-files.json, traceability.json, sources, probe-summary.json) and Studio `003-virtual-silicon-dx/` allocation.
- **Requirements input:** addendum `packages/vsdx/xverse-dx/` (D-DX01..07, DX-FR-001..014, contracts.md, acceptance, tasks, review-status).
- **Read-only context consulted:** platform `src/xverse/maestro/execution/{process,permissions}.py`, `specs/024-rtl-verification-studio/design_draft.md`; Studio `api/app.py`, `api/advanced.py`, `host/recovery.py`, `runs/service.py`, `providers/backend_task.py`, `storage/core.py`, `security/session.py`, `assertions/evidence.py`, `campaigns/mapping.py`, `hardware_verification/reader.py`.
- **Context isolation:** no chat history and no other reviewer report was read.
- Paths below are relative to `target/platform/025-virtual-silicon-dx/` unless prefixed.

## Overall assessment

The package meets the shape the standard asks for: problem, actors, goals and non-goals, architecture and data flow, decisions with alternatives (D-DX01..05, 08..13), threat model, closed failure vocabularies, limits, risks and open items, and an honest maturity statement. The lane separation holds. The formal admission, receipt, trust and `hardware-result` refusal stay unchanged, and I found no path that loosens 024 or turns a developer run into a formal one. The ownership design is sound in principle. It uses bwrap as the pidfd-owned child, PID-namespace teardown, and a long-lived launching thread for the `PR_SET_PDEATHSIG` thread semantics. The source confirms that `BackendTask` runs on a dedicated thread that lives for the whole task.

The weak points are in the daily-loop operability and in a few security and safety claims stronger than the mechanism behind them:
- The developer loop can wedge on its own state: CLI sessions run out, a stale `pending.json` keeps being replayed, and the session epochs and firmware store fill up with no supported way to recover.
- The MMIO-safety requirement rests on leaving settings out, which does not stop the IDE from reading the IP aperture by itself.
- The script that implements the security behavior of the GDB endpoint ships as HDK content, which the addendum forbids.
- The formal JUnit regression is coupled to the developer lane, and it hits the formal lane's lifetime cap of 128 claims.
- The socket witness after cleanup can race the asynchronous teardown and fence the owner.

I found no Blocker. Each issue can be repaired inside the current architecture.

## Findings

### DXC1R1-D-01 — Major — The HDK ships executable session scripts that carry security-critical behavior, which contradicts the addendum
- **Location:** `contracts/hdk.md` §2, §4 (roster rows `session-template-*`, line "No startup script, command string or executable other than `libVtop.so` exists in the HDK"), §6; `contracts/debug-session.md` §6; `design.md` §6.8; addendum `specs/virtual-silicon-dx/contracts.md` §2.
- **Evidence:** The addendum says: "Fixed roster for first reference; no startup scripts/command strings from archive executed." The HDK roster nevertheless contains `templates/dev-debug.resc.in`, `dev-run.resc.in` and `dev-session.py.in`. Studio renders them, and Renode then executes them: the `.resc` runs monitor commands including `machine StartGdbServer 3333 false`, and the `.py` is IronPython with full .NET access. That IronPython script is the only code that:
  - binds the socket and runs `File.SetUnixFileMode(path, UserRead|UserWrite)` (the 0600 guarantee);
  - enforces single-client behavior ("every later accepted connection is closed immediately");
  - publishes `ready.json`/`attach.json`, which drive lifecycle intents;
  - limits Studio-side reads to the four RAM words (the DX-FR-008 guarantee).

  `hdk.md` §4 states the opposite: "No startup script … other than `libVtop.so` exists in the HDK". The static guard tests TT-1..TT-5 run on the platform source tree under `examples/rtl-cosim/virtual-hdk/...`, not on the bytes of whatever HDK an operator trusts. Any future HDK release trusted by an operator can therefore change the GDB isolation and MMIO behavior without touching Studio's `implementationDigest` or any reviewed code.
- **Recommendation:** Move the three templates into the dev provider package, so their bytes are covered by `implementationDigest`, the architecture check and TT-1..TT-5. Keep the HDK as data only: model, platform descriptions, header, provenance, docs. If the templates must stay in the HDK, Studio should pin their expected digests independently of the HDK trust record and refuse any HDK whose templates differ. Either way, record the deviation from the addendum as a reinterpretation in `design.md` §16 and correct `hdk.md` §4.

### DXC1R1-D-02 — Major — DX-FR-008 ("no automatic debugger read of the IP aperture") is claimed but not enforced
- **Location:** `spec.md` DX-FR-008; `design.md` D-DX06 and §6.9 ("MMIO"); `contracts/ide-templates.md` §2 (last-but-two row); `acceptance.md` DX-AC07, DX-AC10.
- **Evidence:** The only controls are omissions: "no `svdFile`/`svdPath`, `liveWatch.enabled false`, … no `rtos`, no `graphConfig` | No automatic memory reads". P4 measured "each debugger read of `0x40000010` advanced the RTL clock". In VS Code + Cortex-Debug, several reads happen without the developer typing a command:
  - Watch expressions are re-evaluated at every stop.
  - Hovering over `ip->STATUS` in the editor triggers an evaluate request.
  - The Variables view fetches the children of a peripheral-pointer local when it is expanded or auto-expanded.
  - The GDB unwinder and disassembly read memory based on register and stack contents.

  Typical driver code holds such pointers. The design names all of these "intentional developer action[s]" (§6.9), but nothing in the template prevents them. DX-AC07 only checks after the fact, and only for the sample workspace. The alternative of a restricted proxy (D-DX05 (b)) was rejected as "cosmetic" under same-user trust. The concern here is accidental perturbation, though, not an adversary, and for that purpose filtering is not cosmetic.
- **Recommendation:** Enforce the aperture policy in GDB itself:
  - In `postAttachCommands`, before `monitor start`, define memory regions: `set mem inaccessible-by-default on`, `mem 0x00000000 0x00010000 ro`, `mem 0x20000000 0x20010000 rw`, plus whatever SCS/NVIC range Cortex-Debug needs.
  - GDB will then answer "Cannot access memory" for 0x40000000–0x400000ff until the developer deliberately types `mem 0x40000000 0x40000100 rw`, which is a real explicit action that can be labeled.
  - Optionally, or as an alternative, have the in-path forwarder refuse RSP `m`/`M`/`X` packets into the aperture unless an opt-in is set.

  Add a DX-AC10 stimulus that puts `*(volatile uint32_t*)0x40000010` in the Watch panel and hovers over a peripheral field. It should expect an error, unchanged `P_halt`, and no reads in the raw log. Then reword DX-FR-008 to state what is actually guaranteed.

### DXC1R1-D-03 — Major — CLI sessions run out during the normal F5 loop (the new auth surface has no logout)
- **Location:** `contracts/local-client-credential.md` §4 step 3 and §5; `contracts/dev-policy.schema.json` `localClient` (example `sessionTtlSeconds: 900`, `maxLiveSessions: 8`); `contracts/cli.md` §2 and §5; `contracts/ide-templates/tasks.json.template`.
- **Evidence:** The credential contract says "Exchange once per CLI invocation" and returns 429 `LOCAL_CLIENT_SESSION_LIMIT` once "the remaining count ≥ `maxLiveSessions`". Studio has no logout route: `api/app.py` defines only `POST`/`GET /api/v1/session`, and the contract adds none. Each F5 runs `xverse-dx debug` as the pre-launch task and `xverse-dx stop` as the post-debug task, so it uses two sessions; `status` and `doctor` use more. With the example policy, roughly four F5 cycles within 15 minutes exhaust the cap. After that every pre-launch task exits 4, and F5 stays broken until sessions expire. This is the core daily loop that DX-FR-014 targets.
- **Recommendation:**
  - Add a logout for local-client sessions (for example `DELETE /api/v1/session`, deleting the Store record and the in-memory digest) and call it in the CLI's `finally`.
  - And/or evict the oldest CLI session on exchange instead of refusing, and keep the 429 only as an abuse bound.
  - Add a test with ≥ 3×`maxLiveSessions` sequential CLI invocations that must all succeed.

  Also note that every exchange adds a permanent `session` Store record; see D-17.

### DXC1R1-D-04 — Major — `pending.json` replay can wedge `debug` permanently or silently debug the previous firmware
- **Location:** `contracts/cli.md` §5 `debug` step 2 and §6; context `services/studio-api/src/xverse_studio/storage/core.py::Store.idempotent`.
- **Evidence:** "If `pending.json` exists: re-`POST /api/v1/runs` with its stored key and body … and continue with that run instead of creating a new one." `pending.json` is deleted only at step 6, after the session is ready. `Store.idempotent` keeps the key forever: the same key and fingerprint return the stored result indefinitely.
  - **Wedge:** if the CLI was interrupted after `POST /runs` was sent (the design itself says SIGINT leaves the run backend-owned), the replayed run may have ended by attach timeout, lease, or a Studio restart. Step 4 then fails with `DX_SESSION_FAILED` and leaves `pending.json` in place, so every later F5 replays the same dead run.
  - **Stale firmware:** if the replayed run is still active, it carries the ELF admitted before the developer's rebuild. The build task just produced a new ELF, but step 6 copies "the admitted ELF" of the replayed run and the debugger attaches to old firmware without any warning. That violates DX-FR-005 ("exact ELF").

  `run` writes `pending.json` too but has no replay rule.
- **Recommendation:** On replay, read the run first:
  - If it is terminal, record it, delete `pending.json` and continue with a fresh start.
  - If it is active and its frozen firmware digest differs from the firmware just built and staged, stop it (checking the generation) and start fresh.
  - Reuse the run only if it is active and identical.

  Specify the same handling for `run`, and add CL cases for a terminal replay and a changed-ELF replay.

### DXC1R1-D-05 — Major — Steady-state capacity runs out with no supported recovery: dev epochs, firmware store, inbox
- **Location:** `design.md` D-DX13, §6.4 (bounds), §10, §11 (Maintenance); `contracts/elf-admission.md` A4, A8; `contracts/dev-policy.schema.json` (example `maxAdmittedFirmware: 256`); context 024 `design_draft.md` §(limits, line ~270) and RV-AC09.
- **Evidence:**
  - **Epochs:** "after 64 epochs (8192 sessions) new sessions are refused with `RTL_DEV_RUN_ROOT_FULL`". §11 gives no recovery for this state, so the developer lane is permanently dead for that data root. One session per F5 or `run` means a team iterating heavily reaches it in weeks to months.
  - **Firmware store:** every rebuild is a new admitted entry. The design says "No automatic deletion", and manual deletion is "manual, Studio stopped". With the example policy (256 entries), roughly two weeks of normal iteration ends in `DX_FIRMWARE_STORE_FULL`.
  - **Inbox:** leftovers from interrupted CLIs count against the ≤ 8 cap. The CLI removes its file only after a non-2xx answer, not after a transport timeout.
  - **024 precedent:** 024 states "No automatic deletion or rotation bypasses that cap; future archival needs a separate reviewed ownership/history contract", and RV-AC09 tests "without root rotation". Opening `epoch-NNNN+1` automatically is in substance a root rotation. That may be acceptable for the developer lane, but the design should justify it against this 024 principle rather than assert "Nothing is deleted or rotated".
  - **Unused retention service:** Studio already has a managed retention service (`retention/service.py`, `/api/v1/retention/plans`) that DX does not mention.
- **Recommendation:**
  - Specify a reviewed maintenance procedure for each store: archive or retire fully released epochs (verify every claim is `released`, write an archive manifest, keep the evidence readable), and evict store entries that no active or pending run references.
  - Decide whether this goes through the existing retention service.
  - Report remaining capacity in `doctor`, `GET /api/v1/dx/status` and the panel.
  - Quantify the expected time to exhaustion in §10.
  - Let the CLI delete its own inbox leftovers by inode, as it already does after non-2xx answers.

### DXC1R1-D-06 — Major — The formal headless regression (DX4, `xverse-dx test`) only works when the developer lane is enrolled
- **Location:** `contracts/local-client-credential.md` §3/§3.1 ("only when the dev lane enrolled and `policy.localClient.enabled`"); `contracts/junit-mapping.md` §2; `design.md` §11 Rollback; `spec.md` DX-FR-012.
- **Evidence:** `test` authenticates through the local client credential. That credential is published only when the developer lane is enrolled, which requires an HDK, an HDK trust record, a dev policy with a pinned bwrap and working unprivileged user namespaces. A CI host that only needs the formal regression therefore has to install and trust the exploratory lane. The documented rollback ("restart without the three flags") silently disables DX4 as well. This couples formal-lane automation to the developer lane's trust surface, which runs against the lane-separation principle of D-DX01. It is not recorded as a consequence or alternative.
- **Recommendation:** Separate the local client credential from dev enrollment: give it its own launcher flag or policy file, enabled independently. Or explicitly accept the coupling in D-DX15/DX-FR-012, the compatibility section and the rollback text, and add a DX-AC15 precondition.

### DXC1R1-D-07 — Major — The cleanup socket witness can race the asynchronous sandbox teardown and fence the owner by mistake
- **Location:** `design.md` D-DX10, §6.7 Cleanup, §6.8 "Socket witness after release"; `contracts/debug-session.md` §5 and §7; context `src/xverse/maestro/execution/process.py::OwnedChild.stop`.
- **Evidence:** `OwnedChild.stop` sends SIGTERM through the pidfd and then `self._process.wait(...)`, returning `released` as soon as the outer bwrap has been reaped. On the SIGTERM path, Renode is killed later and asynchronously:
  - the outer bwrap dies,
  - the inner init receives its parent-death SIGKILL,
  - the PID namespace is torn down,
  - only when Renode's last thread exits is its listening socket released.

  This is unless bwrap 0.6.1 forwards SIGTERM and waits, which the design does not establish. Until that moment, `connect()` to `gdb.sock` succeeds because the connection is queued in the backlog. The witness is "1 s timeout, `connect(path)` … connected → cleanup `unknown` … owner fenced", a single attempt made immediately after `released`. A false `unknown` costs a lot: the owner is fenced until host maintenance with Studio stopped, and the workspace's socket directory is kept, so that workspace gets `RTL_DEV_SESSION_PATH_BUSY`. The SIGTERM path is the normal path for a cancel during startup after the socket is bound, for a startup timeout, and for any failed cooperative quit. Conversely, the witness only shows that one socket stopped accepting; it is not a witness that the process tree is gone.
- **Recommendation:**
  - Make the witness a bounded poll: retry every ~20 ms until the remaining 5 s cleanup budget runs out, and declare `unknown` only at the deadline.
  - Document that it proves socket closure, not process absence.
  - If a stronger witness is wanted, consider a kernel-backed liveness fd such as bwrap `--sync-fd`: EOF on the read end means every holder has exited. This needs a reviewed SDK extension, because `FixedProcessInstallation` uses `close_fds=True` with no `pass_fds`; record it as an alternative.
  - Add a native test that forces the SIGTERM path with the socket bound (for example, block the stop-wait thread) and asserts `released`.

### DXC1R1-D-08 — Major — "Repeatable" headless formal regression runs into the formal lane's lifetime cap of 128 claims
- **Location:** `spec.md` DX-FR-012 ("repeatable headless formal regression"); `contracts/junit-mapping.md` §1–§2; `design.md` D-DX13 ("Formal runs keep one root and the 128 cap"); context 024 `design_draft.md` limits ("at most 128 durable execution claims per public service root (including completed runs) … Restart/recovery does not restore capacity. No automatic deletion or rotation").
- **Evidence:** Each `xverse-dx test` starts two formal runs, so a data root can hold about 64 suite executions in its lifetime, fewer if browser runs or ambiguous-transport retries also consume claims. `test` has no `pending.json`-style replay and uses a "new Idempotency-Key" per case, so a lost response followed by a re-run burns extra claims. After that the formal lane refuses with `RTL_RUN_ROOT_FULL` permanently. Using DX4 in CI would exhaust the formal lane of a developer's own Studio within days. Neither the design nor the acceptance text mentions this consequence.
- **Recommendation:** State the bound in DX-FR-012 and `junit-mapping.md`. Make `test` read the remaining formal claim capacity before starting and refuse early with a clear code. Document the supported CI pattern, for example a fresh disposable data root per CI job, which also interacts with D-06. Use stable idempotency keys per case within one invocation so a retry cannot create a second formal run.

### DXC1R1-D-09 — Nit — Contradiction about the credential secret held in memory
- **Location:** `contracts/local-client-credential.md` §3 vs §3.1.
- **Evidence:** §3 says the object "keeps `secret_digest`, the serialized file bytes and their SHA-256". §3.1 says "The secret is kept in memory only as `sha256(secret)`". The serialized file bytes contain `clientSecret` in plaintext.
- **Recommendation:** Keep only `H(file bytes)` for `retire()`, compare by hashing the bytes on disk, and drop the serialized buffer after `publish()`.

### DXC1R1-D-10 — Nit — The threat-model premise behind accepting the new credential is partly inaccurate
- **Location:** `contracts/local-client-credential.md` §2 ("it can already read the data root and `bootstrap.json` and ptrace Studio"); `design.md` §7 (same-user row).
- **Evidence:** `bootstrap.json` is unlinked on first use (`api/app.py` `login`), and Yama `ptrace_scope=1`, the default on Ubuntu-family hosts, prevents same-user ptrace of a non-descendant process. Before DX, a same-user process therefore usually could not mint a Studio session after the browser had signed in. The credential turns this into a persistent, reusable, at-will session minter for the lifetime of the launcher.
- **Recommendation:** Keep the same-user trust decision, but state the actual delta and the conditions (opt-in, lifetime, ptrace_scope) accurately, so the user's acceptance is informed.

### DXC1R1-D-11 — Nit — The mapping from server codes to CLI exit codes is not closed
- **Location:** `contracts/cli.md` §3 (table and "Server `Problem` mapping"); `contracts/elf-admission.md` §2.1; `design.md` §8.
- **Evidence:**
  - Several server codes have no assigned exit code: `DX_INBOX_FULL`, `DX_INBOX_UNSAFE` (server side), `DX_FIRMWARE_STORE_FULL`, `DX_FIRMWARE_STORE_CORRUPT`, `RTL_DEV_OWNER_RECOVERY_REQUIRED`, `RTL_DEV_RUN_ROOT_FULL`, `RTL_DEV_SESSION_PATH_BUSY`, `RTL_DEV_RUNTIME_DIR_UNAVAILABLE`, `RTL_DEV_SANDBOX_UNAVAILABLE`, `RTL_DEV_INSTALLATION_CHANGED`. The phrase "`RTL_DEV_*` admission codes → 3" cannot be applied to them mechanically.
  - HTTP 413 `DX_FIRMWARE_TOO_LARGE` falls outside the 409/412/422 rule, while the CLI-side `DX_ELF_TOO_LARGE` maps to 3.
  - The CLI-side `DX_INBOX_UNSAFE` maps to 4.
- **Recommendation:** Publish one total table (code → exit) that covers every code in `design.md` §8 and `cli.md`, and test that table exhaustively in CL-11.

### DXC1R1-D-12 — Nit — The maximum lease collides with the SDK service and permit backstops
- **Location:** `design.md` §6.7; `contracts/dev-policy.schema.json` `maxLeaseSeconds ≤ 3600`; `development-rtl-profile.schema.json` `leaseSeconds ≤ 3600`.
- **Evidence:** The design sets `max_runtime_seconds = min(3600, max(...)+30)`. That value is measured from service start, while the lease counts from `ready`, which can come up to 10 s after startup. A lease close to 3600 s is therefore cut by the backstop first, and that ending is not in the closed `stopReason` enum.
- **Recommendation:** Cap `leaseSeconds` at 3600 − startup − cleanup − margin, for example 3500, or define the backstop outcome as `lease-expired`.

### DXC1R1-D-13 — Nit — The inventory leaves out generic run surfaces that will accept developer runs
- **Location:** `design.md` §2.2, D-DX01; `contracts/evidence-dev.md` §5; `acceptance.md` DX-AC13.
- **Evidence:** `api/advanced.py` exposes `POST /api/v1/comparisons`, `GET /runs/{runId}/comparison`, `/assessment-support`, `/evaluations`, annotations, campaigns and retention plans for any run. Evaluations and campaigns refuse the developer provider only implicitly, because it has no `assessment_context`/`campaignContract` (`assertions/evidence.py`, `campaigns/mapping.py`). The generic comparison will compare a developer run with a formal run. `evidence-dev.md` §5 mentions only `hardware-result` and the future STV-T008 comparison.
- **Recommendation:** Add inventory rows with a disposition for each surface. Say that the developer binding must not implement `assessment_context`/`campaign_documents`, and add a DX-AC13 clause that checks evaluations are `unsupported` and that comparisons show `evidenceScope` distinctly.

### DXC1R1-D-14 — Nit — Attach has no per-session identity check
- **Location:** `design.md` D-DX11, §6.9; `contracts/ide-templates.md`.
- **Evidence:** `gdbTarget` is per workspace, not per run, and the workspace lock is released when the CLI exits, before Cortex-Debug connects. The addendum asks for "exact ELF/symbol hash and unique session identity" (DX-FR-005). If a second window or CLI stops and restarts in between, VS Code attaches to a different run with the old symbols.
- **Recommendation:** Accept the risk explicitly under the single-session rule, or verify the identity: for example, the forwarder can refuse a client whose first bytes do not carry a nonce that the CLI writes into a `postAttachCommands`-readable location.

### DXC1R1-D-15 — Nit — DX code changes alter the formal lane's installation identity
- **Location:** `design.md` §11 (first bullet), `spec.md` §7.
- **Evidence:** "the formal `implementationDigest` hashes every installed `xverse_studio`/`xverse`/`xverse_xdl` `.py`/`.json` file". Every developer-lane-only change therefore produces a new formal installation identity. This affects formal history and comparison across DX iterations, and any artifact bound to `installationDigest`.
- **Recommendation:** Record this as an explicit, recurring consequence (not one-time) in the compatibility impact and in OI-8.

### DXC1R1-D-16 — Nit — The sandbox exposure is wider than §7 implies
- **Location:** `design.md` §6.8 argv (`--ro-bind / /`), §7 rows "Same local user" and "Malicious firmware ELF".
- **Evidence:** Host pathname sockets remain connectable inside the sandbox; a read-only mount does not prevent `connect()` on a socket inode. Examples are the D-Bus session bus, ssh-agent, a docker socket and X11. Renode's monitor, which the GDB client reaches through `monitor`, can run IronPython. This is consistent with same-user trust, but the §7 sentence "cannot reach host resources beyond what Renode itself exposes" understates what Renode exposes.
- **Recommendation:** State it plainly. Cheaply narrow the exposure with `--tmpfs` over `$XDG_RUNTIME_DIR`, re-binding only the session socket directory, plus `--tmpfs /tmp`, and re-check with P7-style probes.

### DXC1R1-D-17 — Nit — Persistent session records grow without bound
- **Location:** `contracts/local-client-credential.md` §4 step 4.
- **Evidence:** Every exchange calls `store.put("session", …)`. Existing code never purges expired session records, and the CLI exchanges on every invocation.
- **Recommendation:** Delete expired CLI session records on exchange, or on logout per D-03.

### DXC1R1-D-18 — Nit — The browser path in DX-FR-009 dead-ends without a live browser session
- **Location:** `design.md` §6.11 (`xverse-dx studio`); `contracts/local-client-credential.md` §4 ("No route returns or regenerates a bootstrap token").
- **Evidence:** The bootstrap token is single-use and expires 300 s after the launcher starts (`api/app.py`). A developer without a live browser session must restart Studio, which ends the active developer session.
- **Recommendation:** Record this consequence in the user flow and release guide. Optionally consider a reviewed, single-use browser handoff in a later version.

### DXC1R1-D-19 — Nit — The workspace key is a guessable path-derived identifier and is persisted
- **Location:** `design.md` §1 (Workspace key), D-DX11; `contracts/dev-xdl.md` (`session.workspaceKey` enters the Scenario and frozen snapshot).
- **Evidence:** The key is 64 bits of SHA-256 over a host path that is usually guessable, such as `/home/<user>/<repo>`. It is retained in snapshots and exports, against the spirit of "No absolute host path … retained".
- **Recommendation:** Use a random per-workspace key stored in `.xverse-dx/config.json`, or an HMAC with a per-installation key.

### DXC1R1-D-20 — Nit — Environment drift is detected late
- **Location:** `contracts/ide-templates/tasks.json.template`; `contracts/cli.md` `doctor`; `design.md` §2.3 P2.
- **Evidence:**
  - The generated tasks pass no `--data-dir`, so a Studio running with a non-default data root breaks F5 with `DX_CREDENTIAL_MISSING`.
  - The sandbox check in `doctor` and at enrollment only checks the bwrap digest. Hosts that restrict unprivileged user namespaces (P2 relied on `apparmor_restrict_unprivileged_userns=0`) fail only at `cpu-start`.
- **Recommendation:** Persist `dataDir` in `config.json` and use it in the generated tasks. Add a functional `bwrap --unshare-user --unshare-net` probe to `doctor`, or at enrollment through the same fixed argv form.

## Standard compliance summary

| Standard element | Status |
| --- | --- |
| Problem statement | Present (`spec.md` §1). |
| Goals and non-goals | Present (`spec.md` §3). |
| Proposed architecture and data flow | Present (`design.md` §3, §6). |
| Alternatives considered | Present for D-DX01..05 and D-DX08..13. D-DX06 (MMIO) has no alternatives, but an in-GDB region policy or forwarder filtering is a viable one (D-02). |
| Risks and mitigations | Present (`design.md` §7, §15). Capacity exhaustion, CLI session exhaustion, the formal claim cap under DX4 and the witness race are missing (D-03, D-05, D-07, D-08). |

## Counts

- **Blocker:** 0
- **Major:** 8 (D-01, D-02, D-03, D-04, D-05, D-06, D-07, D-08)
- **Nit:** 12 (D-09 … D-20)
