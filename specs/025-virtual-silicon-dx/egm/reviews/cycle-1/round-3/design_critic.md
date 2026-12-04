# EGM cycle 1, round 3: Design Critic (Goldfish) report

**Persona:** Design Critic Goldfish (`agents/design_critic.md`), Mode REVIEW. **Standard:** `resources/document_standards/feature-spec-standard.md`.
**Target (frozen):** `reviews/DX/cycle-1/round-3/target/` (platform `025-virtual-silicon-dx/**`, Studio `003-virtual-silicon-dx/**`).
**Requirements addendum:** `packages/vsdx/xverse-dx/**`.
**Read-only context:** platform worktree `worktrees/platform-024` (HEAD `2467adcac`), and Studio worktree `worktrees/studio-002` (HEAD `ed193be7`, code `d2f11311`).
**Isolation:** I read no other reviewer report, no disposition and no earlier-round material. Every claim about code below comes from my own reading of the files I cite.

## Summary

The package meets the feature-spec standard's structure. It states the problem, goals and non-goals, architecture, a decision for each alternative, risks, limits, failure semantics and maturity. The core architecture holds up:
- a separate top-level package and launcher;
- route re-ordering, which is needed because the GET catch-all would otherwise shadow the DX GET routes;
- a pidfd-owned outer bwrap with kernel PID-namespace teardown;
- a Unix-socket-only GDB endpoint inside a private network namespace;
- an RSP filter for the memory-packet family that is parsed strictly and fails closed.

I confirmed four claims against the actual code:
- The formal inventory roots resolve to the `xverse_studio` package directory (`installation.package_root`), so the sibling `xverse_studio_dx` is excluded.
- The recovery API exists with the documented signatures (`runtime.py:616–659`, `recovery.py:95–155`).
- `ba3439a7` and `e1eb2ca5` have no `src/` difference.
- The `.repl` digests equal those in the `m0-final`, `m2-none` and `m2-vcd` bundles.

The design has no Blockers. Ten Major findings remain. They concentrate on four areas:
1. Operational consequences of the restart-retirement design: receipt capacity, unmeasured verification cost under Studio's global lock, and use of a non-public SDK helper.
2. Wedge and expiry paths in the CLI credential and session handles.
3. One acceptance case already shown, by reading the source, to fail by construction.
4. Two scope or consistency gaps: the launcher's flag set, and the DX4 rebase onto 024 M2.

---

## Findings

### DXC1R3-D-01: Major. `xverse-dx test` changes the formal fence state, which contradicts DX-FR-001
**Location:** `spec.md` §5 DX-FR-001; `contracts/junit-mapping.md` §0; `design.md` §7.8 FU-1, D-DX18.
**Evidence:** DX-FR-001 says: "installing and running DX leaves the formal `implementationDigest`/`installationDigest` **and the formal fence state unchanged**." `junit-mapping.md` §0 says "the formal owner fences after any restart until predecessor claims are retired (no formal retirement surface exists in 025, FU-1)" and "`test` is therefore meant for a freshly launched data root". The Studio formal owner (`owner.py:200–238`) sets `PRIOR_CLAIMS_NOT_RETIRED` whenever earlier claims lack verified receipts. Each `test` invocation consumes up to two formal claims. If `test` runs against a workstation's main data root that has no other formal claims, the next restart permanently fences the formal provider for the verification engineer until a future 024/002 amendment. Nothing prevents that use. `test` checks only `available` and remaining capacity ≥ 2, and LC-15 makes the formal-only + `--local-client` path a supported, documented launch.
**Recommendation:** Pick one of these fixes:
- Narrow DX-FR-001 so it explicitly excludes claims consumed by `test`, and state the irreversible fence consequence in the spec, the CLI help and the guide.
- Better: make `test` refuse unless the data root is marked disposable, for example with an explicit `--consume-formal-claims` acknowledgement or a launcher flag recorded in `GET /api/v1/dx/status`.

In both cases, add an acceptance check that `test` on a non-disposable root is refused or acknowledged.

### DXC1R3-D-02: Major. The receipt-capacity analysis is wrong, and an exhausted receipt budget has no defined outcome
**Location:** `design.md` §11 row "Receipts"; §7.8; `contracts/claim-retirement.md` §2, §6; OI-8.
**Evidence:** The design says: "≤ 8 per claim, ≤ 256 per root (SDK) | re-retirement after ≤ 7 identity changes per claim; then new root". The SDK counts **every** `*.retired.json` in the root, stale receipts included, and refuses at 256 (`recovery.py:709–713`: `len(entries) >= 256 or sum(n.startswith(runId + ".")…) >= 8` → `MRX-RETIREMENT-LIMIT`). Stale receipts are never removed. With N claims and G binding generations, the root holds about N·G receipts, so a root near its 128-claim limit can hold only **2** generations. Many routine events start a new generation, according to `claim-retirement.md` §3:
- a kernel update (`os.uname().release` in `runtime_binding_digest`);
- a bubblewrap package update;
- any byte change in `xverse_studio`, `xverse`, `xverse_xdl` or `xverse_studio_dx`, including formal 024 M2 work;
- an HDK change, or a move of the HDK or Renode root.

Under the stated assumptions (40 sessions a day, a root lasting about 3 days), two such events inside one root's life are realistic. When that happens:
- `apply` reports `failed(MRX-RETIREMENT-LIMIT)` and the owner stays `retirement-required`.
- `claim-retirement.md` §6 defines exit codes only for 0 (available), 3 (stale) and 4 (fenced). The case "eligible claims could not be retired, owner still retirement-required" has no defined exit or remedy.
- `doctor`/`status` do not report remaining receipt capacity.

**Recommendation:**
- Replace the §11 row with the real bound: receipts at least claims × generations, and at most 256 per root.
- Add `receipts:{used, maximum:256}` to the plan, `doctor` and `status`.
- Define the exit code and remedy for a partial or limit failure (exit 4 `RTL_DEV_RETIREMENT_LIMIT`, remedy: new `runtimeRootName`).
- Add an RT case that drives the root toward 256 receipts.
- List kernel and bwrap updates in §4.1 among the events that trigger re-retirement.

### DXC1R3-D-03: Major. The retirement path uses `root_claims`, which is not part of the SDK's public API, despite the contract's "public methods only"
**Location:** `contracts/claim-retirement.md` header ("public methods only") and §4 ("for each claim in `root_claims` not attempted by this owner instance"); `design.md` §7.8 ("At construction the owner lists the root's claims").
**Evidence:** In `xverse/maestro/execution/__init__.py`, `__all__` exports only `RecoveryProviderBinding`, `RecoveryInspection`, `HostRecoveryPermit` and `RecoveryRetirement` from `recovery`. `root_claims` (`recovery.py:199`) is an unexported module function that reads the private `service._check_root()` and `service._root_fd`. `PublicExecutionService` has no public way to enumerate claims. The formal owner avoids the problem by using its own `ClaimLedger` as the predecessor list (`owner.py:198–204`). `DevClaimLedger` exists in the design (`debug-session.md` §10.1), but the retirement contract does not say whether the ledger or `root_claims` is authoritative, or what happens when they disagree. Example of disagreement: a ledger entry recorded before an SDK `start` that was then refused before `_claim` makes `inspect_recovery` return `SOURCE-UNAVAILABLE`, an ineligible result that permanently fences the owner.
**Recommendation:**
- Make `DevClaimLedger` the authoritative predecessor list, as the formal lane does.
- Require ledger entries that the SDK refused before claiming to be `discard`ed, as the formal `release_run(claimed=False)` does.
- Remove `root_claims` from the contract, or record its use as a reviewed dependency on a non-exported helper.
- Add an OW case: a ledger entry without an SDK claim must not fence the owner.

### DXC1R3-D-04: Major. Predecessor verification costs O(claims), is unmeasured, and runs inside the fixed 10 s startup budget and under Studio's global store lock
**Location:** `design.md` §7.7, §7.8, §11; `contracts/debug-session.md` §3 (`cpu-ready` "Within 10 s from backend-task entry"); `contracts/claim-retirement.md` §5.
**Evidence:**
- At every `start`, the SDK calls `verified()` for **each** foreign claim (`runtime.py:335–341`). Each call performs a full `inspect()`: an Argus `read_run` (up to 4096 records), a stream hash and a claim re-read (`recovery.py:485–600`). This happens inside the dev startup budget, which already includes the full installation recheck (`verify_current()`, `hdk.md` §7 checks 1–9, including the Renode `runtime_closure` hash). Late in a root's life (up to 127 predecessors), start latency grows linearly. A `startup-timeout` after the claim is written still consumes a claim, so a nearly full root degrades.
- The plan/apply routes run `inspect_recovery` and `retire_released` (about four full inspections per claim per apply) behind an `Idempotency-Key`. Studio's only idempotency mechanism, `Store.idempotent` (`storage/core.py:167`), runs the handler inside `Store.tx()`. `tx()` holds the process-wide `store.lock` and a SQLite `BEGIN IMMEDIATE` (`core.py:94–103`). Every request's session check (`store.get` → `tx`) and every formal-lane control command waits on that lock for the whole apply. The CLI's per-request timeout is 10 s (`cli.md` §2).
- SDK recovery methods take `_operations` non-blocking and raise `MRX-REGISTRATION-BUSY` on contention (`runtime.py:619, 637, 647`). That code is absent from the mapping in `debug-session.md` §10.5, so a concurrent status or readiness call would surface as `RTL_DEV_INSTALLATION_UNAVAILABLE`.

**Recommendation:**
- Add a native measurement case: start latency and apply latency with 127 retired predecessors. Size the startup budget, or move predecessor verification before backend-task entry.
- Specify that SDK inspections run outside `Store.tx()`: record the plan or apply intent, do the SDK work unlocked, then store the outcome idempotently.
- Forbid `recovery_status` in the readiness and status routes; use the owner's cached state.
- Map `MRX-REGISTRATION-BUSY` to a retryable `RTL_DEV_OWNER_BUSY`.

### DXC1R3-D-05: Major. Credential rotation is timed on a monotonic sleep while expiry is wall-clock, so a suspend or logout wedges the CLI until a restart
**Location:** `contracts/local-client-credential.md` §3 ("Rotation: a daemon thread wakes every 12 h"), §4; `design.md` §7.3, §11.
**Evidence:** Sessions expire at `expiresAt = now + 86400` (wall clock; `valid_session` compares against `time.time()`, `security/session.py:20–32`). The rotation thread "wakes every 12 h". Python thread waits use `CLOCK_MONOTONIC`, which on Linux does not advance during suspend. After a workstation or laptop has been suspended for more than 24 h:
- both live CLI sessions are expired;
- the thread can sleep up to 12 more hours;
- the CLI's single re-read returns the same expired cookie, giving `DX_AUTH_FAILED` (exit 4);
- the only remedy is a launcher restart, which then forces `retire-released` (§4.1).

Separately, the default credential directory is under `$XDG_RUNTIME_DIR`, which systemd-logind removes when the user's last session ends unless lingering is enabled. A launcher that outlives the login loses its credential file (`DX_CREDENTIAL_MISSING`) until the next rotation. LC-07 and LC-16 use monkeypatched intervals and time, so they cannot detect either condition.
**Recommendation:**
- Drive rotation by wall-clock expiry: wake every 60 s and rotate when `expiresAt - time.time() < 12 h`, or when the credential file is missing or differs from what was written.
- Document the logind/linger dependency.
- Add LC cases that jump wall time without advancing the monotonic clock, and that delete the credential directory.

### DXC1R3-D-06: Major. A handle that points at a dev run from a previous launcher wedges the workspace, and stranded runs count toward Studio's global four-run cap
**Location:** `contracts/cli.md` §5 `debug` step 1 ("active and different generation → exit 3 `DX_SESSION_STALE`"), CL-09; `spec.md` DX-FR-004 ("non-wedging retries"); NS-17, DX-AC11(h).
**Evidence:**
- `ownerGeneration` changes with every launcher. A run started by a previous launcher can never be owned or stopped by the current owner. If its Studio record is still in a non-terminal state, every F5 exits 3 with "no command", and the contract gives no remedy flag or documented manual step. NS-17 creates exactly this situation (launcher SIGKILLed during a ready debug session).
- On restart, `create_app` moves ACTIVE runs to `reconciling` (`app.py:129–133`). `ACTIVE` includes `reconciling` and `unknown` (`runs/service.py:48–57`), and `Runs.start` refuses all providers once ≥ 4 runs are ACTIVE (`service.py:585–589`: "Reference concurrency limit is four owned runs."). The design never states what Studio state a predecessor-launcher dev run settles into. If it stays ACTIVE, each crash during a long debug session (lease up to 3540 s) strands one slot. After four, **formal** starts are also refused with `RESOURCE_BUSY`, which conflicts with DX-FR-001.

**Recommendation:**
- Specify the post-restart Studio state of a predecessor dev run. It must be terminal and not ACTIVE, for example `failed` with cleanup `unknown`.
- Assert that state in NS-17 and EV-02.
- Make the CLI treat "different `ownerGeneration`" as not owned: delete the handle and proceed, or offer `xverse-dx stop --forget`.
- Add a case showing that four crash-stranded dev runs do not block formal starts.

### DXC1R3-D-07: Major. Reading the source shows XS-03 fails by construction, and its stated remedy needs a forbidden edit
**Location:** `contracts/evidence-dev.md` §5 row "`POST /api/v1/comparisons`" and XS-03; DX-AC13(e); `design.md` §2.3.
**Evidence:** The contract says: "allowed as a generic journal comparison; each side's `evidenceScope` is shown … XS-03 (fails if the response omits `evidenceScope` for either side — then a recorded amendment is required)". The comparison identity block in `comparison/runs.py::_identity` (lines 105–114) contains only `runId, snapshotId, snapshotDigest, projectId, revision, state, cleanup, snapshotIntegrity, evidenceIntegrity, evidenceStatus, effectiveInputsMatch`. It has no `evidenceScope` and no `providerId`, and `api/advanced.py:592–601` returns it unchanged. XS-03 and DX-AC13 therefore fail as specified. The prescribed amendment would edit `xverse_studio/**`, which D-DX20 and the forbidden paths prohibit. A formal-versus-developer comparison would then show no lane at all.
**Recommendation:** Decide this now, at design time:
- either define the disposition as "generic comparison shows no lane; documented limitation, and the DX panel and CLI refuse or label cross-lane comparisons",
- or refuse cross-lane comparisons in a DX-side surface.

Rewrite XS-03 to assert the actual behavior.

### DXC1R3-D-08: Major. The Studio allocation contradicts the canonical launcher flag set, and Autoverse providers would be lost
**Location:** `studio/003-virtual-silicon-dx/README.md` line 11 ("The launcher accepts every `xverse-studio` flag"); `design.md` §7.2 flag table ("Run mode only (backup/restore/migration remain `xverse-studio`)"), §12 rollout.
**Evidence:** `xverse-studio` also accepts `--autoverse-root` and `--autoverse-native-bridge` (`host/launcher.py:33–35, 139–165`) plus four maintenance flags. The canonical DX launcher table lists neither the Autoverse nor the maintenance flags. An implementer cannot satisfy both documents. Under the canonical version, a user who adopts `xverse-studio-dx` as the daily launcher silently loses the `autoverse` and `autoverse.platform` providers, and the global capability digest differs from `xverse-studio`. LA-02 and LA-04 test only the formal flags.
**Recommendation:**
- Make the canonical table normative and fix the Studio README.
- Either forward the Autoverse flags exactly as `xverse-studio` does, or list their absence as a stated limitation with its consequence.
- Extend LA-02 to compare `installed_providers` with `xverse-studio` for the same flags.

### DXC1R3-D-09: Major. DX4 has no rebase or re-baseline onto 024 M2, yet M2 changes the forbidden paths and every identity DX pins
**Location:** `design.md` §2.2 (DX4 "released after the formal lane's M2 assembly"), §3.1, §13 (DX-T010 "Depends on: DX-T005, 024 M2"); `tasks.md` DX-T003 step 0, DX-T004 step 0, BD-01, FP-02; `hdk.md` (HDK built from `m0-final`).
**Evidence:**
- The actual `feature/024` has already moved past the pin: HEAD `2467adcac` follows `e1eb2ca51`, and commit `136218553` (RV-T005) modifies `examples/rtl-cosim/m55-apb3/{run.py, sim/renode_adapter.cpp, reference-provenance.json, …}`. Those paths are forbidden for DX, and `git diff <base> -- examples/rtl-cosim/m55-apb3` is a DX-T003 done-condition.
- New qualified bundles `m2-none` and `m2-vcd` exist with different `libVtop.so` digests (`dd0a22d9…`, `7219c5ac…` versus `m0-final` `d0849549…`).
- 024 STV-T007..T010 edit `xverse_studio/**`. That changes the formal `implementationDigest` recorded at DX-T004 step 0 (FP-02), and also the dev `implementationDigest`, which hashes `xverse_studio`, so every dev receipt goes stale.
- Only one rebase is specified (onto M1). No task re-baselines `<base>` for BD-01 and FP-02, decides whether the HDK and formal trust move to an M2 bundle, or re-runs M1-DX evidence on the M2 assembly.

**Recommendation:**
- Add a DX-T010 step 0: rebase both DX branches onto the M2 pair and record the new SHAs.
- Re-record the formal identity baseline and re-run FP-01/FP-02, BD-01 and R-1.
- State which bundle backs the HDK and formal trust after M2, with the consequence for the HDK identity and for re-retirement.
- State that M1-DX evidence does not transfer automatically to the DX4 candidate.

### DXC1R3-D-10: Major. Pause qualification does not cover the "pending bus transfer" condition required by addendum D-DX06
**Location:** addendum `spec.md` D-DX06 ("Debug pause and RTL time progression must be qualified together, **including pending bus transfers/IRQs**"); `contracts/debug-session.md` §8 PA-01..PA-05; descriptor `pauseQualification`.
**Evidence:**
- PA-02 and PA-03 halt only at function-entry breakpoints (`dx_probe_after_start`, `dx_probe_irq_armed`). No case halts or single-steps (`stepi`) **across** an APB access, such as the `START` write or a `STATUS` poll. No case halts while the co-simulation's buffered time window (`limitBuffer: 10`, `frequency: 1000000`) may leave the RTL behind the CPU.
- DX-AC07 steps over "one line" of the sample but asserts only the IRQ hit, not RTL state.
- `debug-session.md` §2 says DX-T009 flips `pauseQualification` to `"qualified"` on DX-AC09 PASS. The single qualified flag would then also cover stepping through MMIO accesses, which was never measured.

**Recommendation:**
- Add PA cases for `stepi` across the `START` write and across one `STATUS` read, comparing RTL-side counters with an unhalted baseline.
- Add a case for a halt with an IRQ asserted but not yet taken.
- Either scope the `pauseQualification` value to what was measured (`breakpoint-halt` versus `instruction-step`), or classify instruction stepping across MMIO as unsupported, as DX-FR-007 allows.

---

### DXC1R3-D-11: Nit. The dev-policy schema says policy bytes enter the dev identity, contradicting D-DX19
**Location:** `contracts/dev-policy.schema.json` `description`: "Its byte digest enters the dev installationDigest." This contradicts `design.md` §7.2 ("Policy bytes, policy path, trust bytes and trust path are **not** in the identity"), `claim-retirement.md` §3 and PH-04 and RT-03.
**Recommendation:** Correct the schema description. SCH-01 copies it byte-for-byte into Studio.

### DXC1R3-D-12: Nit. The RSP filter fails closed only within the memory-packet family; outside it, it relays by default
**Location:** `debug-session.md` §6.3 ("Everything else … is relayed unchanged"); START_HERE and Studio README ("fail-closed IP-aperture filter").
**Evidence:** Other packets that read target memory pass through, for example `qCRC:` (GDB `compare-sections`) and `qSearch:memory:` (GDB `find`). These are explicit commands, not accidental access, but `qSearch` is evaluated on the target side and is not limited by layer-1 `mem` regions. Any future GDB packet that touches memory would also be relayed by default.
**Recommendation:** Switch to an allow-list of packet types the pinned GDB/Cortex-Debug sequence uses, and answer everything else with the RSP "unsupported" empty reply `$#00`. Or record `qCRC` and `qSearch` as stated limitations and add them to MM-07.

### DXC1R3-D-13: Nit. HDK provenance is not bound to the model at enrollment
**Location:** `hdk.md` §7 (no check links `model/libVtop.so` to `provenance/build-receipt.json`); `evidence-dev.md` §2 (`hdk.derivedFrom` copied into dev provenance).
**Evidence:** The `m0-final` `build-receipt.json` carries `artifacts.model.sha256` and `templates[*].sha256`, but Studio checks the model only against the operator trust record. The `derivedFrom` shown in evidence is therefore asserted by the builder alone.
**Recommendation:** Add enrollment checks: model SHA-256 equals `build-receipt.artifacts.model.sha256`, `H(build-receipt bytes)` equals `manifest.derivedFrom.buildReceiptDigest`, and the platform files equal the receipt's template digests.

### DXC1R3-D-14: Nit. The Cortex-Debug pin leaves its extension dependencies unpinned
**Location:** `ide-templates.md` §1; `sources.md` §4 lists the dependencies `mcu-debug.{debug-tracker-vscode, memory-view, rtos-views, peripheral-viewer}`.
**Evidence:** `code --install-extension <vsix>` fetches these dependencies from the marketplace at whatever version is current. That needs network access and makes DX-AC07 non-reproducible. The MMIO analysis source-inspected only `debugadapter.js`.
**Recommendation:** Pin and hash the dependency VSIXs, or record their versions in DX-T009 evidence and state the limitation.

### DXC1R3-D-15: Nit. The descriptor names a profile namespace that does not exist
**Location:** `debug-session.md` §2 `"profileNamespace": "io.xverse.development.rtl"`; reinterpretation 14 (no new profile; the experiment-lite profile is used).
**Recommendation:** Remove the field or rename it (for example `laneNamespace: "org.xverse.studio.rtl-dev"`) so no client looks up a profile that does not exist.

### DXC1R3-D-16: Nit. Nothing specifies who creates the inbox and `dx/` directories
**Location:** `elf-admission.md` §2.1 step 3 requires `<data-root>/dx/inbox/` to exist as a 0700 directory, otherwise `DX_INBOX_UNSAFE`. Only the credential issuer creates `dx/`, and only with `--local-client`.
**Recommendation:** Make dev enrollment (`install_from_launcher`) create and verify `dx/`, `dx/inbox/` and `dx/firmware/`, and add a PH case.

### DXC1R3-D-17: Nit. D-DX11 cites a risk discussion that §8 does not contain
**Location:** `design.md` D-DX11 ("Residual second-F5 race accepted (§8)"); the §8 threat table does not mention the race.
**Recommendation:** Describe the race (old session teardown versus new key directory creation, and an IDE attaching to the old socket) and its bound in §8.

### DXC1R3-D-18: Nit. Root-rotation friction rests on an unjustified load assumption
**Location:** `design.md` §11 assumption "40 dev sessions/day"; D-DX13.
**Evidence:** Every F5 consumes a claim that is never restored. At more typical loop rates (100 or more F5 a day), a root lasts about a day, and each rotation needs a policy edit plus a restart. Old roots, with their claims, receipts and Argus sources, are never pruned.
**Recommendation:** Justify the rate. Quantify the outcome at 2.5× the rate. Consider an operator CLI helper for root rotation. State that old roots grow without bound.

### DXC1R3-D-19: Nit. An early capacity refusal by `test` writes no JUnit file
**Location:** `junit-mapping.md` §5 and JU-12 ("no JUnit file").
**Recommendation:** For CI visibility, write a JUnit file with both cases `<skipped message="NOT_RUN: DX_TEST_FORMAL_CAPACITY"/>`. The exit code stays 4.

### DXC1R3-D-20: Nit. Some D-DX08 alternatives have no stated rejection reason
**Location:** `design.md` D-DX08 alternatives "consuming the bootstrap; long-lived token; `SO_PEERCRED` listener".
**Evidence:** The standard requires a concrete trade-off for each rejected alternative.
**Recommendation:** Add one line per alternative. For example: `SO_PEERCRED` needs a second listener and authentication surface, as in D-DX02; the bootstrap is single-use and belongs to the browser.

### DXC1R3-D-21: Nit. The `dxret-` prefix is used for two unrelated identifiers
**Location:** `elf-admission.md` §5 (firmware-retention `planId: "dxret-<uuid>"`); `claim-retirement.md` §5 (permit `permit_id = "dxret-"+24 hex`).
**Recommendation:** Use distinct prefixes, for example `dxfrp-` for firmware-retention plans.

### DXC1R3-D-22: Nit. The ELF rules reject RAM-executed code without listing it as a limitation
**Location:** `elf-admission.md` R10 ("Every PT_LOAD with `PF_X` has both ranges ⊆ ROM") and the "Not checked" paragraph.
**Recommendation:** List "no executable RAM segments (`.ramfunc`)" in the limitations and the README.

### DXC1R3-D-23: Nit. "IDE crash ends the session" holds only if GDB dies with the IDE
**Location:** `spec.md` DX-FR-010.
**Evidence:** An orphaned `arm-none-eabi-gdb`, reparented after a VS Code crash, keeps the socket connected until `lease-expired`, up to 3540 s.
**Recommendation:** Reword DX-FR-010 to say an IDE crash ends the session when the GDB connection closes, and that otherwise the lease bounds it. Add a case where VS Code is killed but GDB survives.

### DXC1R3-D-24: Nit. Renode output is discarded, so startup failures leave no diagnostic
**Location:** `debug-session.md` §4 (`FixedProcessInstallation` → `stdout=DEVNULL, stderr=DEVNULL` in `process.py:110–113`; `--hide-log`); `design.md` §14 evidence rule ("bounded stdout/stderr digests").
**Evidence:** `DX_READY_MISSING` and `startup-timeout` carry no cause.
**Recommendation:** Have the session script write a bounded log under `<cpu>` and retain its digest, or state the limitation explicitly.

### DXC1R3-D-25: Nit. Generated tasks find `xverse-dx` through `PATH`
**Location:** `ide-templates/tasks.json.template` (`"command": "xverse-dx"`).
**Evidence:** VS Code's task environment often lacks the venv's `bin`. `ide-init` already resolves an absolute toolchain directory.
**Recommendation:** Write the absolute path of the running `xverse-dx` (`sys.argv[0]` resolved), or document the `PATH` requirement in `doctor`.

### DXC1R3-D-26: Nit. Browser sign-in, a pre-existing Studio limitation, now carries a DX cost
**Location:** `design.md` §7.11 ("a developer who never signed in must restart").
**Evidence:** The 300 s single-use bootstrap and the 24 h browser session mean that seeing CLI sessions in Studio (DX-FR-009) can require a restart. Each restart now also requires `retire-released`, as noted in §11 capacity.
**Recommendation:** State this coupling in §4.1 and the guide.

---

## Coverage of requested focus areas (brief)

- **Lane separation and the separate-package/launcher decision:** Sound. The formal inventory excludes `xverse_studio_dx` (`installation.py:558–565`), and the route re-ordering is necessary and correct. See D-08 (flag contradiction) and D-09 (M2 re-baseline).
- **Public-SDK claim retirement:** The signatures, permit validation and binding inputs match the code. See D-02, D-03 and D-04.
- **Local credential and rotation:** The shape equals the browser session, and `valid_session` accepts it. See D-05.
- **ELF staging and admission:** The single-descriptor TOCTOU argument is sound. See D-16 and D-22.
- **Sandbox and process ownership:** pidfd plus the outer bwrap plus `--die-with-parent`, with the launching thread kept alive, is consistent with `BackendTask` (a thread) and `OwnedChild`. See D-24.
- **GDB isolation and RSP filter:** Sound for `m/M/x/X`. See D-12.
- **`.repl` pinning:** Digests verified against the `m0-final`, `m2-none` and `m2-vcd` bundles.
- **MMIO and pause semantics:** See D-10.
- **IDE template safety:** See D-14 and D-25.
- **CLI and `pending.json`:** Replay is safe, because `Store.idempotent` serializes inside `tx()`. See D-06.
- **HDK trust:** See D-13.
- **Capacity:** See D-02 and D-18.
- **Evidence and JUnit:** See D-07 and D-19.
- **Addendum consistency:** The reinterpretations are recorded; D-10 is a remaining gap against D-DX06.

## Counts

| Severity | Count |
| --- | --- |
| Blocker | 0 |
| Major | 10 |
| Nit | 16 |
