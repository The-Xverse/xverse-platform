# EGM cycle 1 round 3: Comprehension Goldfish report

Mode: REVIEW. Persona: `egm-comprehension`. Standard: `feature-spec-standard.md`.
Target (frozen): `target/platform/025-virtual-silicon-dx/design.md`, with entry points `spec.md` and `START_HERE.md`. I followed references only inside `target/`, into `contracts/*`, `acceptance.md`, `tasks.md` and `sources.md`.
Context: none. I did not read chat history, prior reports, dispositions or other reviewers' output.

## Paraphrase

### What this proposes
025 adds a second, exploratory "developer lane" next to the existing formal RTL verification lane. An embedded developer on a single-user Linux workstation builds a fresh Cortex-M55 ELF in VS Code. A thin CLI (`xverse-dx`) drops the ELF into a local inbox. Studio admits it against a fixed reference memory map. Studio then runs the ELF on the same trusted Renode+Verilator RTL model, which is packaged as an operator-trusted, script-free data release called the HDK. A `kind=run` session records four mailbox words. A `kind=debug` session exposes one GDB connection through a 0600 Unix socket. That socket leads to a stub inside a network-isolated bwrap sandbox. A forwarder filters debugger memory packets aimed at the IP register aperture, so the debugger cannot accidentally clock the RTL. The same session is visible in Studio. All Studio code lives in a new top-level package `xverse_studio_dx`, which is started by a new launcher `xverse-studio-dx`. This keeps the formal lane's identity digests byte-identical.

The CLI authenticates with an ordinary Studio session that the launcher mints (`--local-client`). After every launcher restart, the operator retires the previous dev claims explicitly, through the public Maestro SDK recovery API, using a plan/apply step. The project is delivered in two parts. M1-DX covers the HDK, admission, run, debug, IDE templates and Studio visibility, closed by DX-AC01..14, 16a..e and 17. DX4 adds a headless JUnit regression of the formal lane (`xverse-dx test`), closed by DX-AC15 and 16f, and is scheduled after 024 M2. Nothing is implemented. Feasibility probes P1–P8 are exploratory only.

### How the existing system works, per this document
X-Verse Studio is a local FastAPI and React application bound to 127.0.0.1. Its routes are protected by session, Host, Origin and CSRF middleware. The browser signs in through a single-use bootstrap. 024/002 added a formal lane: provider `renode.verilator` runs one qualified, receipt-bound reference firmware on Renode+Verilator. That firmware must be listed in an operator trust record. The lane produces a firmware verdict and a case assessment, and it refuses any other ELF.

Runs execute through Maestro's `PublicExecutionService`. Each start writes a durable claim, with at most 128 claims per service root, and claims are never deleted. After a backend restart, every earlier claim becomes a predecessor, and new starts are refused until each predecessor has a verified retirement receipt. The formal lane has no retirement surface (FU-1), so after a restart it stays fenced. The formal provider's identity digest hashes every `.py`/`.json` file under `xverse_studio`, `xverse` and `xverse_xdl`. That is why 025 must not touch those packages.

## Findings

### DXC1R3-C-01: The formal lane's post-restart fence contradicts DX-AC01 and is not visible at the entry points
- **Severity:** Major
- **Location:** `acceptance.md` DX-AC01 (stimulus). `spec.md` §5 DX-FR-001 ("formal fence state unchanged") and DX-FR-012 ("repeatable headless formal regression"). `START_HERE.md` "What this is". `design.md` §1 "Predecessor claim / retirement", §3.2 "Formal provider" row, §7.8 FU-1 paragraph, §11 "Formal claims per data root". `contracts/junit-mapping.md` §0. `tasks.md` FP-02.
- **Evidence:**
  - `design.md` §1 says that after a backend restart, the SDK refuses new starts until every predecessor claim is retired.
  - §3.2 says the formal owner fences with `PRIOR_CLAIMS_NOT_RETIRED` unless every prior claim has a verified retirement.
  - §7.8 and `junit-mapping.md` §0 say the formal owner "fences after any restart until predecessor claims are retired (no formal retirement surface exists in 025, FU-1)". JU-14 tests exactly that state.
  - DX-AC01, however, starts from a "Data root with prior formal runs created by `xverse-studio`", relaunches with `xverse-studio-dx`, and then requires the tester to "run both formal cases from the browser". Taken together, the previous points say these runs would be refused.
  - FP-02, in contrast, only compares readiness facts after the relaunch, which is consistent with a fence.
  - The entry points describe `xverse-dx test` as a "repeatable" regression "usable without the developer lane". Only `junit-mapping.md` §0 reveals that it works only on a freshly launched data root, so in practice the CI pattern is one disposable data root per job.
  - FR-001's "formal fence state unchanged" reads as "DX causes no fence". The intended meaning seems to be "the same fence as relaunching with `xverse-studio`", as DX-AC01's expected result states.
- **Why it matters:** A reader cannot tell how DX-AC01 can pass. A reader also cannot tell from `spec.md` or `START_HERE.md` that the existing formal lane becomes unusable after any restart of a data root that already holds runs. That is a material property both of the existing system and of `xverse-dx test`.
- **Recommendation:**
  - State the 024 post-restart fence once at the entry points (`spec.md` §1 or §3, `START_HERE.md`), together with what it means for `test`: fresh data root per invocation series, CI on disposable roots.
  - Make DX-AC01 consistent, for example by having the formal browser runs use a fresh data root or the first launch, or by stating explicitly which launch they run in.
  - Reword FR-001 as "formal readiness and fence state identical to a relaunch with `xverse-studio`".

### DXC1R3-C-02: The undefined `profileNamespace: "io.xverse.development.rtl"` conflicts with "no new XDL profile"
- **Severity:** Major
- **Location:** `contracts/debug-session.md` §2 descriptor `developerSession.profileNamespace`. Compare `design.md` §1 "Experiment-lite parameters", §5 D-DX01 and D-DX20, §17 reinterpretation (14), and `spec.md` §5 DX-FR-001.
- **Evidence:**
  - The design states repeatedly that 025 adds no new XDL profile (D-DX20, §2.3(b), §7.1).
  - The dev lane uses the registered profile `io.xverse.experiment`, and its resource namespace is `org.xverse.studio.rtl-dev` (D-DX01).
  - The dev descriptor nevertheless advertises `"profileNamespace": "io.xverse.development.rtl"`. That identifier appears nowhere else in the package and is not defined.
- **Why it matters:** A naive reader must guess whether a third namespace or profile exists, is registered, or is only a label. Getting this wrong undermines the central "what changes / what stays unchanged" claim (D-DX20), which states that no profile is added because a new one would alter the formal identity.
- **Recommendation:** Either remove the field, or define it in `design.md` §1 as a descriptor-only label. If it is a label, state that it is not an XDL profile, not registered, and not part of any schema, and explain how it relates to `org.xverse.studio.rtl-dev` and `io.xverse.experiment`.

### DXC1R3-C-03: The "DX2 unavailable" sentence and the 024 M2 status blur the milestone picture
- **Severity:** Nit
- **Location:** `design.md` §2.2, the paragraph after the table and the "Original 024 M2" row.
- **Evidence:**
  - "'DX2 unavailable' = policy `debug.enabled=false` …" defines a runtime configuration using the name of a milestone grouping.
  - The next sentence ("DX-AC07 failure prevents M1-DX") implies M1-DX cannot ship without DX2. The reader therefore has to work out why the definition is there at all.
  - The 024 M2 row gives the role ("prerequisite for DX4 only") but, unlike M0/M1 ("done"), never states its current status.
- **Recommendation:** Rename the sentence to describe operator behaviour ("debugging disabled by policy → …") and state that this is not a milestone outcome. Add the current status of 024 M2, for example "not yet delivered".

### DXC1R3-C-04: "Pause qualification" and the `P` variables are undefined in the design, the spec and the acceptance cases
- **Severity:** Nit
- **Location:** `spec.md` §3 ("qualified pause/MMIO semantics"); `design.md` §2.2 (`pauseQualification:"unqualified"`), §3.3 P4, §16 OI-6; `acceptance.md` DX-AC09 and DX-AC10 (`P_base1`, `P_halt`, `P_read`, "`P` unchanged").
- **Evidence:**
  - Only `contracts/debug-session.md` §2 and §8, together with `tasks.md` DX-T003 "Expected outputs", explain two things: `P` is the `STATUS`-poll count that the probe firmware stores in `mailbox.result`, and "qualified" means DX-AC09 passed, so a halt at a breakpoint does not advance the RTL.
  - The canonical design's vocabulary has no entry for either term, although DX-AC09 UNSUPPORTED is a milestone-closure branch.
- **Recommendation:** Add two §1 vocabulary rows, "Pause qualification" and "`P` (probe poll count)", in one sentence each, and reference them from `acceptance.md`.

### DXC1R3-C-05: "Without the developer lane" for `xverse-dx test` still requires the DX launcher
- **Severity:** Nit
- **Location:** `START_HERE.md` "What this is"; `spec.md` §3 Goals and DX-FR-012; `design.md` §7.12, §12 Rollback.
- **Evidence:** `junit-mapping.md` intro says `test` "needs `xverse-studio-dx` launched with the formal flags and `--local-client` only (no `--dx-*`)". None of the entry points says so. §12 Rollback says that with `xverse-studio` "dev lane and CLI unavailable", which by implication includes `test`, but nothing states it.
- **Recommendation:** Add one clause to DX-FR-012 or §7.12: "requires the DX launcher with `--local-client`; does not require `--dx-*`."

### DXC1R3-C-06: `<RR>` is used in `design.md` but defined only in a contract
- **Severity:** Nit
- **Location:** `design.md` §5 D-DX17, §7.7, §12.
- **Evidence:** `<RR>` is defined only in `contracts/evidence-dev.md` §1. The `design.md` §1 row "Dev runtime root" gives the path but not the abbreviation.
- **Recommendation:** Add "(`<RR>`)" to the §1 "Dev runtime root" row.

### DXC1R3-C-07: Test-ID families are referenced without an index
- **Severity:** Nit
- **Location:** `design.md` §3.2 (XS-06), §3.3 (PA-05, NS-01), §2.3 (FP-02, UI-07, UI-10), §13 ("T3, SW tests", "PH, E, FR, DP, LC, SC, FP-01/02", "OW, RT, NS, IS, PA, MM, EV, TT"), §16; `acceptance.md` (L-xx, R-1).
- **Evidence:** Each family is defined in a different place: some in `tasks.md` task bodies, some in individual contracts (for example XS in `evidence-dev.md` §5, RT in `claim-retirement.md` §8). The design never says where to find a family.
- **Recommendation:** Add a short table to §14 mapping each prefix to its defining file and test module.

### DXC1R3-C-08: Several project-specific terms in `design.md` are unglossed
- **Severity:** Nit
- **Location:** `design.md` §4.1 step (5) and §7.11 ("one-use bootstrap", "must restart"); D-DX10 and §7.9 ("kernel teardown", "polled socket witness"); §1 "Developer lane" ("observations only"); §1 "Formal lane" ("two-snapshot oracle"); §7.2 (`UnavailableProvider`, `.recovery-incomplete` check).
- **Evidence:**
  - The bootstrap is explained only in `local-client-credential.md` §1 ("single-use 300 s bootstrap"). Neither the design nor that contract says where the bootstrap is shown; the design only says "print the same three lines as `xverse-studio`".
  - The witness is explained only in `debug-session.md` §5.
  - "Observations" means the four mailbox words, which `debug-session.md` §1 describes.
  - The §7.11 restart requirement implicitly triggers the §4.1 retirement maintenance, but the text does not connect the two.
- **Recommendation:** Add one-line vocabulary entries, or inline clauses, for bootstrap, socket witness, PID-namespace teardown and observation. In §7.11, note that the restart then requires `retire-released`.

### DXC1R3-C-09: The §17 reinterpretations are not readable without the addendum
- **Severity:** Nit
- **Location:** `design.md` §17, the closing paragraph.
- **Evidence:** Items such as "(6) idle lease → disconnect/attach-timeout/lease", "(11) stop-at-entry = zero RAM mailbox" and "(12) exceptions exit 4" each name an addendum concept that the package does not contain. `sources.md` §2 lists only file hashes.
- **Recommendation:** For each item, add a few words saying what the addendum said, or link the relevant section of the current design or contract that now governs it.

### DXC1R3-C-10: The "what changes" summary omits platform-side additions
- **Severity:** Nit
- **Location:** `spec.md` §7; `design.md` §2.3, §12.
- **Evidence:**
  - Spec §7 lists Studio edits and "no platform `src/`/`xdl/` file changes".
  - The new platform tree `examples/rtl-cosim/virtual-hdk/m55-apb3/**` is not mentioned there; it holds the builder, header, notices and sample workspace. It appears only in §3.2 "Native harness", §4.1 and `tasks.md` DX-T003.
  - New Studio frontend files (`DeveloperSessionPanel.tsx`, `dxApi.ts`) are mentioned only in passing.
- **Recommendation:** Add one sentence listing the new files by repository, or a pointer to `implementation-files.json`, so the change set can be read in one place.

### DXC1R3-C-11: Package references point outside the frozen target
- **Severity:** Nit
- **Location:** `START_HERE.md` lines 3 and 15; `design.md` line 5; `spec.md` line 3.
- **Evidence:** `egm/dispositions/*`, `egm/reviews/cycle-1/`, `specs/024-rtl-verification-studio/design_draft.md`, `contracts/runtime-and-evidence.md` and `egm/amendments/A-001.md` do not resolve inside the package. The design's vocabulary does make the core concepts self-contained (A-001, nine phases, formal identity), so this does not block comprehension.
- **Recommendation:** Mark these references as external, by repository and path, or as "not required to read this design".

### DXC1R3-C-12: "MI replays are not acceptance" versus MI-driven acceptance tests
- **Severity:** Nit
- **Location:** `spec.md` §6; `design.md` §14; `acceptance.md` DX-AC10.
- **Evidence:** Spec §6 says "GDB/MI replays … are not acceptance". DX-AC10 is verified with MI stimuli (MM-01..MM-04) against live sessions. Design §14 adds "alone", but the spec does not.
- **Recommendation:** In spec §6, distinguish a recorded MI replay (not acceptance) from live MI stimuli against a real session (acceptance for DX-AC10).

### DXC1R3-C-13: Task numbering does not match execution order
- **Severity:** Nit
- **Location:** `design.md` §13; `tasks.md`.
- **Evidence:** DX-T006 precedes DX-T005, because the CLI depends on the runtime. This is correct per "Depends on", but it is not called out.
- **Recommendation:** Add a one-line note that IDs are stable addendum IDs and that order follows the dependency column.

## Overall comprehension verdict
A fresh reader can understand what the capability is, its actors and deployment model, how the lanes differ, what each contract governs (§17 plus the contract Status headers, which name requirements, tasks and acceptance), and how success is verified (`acceptance.md`, `tasks.md`). The standard's required sections are present: problem, goals and non-goals, architecture, alternatives (§5), and risks (§16).

Two places still force the reader to guess. The first is the formal lane's post-restart fence, which DX-AC01 contradicts and the entry points do not mention (C-01). The second is an undefined profile namespace in the dev descriptor, which conflicts with the "no new profile" boundary (C-02).

## Counts
Blocker: 0. Major: 2. Nit: 11.
