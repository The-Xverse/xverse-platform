# EGM cycle 1 round 5 — Comprehension Goldfish report

Mode: REVIEW. Target (frozen): `target/platform/025-virtual-silicon-dx/design.md`, with entry points `spec.md` and `START_HERE.md`. I followed references only into files inside `target/`: `contracts/runtime-roots.md`, `contracts/local-client-credential.md`, `contracts/cli.md` §1–§6, `contracts/debug-session.md` §1–§5 and §7, `contracts/junit-mapping.md` §0–§3, `contracts/evidence-dev.md` §6, `acceptance.md`, and the header of `tasks.md`. Standard: `feature-spec-standard.md`. I used no other context.

## What this proposes
025 adds a second, exploratory **developer lane** next to the existing 024 **formal lane** for RTL co-simulation of a Cortex-M55 + APB3 IP reference system (Renode + Verilator). An embedded developer builds a fresh ELF in VS Code. A thin CLI `xverse-dx` drops the ELF into a local inbox, where Studio admits it against the reference memory map under an operator policy. The ELF then runs (`kind=run`) or is debugged (`kind=debug`) against a separately trusted, script-free **virtual HDK**, which is built from the qualified 024 M0 bundle. Debugging uses Cortex-Debug over a 0600 Unix socket into a network-namespaced bwrap sandbox. A two-layer filter (GDB memory regions plus an RSP packet filter) stops accidental debugger reads of the IP register aperture. Studio shows the same session.

All Studio code goes into a new package `xverse_studio_dx` with its own launcher `xverse-studio-dx`. That launcher hands every non-DX option to the unchanged `xverse-studio` launcher and injects the dev provider, a launcher-minted CLI session, a one-use browser sign-in exchange, graceful signal handling and an offline prune mode. As a result, the formal implementation and installation digests stay byte-identical.

Each launch uses a fresh **dev runtime root**, so the SDK's predecessor-claim rule never fires in the dev lane. Old roots are pruned offline. A separate headless formal regression, `xverse-dx test` with JUnit output (DX4), runs only on a launcher started with `--formal-disposable-root` on a root that holds no formal claims.

Milestones:
- **M0-DX:** this design package.
- **M1-DX:** DX1–DX3, closed by DX-AC01..14, DX-AC16a..e and DX-AC17.
- **DX4:** headless JUnit, closed by DX-AC15 and DX-AC16f after 024 M2.
- **DX5–DX7:** deferred.

## How the existing system works, per this document
Studio is a local FastAPI and React application bound to 127.0.0.1. It keeps a data root, a session store (cookie, CSRF token, one-use 300 s bootstrap) and generic runs, preflight and retention, and it limits Studio to four active runs across all providers. The 024 formal provider `renode.verilator` runs one trust-listed reference firmware and produces a firmware verdict and a case assessment. Its identity hashes every `.py`/`.json` file in `xverse_studio`, `xverse` and `xverse_xdl`.

The platform SDK (`PublicExecutionService`) writes one durable claim per run start, at most 128 per service root. After a restart it refuses starts in that root until each predecessor claim is retired. The formal lane has no way to retire claims (FU-1). A formal data root that holds claims is therefore fenced after any Studio restart (`PRIOR_CLAIMS_NOT_RETIRED`).

A run whose backend task is lost across a restart becomes `unknown`. It stays counted as active, which is a "strand", and settling it is follow-up FU-2.

Overall the package is largely understandable: the vocabulary in §1 is self-contained, the preserved boundary has a single definition (§2.3), and the restart, fence and root rules in START_HERE, spec §1 and design §2.1 and §7.8 now agree. The findings below are what remains.

## Findings

### DXC1R5-C-01 — Major — "Studio's existing reacquisition rule" is undefined and contradicts the inventory
- **Location:** design.md §7.2 "Signals and shutdown" (last sentences); acceptance.md DX-AC11 (l)(m)(n); design.md §3.2 row "Runs".
- **Evidence:**
  - §7.2 says that after the DX fallback the dev session's "Studio record is settled from its terminal report at the next start (Studio's existing reacquisition rule) unless the fallback was abandoned or the process was SIGKILLed".
  - The inventory (§3.2 "Runs") describes the only start-up behavior it records: "at app start every ACTIVE run becomes `reconciling` and a backend-task run whose task is gone becomes `unknown`/cleanup `unknown`".
  - "Reacquisition rule" and "terminal report" appear nowhere else in the package.
  - On a second Ctrl+C, the lifespan shutdown (`runs.shutdown()`) is skipped (§7.2). Only the dev owner is closed by the fallback. The next start uses a *new* dev runtime root, so it is unexplained how Studio finds the previous session's terminal report.
  - DX-AC11 (m) nevertheless expects "after relaunch its run record is terminal (no strand)".
- **Why it matters:** the central claim that routine signals never strand (D-DX21, DX-FR-010) rests on this mechanism. From the inventory, a reader would conclude that a double Ctrl+C *does* produce an `unknown` strand. The reader cannot work out how the record becomes terminal, or which component reads which file.
- **Recommendation:**
  - Add the reacquisition rule to §3.2 with its source location: what Studio reads at start, from where, and when a run becomes terminal instead of `unknown`.
  - State how the rule locates a session of a previous launch's runtime root (for example through `dxRuntimeRootName` and the dev binding).
  - Alternatively, state that the fallback writes the terminal Studio record before exit.

### DXC1R5-C-02 — Major — Inconsistent statement of which shutdown paths strand runs, and for which lanes
- **Location:** spec.md DX-FR-010 (last clause); design.md D-DX21, §7.2, §7.8, §11 "Stranded runs"; runtime-roots.md §7.
- **Evidence:**
  - DX-FR-010 says the launcher shuts down gracefully on SIGINT, SIGTERM, SIGHUP and a second Ctrl+C, "so only hard kills strand Studio run records".
  - §7.2 and §11 add a third path, "abandoned fallback" (a third Ctrl+C).
  - The fallback closes only `dev_binding`. On a second Ctrl+C the lifespan shutdown is skipped, so active formal (or Autoverse) runs on the same data root are not cancelled by anyone. Nothing says whether they strand. This is relevant because the disposable formal root runs under `xverse-studio-dx`, and DX-AC01(b)/DX-AC16b mix both lanes on one root.
- **Why it matters:**
  - The requirement text, which is the acceptance anchor, makes a broader promise ("Studio run records") than the design mechanism delivers (dev sessions only).
  - The requirement also omits a strand path that the design admits.
  - Strands permanently consume one of the four active-run slots (FU-2), so a reader needs to know exactly which events produce them.
- **Recommendation:** make DX-FR-010, D-DX21, §7.2, §11 and runtime-roots §7 use one list of strand-producing events (SIGKILL, power loss, abandoned fallback). Scope the claim explicitly to dev sessions, and state what happens to a non-dev run active during a double Ctrl+C. If that behavior is unchanged 024/002 behavior, say so.

### DXC1R5-C-03 — Major — Unclear whether running both lanes on one data root is supported
- **Location:** spec.md §3 Goals ("on its own data root — required for supported use"); design.md §2.1 ("Data roots (requirement for supported use)"); design.md §7.2 option table ("The formal bundle/trust flags are optional and not recommended on a development root"); acceptance.md DX-AC01 (a)(b), DX-AC16b.
- **Evidence:**
  - Spec and §2.1 call a separate development data root a *requirement* for supported use.
  - The §7.2 option table calls formal flags on a dev root "optional and not recommended", so the launcher accepts them.
  - The acceptance cases that gate M1-DX run both lanes on one root: DX-AC01(b) launches R_F with "formal flags + `--dx-*` + `--local-client`", and DX-AC16b runs a dev session on R_F. DX-AC01(a) also enrolls the dev lane on a retained formal root.
  - No sentence reconciles "required" with "allowed and acceptance-tested".
- **Why it matters:** the separation of data roots is the main operator-facing rule of this successor. A reader cannot tell whether the combined configuration is (a) unsupported but tolerated, (b) supported with a stated consequence (the formal fence after restart), or (c) used only as a test fixture. The answer decides whether a combined-root defect is a product bug.
- **Recommendation:** state the support status of the combined configuration in one place (§2.1). If it is "tolerated, not supported", add a sentence to DX-AC01 and DX-AC16b explaining that the combined root is a deliberate identity and rollback fixture, and that it does not imply support. Alternatively, have the launcher warn on stderr when formal and `--dx-*` flags are combined.

### DXC1R5-C-04 — Major — The M0-DX acceptance criterion cannot be determined from the package
- **Location:** spec.md §3 (M0-DX "accepted under the recorded EGM closing rule"); design.md §2.2 row M0-DX, §13 row DX-T002; START_HERE.md Gates 1; tasks.md DX-T002; design.md §1 row "EGM".
- **Evidence:**
  - Every place that defines M0-DX completion defers to `egm/review-status.md`, which is declared external and "not required to read this design".
  - The in-package hints disagree:
    - The glossary defines EGM "convergence = two consecutive clean rounds".
    - START_HERE says this successor is "the final repair before one confirmation round".
  - Nothing says what "clean" means (zero Blocker/Major?), or what happens if the confirmation round reports Blockers or Majors.
  - Nothing says whether M0-DX additionally needs explicit user acceptance. Gate 3 mentions only main integration.
- **Why it matters:** one of the reader's core questions is what each milestone delivers and how its success is verified. For the milestone this package itself closes, the reader must guess the pass condition.
- **Recommendation:** state the closing rule inline in START_HERE Gates or §2.2. For example: "M0-DX closes when one fresh three-role round reports 0 Blocker and 0 Major; otherwise …; user acceptance of M0-DX is / is not required". Also reconcile the glossary's "two consecutive clean rounds" with it.

### DXC1R5-C-05 — Nit — RR-04 fixture count does not match its expected classes
- **Location:** contracts/runtime-roots.md §8 RR-04.
- **Evidence:** the stimulus has "`keep=1` and three old roots" (removable, `attempted`, `unknown`), but the expected classes are four: `kept-recent`, `removable`, `unresolved`, `active-run`. The text does not say which root is `kept-recent`: a fourth, newest root, or one of the three.
- **Recommendation:** name the fourth (newest) root in the stimulus.

### DXC1R5-C-06 — Nit — Several project-specific terms are used but not defined
- **Location:**
  - design.md §3.2 and D-DX20: "Autoverse", `--autoverse-root`, "drops Autoverse".
  - junit-mapping.md §0.1/§2: blueprint `m55-rtl-reference` and `rtl_cosim`.
  - design.md §1 "Formal lane": "two-snapshot oracle". "Snapshot" is never defined, although `capabilityDigest` is "frozen into every snapshot".
  - design.md §7.2: `DEV.install_from_launcher`. The `DEV/` prefix is defined only in debug-session.md and tasks.md, not in design §1, which defines only `SDX/` and `SP/`.
  - spec.md DX-FR-012: "case selection" is called "case leaves" in junit-mapping.
- **Recommendation:** add one-line glossary entries (Autoverse = other Studio provider family; snapshot; `m55-rtl-reference` blueprint; `DEV/`), and use one term for the formal case fields.

### DXC1R5-C-07 — Nit — Capacity assumption vs "keep it running"
- **Location:** design.md §11 header ("one launcher start per working day"); §4.1 step (4) ("keep it running"); §4.1 "Restarts: none required by DX".
- **Evidence:** §4.1 tells the operator to keep the launcher running and says no restart is required. At 40 sessions per day, however, a launcher kept running for about 3 days reaches the 128-claim root limit and must be restarted (`RTL_DEV_RUN_ROOT_FULL`). The two statements read as contradictory until the reader works out the arithmetic.
- **Recommendation:** in §4.1, add: "a launcher kept running across days reaches 128 sessions and then asks for a restart; restarting daily avoids this".

### DXC1R5-C-08 — Nit — Consequences of the "new data root" strand remedy are not spelled out
- **Location:** design.md §7.8, §11 "Stranded runs"; runtime-roots.md §7; cli.md `doctor` ("use a new data root").
- **Evidence:** four strands on a development root force a new data root. The package does not say in one place what moving costs the developer:
  - dev history stays on the old root;
  - every workspace needs `xverse-dx retarget --new-project --write`;
  - the credential directory changes with `dataRootKey`;
  - the browser must sign in again.

  These follow from scattered rules, but a reader must assemble them.
- **Recommendation:** list the move steps next to the remedy, or reference the `retarget` data-root-move flow from §7.8.

## Counts
- Blocker: 0
- Major: 4 (DXC1R5-C-01, -02, -03, -04)
- Nit: 4 (DXC1R5-C-05, -06, -07, -08)
