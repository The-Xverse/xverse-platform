# EGM cycle 1 round 4 — Comprehension Goldfish report

Mode: REVIEW. Scope: `target/platform/025-virtual-silicon-dx/design.md` (frozen), entry points `spec.md` and `START_HERE.md`; references followed only inside `target/` (contracts `cli.md`, `claim-retirement.md`, `junit-mapping.md`, `local-client-credential.md`, `debug-session.md`, plus `acceptance.md` and `tasks.md`). Standard: `feature-spec-standard.md`. No other context was used.

## What this proposes

025 adds a *developer lane* next to the existing 024 *formal* RTL verification lane. An embedded developer builds a new Cortex-M55 ELF in VS Code. The ELF goes through an inbox to Studio, where it is checked against a reference memory map under an operator policy. It then runs on the same trusted Renode + Verilator model, which is packaged as an independently trusted, script-free HDK. The developer can debug it with Cortex-Debug over a 0600 Unix socket to a GDB stub inside a network-namespaced bwrap sandbox. Two layers stop accidental debugger reads of the IP register aperture: GDB memory regions and an RSP filter. Studio shows the same session.

All Studio code lives in a new top-level package `xverse_studio_dx`, started by a wrapping launcher `xverse-studio-dx`. That launcher delegates to the unchanged `xverse-studio` `main()` and patches `create_app` in-process, so the formal identity digests stay byte-identical. A stdlib CLI `xverse-dx` authenticates with a session that the launcher mints. Dev-lane claims become "predecessors" after every restart. They must be retired by an explicit plan/apply launcher maintenance mode while Studio is stopped. Capacity is never restored: there are 64 claims and 256 receipts per runtime root, and after that the operator rotates `runtimeRootName`.

A headless formal JUnit regression (`xverse-dx test`, DX4) runs only against a launcher marked `--formal-disposable-root`, because it consumes formal claims. Delivery is M0-DX (this design gate), then M1-DX (DX1–DX3, DX-AC01..14/16a..e/17), then DX4 (DX-AC15/16f, gated on 024 M2). DX5–DX7 are deferred.

## How the existing system works, per this document

Studio is a local FastAPI + React application bound to 127.0.0.1. It is started with a data root, and its providers execute runs through the Maestro SDK `PublicExecutionService`. Every start writes a durable claim, with at most 128 per service root, and claims are never deleted. After a backend restart, the SDK refuses starts while any earlier claim lacks a verified retirement receipt. The formal 024 owner has no surface to create retirements (FU-1), so a formal data root that holds formal claims is fenced after any restart. DX does not change this. A launcher killed during a run leaves a Studio run record in `unknown`, which stays ACTIVE and counts toward the global four-active-run limit. The formal identity hashes every `.py`/`.json` file under `xverse_studio`, `xverse` and `xverse_xdl`.

Both paraphrases could be written without guessing for every section. The document is substantially self-contained, and the vocabulary (§1), boundary (§2.3), setup loop (§4.1), retirement (§7.8) and contract index (§17) connect. The two gaps below concern launcher configuration and the headless regression's precondition.

## Findings

### DXC1R4-C-01 — Major — "formal flags" is undefined and used inconsistently across the three launcher configurations
- **Location:** design.md §7.2 flag table (rows `--formal-disposable-root` and `--dx-retire-released`), §7.12; §4.1 step (4); `contracts/claim-retirement.md` §7 command lines; `contracts/cli.md` §5 `test`; `contracts/junit-mapping.md` header.
- **Evidence:**
  - In §7.2, the rule for `--formal-disposable-root` says it "requires `--renode-root`", but the quoted error message says "requires the formal flags."
  - §7.12, `cli.md` and `junit-mapping.md` say `test` needs "the formal flags". The term is not in the §1 vocabulary, and nothing says which of `--renode-root`, `--rtl-reference-bundle` and `--rtl-trust-record` it means.
  - The retirement mode "requires the formal and `--dx-*` flags". The normative command in `claim-retirement.md` §7, however, passes only `--renode-root` plus the `--dx-*` flags, with no bundle and no trust record.
  - Setup step (4) launches the *dev* data root with `--rtl-reference-bundle`/`--rtl-trust-record`. Yet §7.2 makes only `--renode-root` a prerequisite of `--dx-hdk`, and the design does not say whether the dev root must or should also enroll the formal provider.
- **Impact:** A reader cannot determine the exact required flag set for the dev launcher, the retirement maintenance invocation, or the disposable test launcher. If the dev root does enroll the formal provider, the design also never says whether formal runs there are expected. Formal runs would fence that root's formal lane after the restarts that rule (R) makes routine, which is exactly the coupling the "separate data roots" recommendation exists to avoid.
- **Recommendation:** Define "formal flags" in §1 as an explicit set, for example `--renode-root --rtl-reference-bundle --rtl-trust-record`. Make the §7.2 rules, their messages and the `claim-retirement.md` §7 commands agree with that set. For each of the three launcher configurations (dev root, retirement maintenance, disposable test root), state which formal flags are required, optional or irrelevant, and why. State whether formal runs are intended on the dev root.

### DXC1R4-C-02 — Major — The headless regression's required formal project on a fresh disposable root has no stated creation path
- **Location:** design.md §4.1 "Formal regression", §7.12; spec.md DX-FR-012; `contracts/junit-mapping.md` §0 and §2; acceptance.md DX-AC15.
- **Evidence:** `xverse-dx test --project ID` requires "a formal `m55-rtl-reference` project with an applied enrolled tuple" (`junit-mapping.md` §2). The supported CI pattern is "a fresh disposable Studio data root per job" (§0), and DX-AC15 runs "live on a fresh data root". A fresh data root has no projects. No document in the package says how the formal project is created and its tuple applied on that root without a browser: no CLI command, no route, no 024 procedure reference. The `xverse-dx` command list has no formal-project creation. "Headless" and "fresh root per job" therefore depend on an unstated setup step.
- **Impact:** A reader cannot reproduce DX-AC15 or set up the CI job without guessing. It is unclear whether this step is a browser sign-in (which would contradict "headless"), an existing 024 HTTP route sequence, or something DX must add.
- **Recommendation:** In §7.12 and `junit-mapping.md` §0, state the exact headless steps that create the formal reference project and apply the enrolled tuple on a fresh root, naming the existing routes, a CLI command or a 024 procedure. Alternatively, state that this step is out of scope and how DX-AC15 provisions it. Also state how the CLI is pointed at the disposable launcher (`--data-dir` → credential `dataRootKey`; distinct `--port` when it runs beside the dev launcher). That binding is currently only discoverable in `cli.md` §2 and `local-client-credential.md` §3–§4.

### DXC1R4-C-03 — Nit — The "Fence" definition does not match either lane's actual remedy
- **Location:** design.md §1 "Fence"; §7.7 last sentence; §7.8; `claim-retirement.md` §6.
- **Evidence:** "Fence" is defined as "refusing all new runs until host maintenance". But the formal fence has no maintenance in 025 (FU-1), and the root is effectively spent. The dev `fenced` state has no maintenance either: its remedy is a new `runtimeRootName`. The maintenance-recoverable state is `retirement-required`, which §1 does not name. A reader can conflate `fenced` with `retirement-required`.
- **Recommendation:** Add the three dev owner states (`available`, `retirement-required`, `fenced`) and their remedies to §1, and make the "Fence" definition accurate for both lanes.

### DXC1R4-C-04 — Nit — DX1/DX2/DX3 are worded differently in spec and design
- **Location:** spec.md §3 milestones; design.md §2.2.
- **Evidence:** The spec lists DX1–DX3 as milestones and describes DX2 as "isolated debug attach with qualified pause/MMIO semantics". The design says they are "descriptive groupings, never accepted separately", puts the IDE templates (DX-AC06) into DX2, and allows DX-AC09 to be UNSUPPORTED (so the semantics are not necessarily "qualified").
- **Recommendation:** Copy the design's wording, "descriptive groupings, never accepted separately", into the spec, add IDE templates to DX2, and replace "qualified" with "measured (qualified or unsupported)".

### DXC1R4-C-05 — Nit — Whether development *must* use its own data root is stated with different strength
- **Location:** spec.md §3 Goals ("on its own data root, recommended"); design.md §2.1 ("the recommended deployment"); START_HERE.md "Know this first" ("Therefore development uses its own data root").
- **Evidence:** START_HERE reads as a rule, while the spec and design read as a recommendation. None of them states what goes wrong if development shares the verification engineer's formal data root: rule (R) restarts would fence that root's formal lane once it holds formal claims.
- **Recommendation:** Use one strength everywhere, and give the one-line consequence of not following it.

### DXC1R4-C-06 — Nit — The MMIO opt-in is described but never named in design or spec
- **Location:** design.md D-DX06 ("unless opt-in"); spec.md DX-FR-008 ("explicit opt-in").
- **Evidence:** The mechanism is the CLI flag `--allow-mmio-debugger-reads` (`cli.md` §5 `debug`), which the design and spec never mention.
- **Recommendation:** Name the flag in D-DX06 and DX-FR-008.

### DXC1R4-C-07 — Nit — "Formal retirements … are unaffected" refers to something that does not exist
- **Location:** design.md §2.3, final sentence of the first paragraph.
- **Evidence:** The paragraph says "formal retirements, receipts, trust and history are unaffected". The design states elsewhere that no formal retirement surface exists (FU-1), which makes the claim confusing.
- **Recommendation:** Reword it to "any future formal retirement receipts (FU-1), formal run receipts, trust and history".

### DXC1R4-C-08 — Nit — Undefined or self-referential vocabulary and positional test mapping
- **Location:** design.md §1, §14 test-family table; `claim-retirement.md` §4.
- **Evidence:**
  - `$STUDIO_WT`/`$PLATFORM_WT`, `S1/S2`, `A-002` and "024 D03 single-apphost rule" are defined in §1, but the design body never uses them.
  - `claim-retirement.md` §4 cites "the DX-T009 qualification constant" without naming `PAUSE_QUALIFICATION`, which is defined only in `debug-session.md` §2 and `tasks.md`.
  - The §14 row maps seven prefixes (LA, BD, SC, SCH, PH, DP, FP) to `test_dx_{launcher,boundaries,router,router,policy_hdk,preparation}.py` plus one integration module. This relies on position, and the repeated `router` makes it ambiguous which prefix goes to which module.
- **Recommendation:** Drop the unused terms (or mark them as "used by contracts"), name `PAUSE_QUALIFICATION` where it is cited, and give §14 an explicit one-prefix-per-module mapping.

### DXC1R4-C-09 — Nit — Entry-point links point outside the package, and the reading guidance conflicts
- **Location:** START_HERE.md line 3 (links to `egm/dispositions/…`, `egm/review-status.md`) and line 17 ("Prerequisite reading for the formal lane: …"); design.md line 5.
- **Evidence:** START_HERE renders the `egm/` paths as clickable links, but they do not exist in the package. START_HERE also calls the 024 documents "prerequisite reading", while the design says they are "external context, not required to read this design".
- **Recommendation:** Mark these paths as external in START_HERE, and align "prerequisite" with "not required".

### DXC1R4-C-10 — Nit — The L-16b / DX-AC16b data root is underspecified
- **Location:** acceptance.md DX-AC16b; tasks.md L-16b, L-01.
- **Evidence:** DX-AC16b runs "on the L-01 data root after dev retirement". L-01 (DX-AC01 b) runs only formal cases from the browser and no dev sessions, so it is unclear which dev claims are retired. DX-AC01 also has two roots (a, b), and "L-01 root" refers only to (b) implicitly.
- **Recommendation:** State which dev sessions, if any, are run on that root before the rollback check, and name the root explicitly.

## Counts

Blocker: 0 · Major: 2 · Nit: 8 · Total: 10
