# Contract — per-launch dev runtime roots, claim ledger, pruning and history (D-DX19)

Status: PLANNED. Requirements: DX-FR-010, DX-FR-011. Tasks: DX-T004 (`SDX/provider/roots.py` root creation at enrollment), DX-T006 (`SDX/provider/owner.py`, prune functions in `roots.py`, prune and settlement modes in `SDX/launcher.py`). Acceptance: DX-AC17, DX-AC16c, DX-AC14, DX-AC11 (settlement RR-11…RR-13). Binding: platform SDK `xverse.maestro.execution` at the pin recorded by the Studio base (`PLATFORM_REVISION`, currently `ba3439a7…`) — exported names only (`PublicExecutionService`, `RecoveryProviderBinding`); no recovery/retirement call is used.

## 1. Why a fresh root per launch
`PublicExecutionService.start` refuses (`MPX-ORIGINAL-OWNERSHIP-UNAVAILABLE`) while its service root holds a claim that the current service instance did not create and that has no verified retirement receipt. A dev runtime root used by only one launcher instance never has such predecessors, so no retirement, receipt, generation or Studio-stopped step exists in the dev lane. Disk use equals the retirement design (claims are never deleted in either), history is located per run (§6), and old roots are removed explicitly (§5).

## 2. Root identity and layout
At dev enrollment (`DEV/__init__.install_from_launcher`) the launcher creates, exclusively, `<data-root>/platform-runtime/renode.verilator.dev/<name>/` (0700) with `name = "l-" + <UTC start, %Y%m%dT%H%M%SZ> + "-" + launcherInstanceId[:8]` (`launcherInstanceId` = 32 random hex generated once at launcher start, also the `ownerGeneration` and the credential file's `launcherInstanceId`). An existing name (clock collision) → a new `launcherInstanceId` (replacing the launcher's value before `DxContext` and the credential file are built), at most 3 attempts, else `UnavailableProvider("renode.verilator.dev","RTL_DEV_RUNTIME_ROOT_UNAVAILABLE")`.

| Entry | Content |
| --- | --- |
| `root.json` | `{"schemaVersion":"xverse.rtl-dev-runtime-root/1.0","name","launcherInstanceId","createdAt":<float>,"installationDigest","implementationDigest","hdkManifestDigest"}` written once (O_EXCL, fsync) |
| `owner.lock` | empty 0600 file; the launcher holds `flock(LOCK_EX)` on it from creation until process exit (the kernel releases it on any death) |
| `owner-claims.json` | `DevClaimLedger` (`xverse.rtl-dev-owner-claims/1.0`; `{runId, status ∈ attempted|released|unresolved}`; ≤ 128 entries) |
| `service/` | the SDK service root of this launch only |
| `staging/`, `<runId>.dx.argus` | per-run staging (emptied at cleanup) and dev evidence sources (`evidence-dev.md` §1) |

## 3. Claims within one launch
- `record_attempt(run_id)` writes `attempted` before `service.start`; a write failure refuses the start (`RTL_DEV_OWNER_RECOVERY_REQUIRED`, `OWNER_RECORD_WRITE_FAILED`).
- `release_run(run, released, claimed)`: not claimed → `service.read(run_id)`; `MPX-RUN-NOT-FOUND` → entry discarded; claimed → `released`, or `unresolved` (fence).
- Capacity: 128 claims per root (the SDK limit; the owner refuses the 129th before the SDK with `RTL_DEV_RUN_ROOT_FULL`, remedy "restart the launcher; a new runtime root is used"). At 40 sessions/day a launch lasting a working day uses ≤ 40.
- **Fence** (dev lane): an `unresolved` entry, a lost backend task, or a failed socket witness latches `RTL_DEV_OWNER_RECOVERY_REQUIRED` for the rest of this launch; remedy: restart the launcher (new root). No dev state survives a restart, so there is no "retirement-required" state.

## 4. Configuration (dev policy)
`runtimeRoots.keep` (integer 1–64, default 16): number of most recent roots the prune mode keeps (§5). The policy no longer names a root.

## 5. Pruning old roots — offline launcher maintenance mode
```text
xverse-studio-dx --dx-prune-runtime-roots plan  [--data-dir DIR] --dx-policy FILE
xverse-studio-dx --dx-prune-runtime-roots apply [--data-dir DIR] --dx-policy FILE --dx-prune-fingerprint FP
```
- Requires the data-root owner lock (same `prepare_root`/`own_root` calls as Studio's run mode); Studio running on that root → stderr `DX_ROOT_IN_USE: stop Studio before pruning runtime roots.`, exit 4. Needs no Renode, HDK or formal flag (only the policy, for `keep`).
- **Inventory:** every directory directly under `<data-root>/platform-runtime/renode.verilator.dev/`. Each gets exactly one class, the first that applies in this precedence: `unreadable` (missing or invalid `root.json`/ledger, or a symlink/non-directory entry) > `live` (`flock(owner.lock, LOCK_EX|LOCK_NB)` fails) > `active-run` (a Studio run record with `dxRuntimeRootName == name` is in an active state — read from `<data-root>/studio.sqlite` opened read-only `?mode=ro`, table `records(kind,id,body)`, seam CN-04) > `unresolved` (ledger has an `attempted`/`unresolved` entry) > `kept-recent` (among the newest `keep` roots, by `root.json.createdAt`, **that hold at least one ledger entry**) > `removable` (everything else, including roots with zero claims left by failed launches). Only `removable` roots are pruned; all others are reported with their class.
- **plan** prints one JSON object (`cli-output.schema.json` `$defs/pruneResult`, status `planned`) with `fingerprint = H(C(sorted [(name, class, createdAt)]))`; exit 0.
- **apply** recomputes; fingerprint differs → exit 3 `DX_PRUNE_PLAN_STALE`. For each removable root in name order: rename to `<name>.pruning-<16 hex>` in the same directory, then remove the tree with no-follow deletion (`shutil.rmtree` on the renamed path; symlinks are removed, never followed); append `{name, prunedAt, launcherInstanceId, claims}` to `<data-root>/dx/pruned-roots.json` (`xverse.dx-pruned-roots/1.0`, newest 4096 entries kept). A leftover `*.pruning-*` directory from an interrupted apply is removed by the next apply. Output status `applied` with per-root outcome `removed|failed(<errno name>)`; exit 0 iff all removable roots were removed, else 4 `DX_PRUNE_FAILED`.
- Stranded or unresolved roots are never removed automatically; the operator may inspect and delete them by hand (documented in the guide).

## 6. History across roots
Each dev run record stores `dxRuntimeRootName` (`run_metadata`). The projection (`evidence-dev.md` §4) reads `<data-root>/platform-runtime/renode.verilator.dev/<dxRuntimeRootName>/`; it works for runs of earlier launches as long as their root exists. If the name is listed in `pruned-roots.json` (or the root is absent), the projection shows `evidence.integrity "unavailable"`, `observation "unavailable"` and reason code `DX_RUNTIME_ROOT_PRUNED`; the Studio run record, snapshot and Studio journal remain until Studio's retention retires the run.

## 7. Strands and offline settlement of dead dev runs
Which shutdowns strand is stated once in `design.md` §7.2: a **dev** session strands only by a hard kill of the launcher, power loss/kernel crash, or a third Ctrl+C during the launcher's close; formal and Autoverse runs keep `xverse-studio`'s behavior (stranded by a force exit). A stranded run is a Studio record in state `unknown` (cleanup `unknown`); Studio counts it as active (four-run limit for all providers) and retention protects it. A dev strand leaves its root's ledger entry `attempted` (irrelevant to later launches, which use new roots).

**Settlement mode (dev runs only):** `xverse-studio-dx --dx-settle-dead-dev-runs plan|apply [--data-dir DIR] [--dx-settle-fingerprint FP]`, Studio stopped (same lock rule as §5; `DX_ROOT_IN_USE`, exit 4).
- **Candidates:** run records with `providerId == "renode.verilator.dev"` in an active state (`requested`, `preparing`, `ready`, `running`, `paused`, `stopping`, `reconciling`, `unknown`). A candidate is **settleable** only if all hold: (a) the mode holds the data-root lock (no Studio launcher is running on this root); (b) its runtime root (`dxRuntimeRootName`) exists and `flock(owner.lock, LOCK_EX|LOCK_NB)` succeeds (no launcher process of that launch is alive); (c) no process with the record's `pid` and `createTime` exists (`psutil`, a Studio dependency); (d) the record's `executionKind == "backend-task"`. Otherwise it is reported `not-provable` with the failed condition.
- **plan** prints `{schemaVersion "xverse.dx-settle-plan/1.0", status "planned", fingerprint, runs: [{runId, state, settleable, reason}]}` (`cli-output.schema.json` `$defs/settleResult`), `fingerprint = H(C(sorted [(runId, state, stateVersion, settleable)]))`; exit 0.
- **apply** recomputes; fingerprint differs → exit 3 `DX_SETTLE_PLAN_STALE`. For each settleable run, in one transaction of Studio's `Store(data_root)` (`with store.tx() as db`, `store.get("run", id, db)`, `store.put(…, db)`; CN-09): re-check (a)–(d) and that the state is unchanged, then set `state = "failed"`, `cleanup = "unknown"` (unchanged when already `unknown`; never `released`), `reason = "DX_OWNER_GONE_SETTLED"`, `endedAt = now` (if absent), `stateVersion += 1`, `observationVersion += 1`, `dxSettledAt = now`; set the run's operation record `status = "failed"` if it is not already `completed`/`failed`. Output status `applied` with per-run outcome `settled|skipped(<reason>)`; exit 0 iff every settleable run was settled, else 4 `DX_SETTLE_FAILED`.
- Effect: the record is terminal (Studio's active-run count and retention treat it as ended); its evidence stays as it was (`integrity` as found). No formal or Autoverse record is ever written (formal strands remain FU-2).

## 8. Tests
`tests/contract/test_dx_roots.py` (DX-T006):

| Case | Stimulus | Expected |
| --- | --- | --- |
| RR-01 | two launches of `xverse-studio-dx` on one data root, one `kind=run` session each (HTTP) | two distinct root names matching `^l-\d{8}T\d{6}Z-[0-9a-f]{8}$`; second launch's session starts without any retirement; each run record names its root |
| RR-02 | root of launch 1 while launch 1 is running | `flock(owner.lock)` from the test fails (live) |
| RR-03 | 128 ledger entries in the current root (fixture) | dispatch refused `RTL_DEV_RUN_ROOT_FULL` with the restart remedy |
| RR-04 | prune `plan` with `keep=1` and five roots (oldest first): R1 zero claims; R2 one `released` claim; R3 an `attempted` entry; R4 a `released` claim whose run record is `unknown`; R5 newest, one `released` claim | R5 `kept-recent`, R4 `active-run`, R3 `unresolved`, R2 and R1 `removable`; nothing removed |
| RR-05 | prune `apply` with the plan's fingerprint | removable root gone, listed in `pruned-roots.json`; others untouched; exit 0 |
| RR-06 | apply after a new root appeared | exit 3 `DX_PRUNE_PLAN_STALE` |
| RR-07 | prune while Studio runs on the root | exit 4 `DX_ROOT_IN_USE` |
| RR-08 | projection of a run whose root was pruned | `DX_RUNTIME_ROOT_PRUNED`, `integrity unavailable`; run record intact |
| RR-09 | root containing a symlink to a file outside it; prune apply | symlink removed, target untouched |
| RR-10 | interrupted apply (test kills the process after the rename) | next apply removes the `*.pruning-*` leftover |
| RR-11 | settlement `plan` on a fixture data root with: a dev run `unknown` whose root lock is free and whose pid is gone; a dev run `running` whose root lock is held by a live helper process; a formal run `unknown` | first `settleable`, second `not-provable` (`owner-alive`), formal run not listed |
| RR-12 | settlement `apply` with the plan's fingerprint | first run `failed`, cleanup `unknown`, reason `DX_OWNER_GONE_SETTLED`, `stateVersion` +1, operation `failed`; Studio's `Runs.start` no longer counts it as active (a start that was `RESOURCE_BUSY` with four strands succeeds after settling one); formal record byte-identical |
| RR-13 | settlement while Studio runs on the root; stale fingerprint | exit 4 `DX_ROOT_IN_USE`; exit 3 `DX_SETTLE_PLAN_STALE` |
