# EGM comprehension review: DX cycle 1, round 1

**Reviewer persona:** Comprehension Goldfish (`agents/comprehension.md`), Mode REVIEW, fresh context, read-only.
**Standard applied:** `resources/document_standards/feature-spec-standard.md`.
**Target (frozen):** `reviews/DX/cycle-1/round-1/target/platform/025-virtual-silicon-dx/design.md`, with entry points `spec.md` and `START_HERE.md`. References were followed only into files inside `target/`: `acceptance.md`, `tasks.md`, `sources.md`, `implementation-files.json`, `contracts/*`, and `studio/003-virtual-silicon-dx/{README,plan}.md`.
**Not read:** 024 documents, the DX addendum, chat history, and other reviewers' reports. All of these are outside the allowed read.

## Paraphrase

### What this proposes

Feature 025 adds a second, exploratory "developer lane" to X-Verse Studio. It sits beside the existing 024 "formal lane", which verifies one qualified reference firmware against an RTL model and returns a verdict. In the developer lane, an embedded developer builds any Cortex-M55 ELF in VS Code. A new stdlib-only CLI, `xverse-dx`, copies the ELF into a local inbox, where the backend admits it by digest against the reference memory map. The CLI then drives the existing Studio project, preflight and run routes and starts a dev run. That run executes Renode+Verilator, using the RTL model packaged as an immutable, operator-trusted "HDK", inside a bubblewrap sandbox with a private network namespace. For debug sessions, the GDB stub is reachable only through a 0600 Unix socket in a 0700 per-workspace directory. Cortex-Debug 1.12.1 attaches in `attach` mode. Studio shows the same run in a developer-session panel. A run produces observations (four RAM mailbox words), never a verdict.

Work is split across two milestones:
- **M1-DX** (DX-T003 to DX-T009) covers the lane, the CLI, the IDE templates, the UI and the live demos.
- **DX4** (DX-T010) adds `xverse-dx test`, which projects formal results into JUnit XML.

New authentication is limited to an opt-in local client credential, a per-launcher-start secret that the CLI exchanges for an ordinary session. Success requires live Linux execution of DX-AC01 to DX-AC16 on an exact candidate pair, an independent review, and explicit user acceptance.

### How the existing system works, per this document

Studio is a local Python (FastAPI/uvicorn) backend on 127.0.0.1 with a React frontend. The browser logs in once through a single-use `bootstrap.json` token. After that, the Host, Origin and CSRF checks guard every mutation. Runs go through a provider-binding abstraction: preflight, an idempotent `POST /runs`, and stop/cancel commands. The formal provider `renode.verilator` enrolls one receipt-bound reference bundle and runs one direct Renode child. Its hardware-result reader refuses other providers. Its process ownership uses the SDK's `FixedProcessInstallation`/`OwnedChild` (pidfd, no PID signals), with claim ledgers capped at 128 per Maestro service root. The formal lane opens no listener. The reference memory map, IP aperture and M0 bundle come from the 024 example `examples/rtl-cosim/m55-apb3`, whose files must not change.

I could paraphrase every section of `design.md`. The parts connect: the vocabulary leads to the inventory, the inventory to the decisions, the decisions to the components, the components to the codes and limits, and those to the plan and verification. The data flow in §3 can be traced step by step to §6.3 to §6.9 and to the contracts. The findings below are gaps where a fresh reader still has to guess.

## Findings

### DXC1R1-C-01: Major. Milestone label scheme (DX2, DX4, DX5, DX6, DX7, M0-DX) is used but never defined

- **Location:** `spec.md` §3 (lines 21, 23) and §6 (line 66); `design.md` §4 D-DX03/D-DX04 (lines 129, 133), §4 intro (line 117), §6.12 (line 298), §12 (line 397), §15 OI-1/OI-6 (lines 427, 432), §16 (line 451); `acceptance.md` DX-AC09 (line 15); `contracts/debug-session.md` §8 (line 125).
- **Evidence:** The only milestone the package defines by content is M1-DX ("= DX-T003…DX-T009"). DX4 is defined only as "= DX-T010" (design line 397). The labels DX5 (waveform correlation), DX6 (custom extension) and DX7 (registry/signing) appear only as parenthetical non-goals. DX2 is never defined, yet it works as a gate outcome: "DX2 stays unavailable" (OI-1), "DX2 pause claims stay off" (OI-6), and "case BLOCKED for DX2 pause claims" (DX-AC09). M0-DX appears twice ("gaps the addendum left to M0-DX") with no definition. A reader cannot tell what DX2 delivers, so cannot tell what is lost when OI-1 or DX-AC09 fails. Nor can they tell whether DX1, DX3 or other levels exist, or why the DX4 milestone is not called "M2-DX". `spec.md` §3 also lists all goals under "Goals (M1-DX and DX4)" without assigning any goal to a milestone.
- **Recommendation:** Add a milestone table to `spec.md` §3 or `design.md` §1 with one row per label (M0-DX, M1-DX, DX1…DX7). Each row should give the content, whether 025 delivers it, defers it or rejects it, and its tasks and acceptance cases. Spell out what "DX2 unavailable" means for a user, for example: "no supported VS Code debugging; GDB CLI fallback only".

### DXC1R1-C-02: Major. Core vocabulary is delegated to a document the reader cannot open

- **Location:** `design.md` §1 (line 13), and terms used throughout.
- **Evidence:** §1 says 17 terms "already defined by 024 §1 … keep that meaning". General engineering terms such as RTL, ELF, MMIO, IRQ, NVIC and APB3 are fine. The project-specific ones are not defined anywhere in the package:
  - From the delegated list: **XDL, Maestro, Argus, X-COM, Provider, Preflight, Frozen inputs, Elephant, Goldfish**.
  - Other 024 concepts that the dev-versus-formal explanation depends on, and that are not in that list either: **Studio** itself (never introduced as a product), "receipt-bound" and "qualified" firmware, "trust record", "firmware verdict" versus "case assessment", "two-snapshot oracle" (design line 17), "fence" or "fenced owner" (lines 243, 256, 390), "A-001 closed child environment / mode-`none` table" (line 275), "024 D03 single-apphost rule" (lines 113, 154), "the 024 nine phases" (line 245), "024 canonical JSON `C` / prefixed SHA-256 `H`" (line 214), "M0 bundle", "Profile" and "Blueprint" (XDL document kinds), and "EGM" (never expanded).

  The difference between the two lanes is one of the questions this review must answer, and the answer rests on "verdict / assessment / receipt / trust". The reader can only infer those terms. For example, `contracts/junit-mapping.md` §3 is the only place that shows a firmware verdict of `fail` can coexist with a case assessment of `pass`.
- **Recommendation:** In `design.md` §1, give each delegated or relied-upon 024 term a one-line, self-contained definition, and keep the pointer to 024 §1 as the authority. At minimum define Studio, Provider, Preflight, Frozen inputs, Maestro service root and claim, Argus source, firmware verdict, case assessment, receipt, trust record, fence, the nine phases, A-001 environment, D03, `C`/`H`, and EGM/Elephant/Goldfish.

### DXC1R1-C-03: Major. The "unchanged" boundary is stated three ways, and the edit list appears to cross it

- **Location:** `design.md` header (line 7), §11 (line 385), §6.10 (line 293); `START_HERE.md` "Rules" (line 31); `tasks.md` rules (line 5); `implementation-files.json` `forbiddenPaths`; `studio/003…/README.md` "What Studio does not do".
- **Evidence:** The package expresses the preserved scope in three different ways:
  - "its 84 reviewed allowlist paths … are **not modified** by 025" (design line 7);
  - "no edit of any 024 file" (START_HERE, tasks.md, design §11);
  - a concrete `forbiddenPaths` list (024 specs, `examples/rtl-cosim/m55-apb3/**`, the formal provider package, and the 001/002 specs).

  Meanwhile, DX modifies Studio files that the formal lane evidently also uses:
  - `host/launcher.py`, which holds the formal `--rtl-*` flags;
  - `api/app.py`, which calls `install_hardware_verification`;
  - `features/hardware/HardwareVerificationPanel.tsx`, the formal hardware panel;
  - six Studio test files and `check_platform_compatibility.py`, which are "A-002-class" edits.

  From the package alone, a reader cannot tell whether any of these are among 024's "84 reviewed allowlist paths". If they are, line 7 contradicts the allowlist. If they are not, the reader still cannot tell what "024 file" means. Spec §7 ("existing routes … unchanged") and §11 ("formal `installationDigest` changes") add further facets but no single statement of the boundary.
- **Recommendation:** Define "024 file" once, for example as "exactly the `forbiddenPaths` of `implementation-files.json`". List every DX-modified file that the formal lane or 024/002 also touches, and state for each what in it stays behaviourally unchanged. Rephrase line 7 so that "84 allowlist paths not modified" cannot be read as "no file in that allowlist is edited", unless that is exactly what it means. If so, state that the Studio files above are not in it.

### DXC1R1-C-04: Major. The DX-AC16 clauses that close M1-DX are not identified

- **Location:** `spec.md` §6 (line 66); `acceptance.md` header (line 3) and DX-AC16 (line 22); `design.md` §12 DX-T009 (line 409); `tasks.md` DX-T009 (line 119).
- **Evidence:** Every milestone statement says M1-DX closes with "the M1-DX clauses of DX-AC16" and DX4 closes with "the final DX-AC16". The DX-AC16 row lists one stimulus and one combined expected result, with no clause marking. Its parts are: regression selection; restart without flags; evidence readable; Windows NOT_RUN; acceptance requested for exact SHAs; no merge before acceptance. A reader cannot tell which of these must pass at M1-DX and which only at DX4. So the success criterion for the first milestone cannot be determined without guessing.
- **Recommendation:** Split DX-AC16 into labelled clauses, for example DX-AC16a to DX-AC16f, each tagged M1-DX or DX4. Alternatively, define two cases. Then refer to the clause IDs in `spec.md` §6, `acceptance.md`, `design.md` §12 and `tasks.md` DX-T009/T011.

### DXC1R1-C-05: Major. The actors look like separate people, but the design requires one Unix account

- **Location:** `spec.md` §2 Actors; `design.md` §6.2 (`principalUid != os.geteuid()`), §6.4 (`st_uid == euid`), §7 threat model; `contracts/local-client-credential.md` §2.
- **Evidence:** `spec.md` §2 lists Hardware engineer, Host operator, Embedded developer, Verification engineer and User as separate owners. The operator "owns" the policy, which bounds the developer. The mechanisms, however, require the Studio launcher, the policy principal, the inbox writer (CLI), the credential reader and the socket client all to be the same effective UID. Design §7 treats "Same local user (developer)" as fully trusted: they can read the data root, ptrace Studio, and so on. The package never says plainly that the deployment model is a single-user workstation where the operator and developer roles are held by the same OS account. A reader of the Actors table could reasonably assume a shared host with an operator-run Studio serving several developer accounts. That model does not work under this design, and the operator-versus-developer separation would give no protection in it.
- **Recommendation:** Add a "Deployment model" statement to `spec.md` §2 or §3. It should say: one Linux workstation; Studio, CLI, VS Code and the GDB client all run as the same Unix user; "host operator" and "embedded developer" are roles that may be the same person but must be the same UID; multi-user hosts are a non-goal. Point to design §7 for the consequences.

### DXC1R1-C-06: Major. The canonical design has no end-to-end setup and usage flow

- **Location:** `design.md` §3 (lines 104–111); compare `studio/003…/plan.md` §3 and `tasks.md` DX-T011.
- **Evidence:** Design §3 starts at "VS Code runs the developer's own build task" (F5). It leaves several prerequisites unstated:
  - The hardware engineer must have run `build_hdk.py`, which needs the operator's 024 formal trust record.
  - The operator must have copied the trust candidate, written a policy with `principalUid` and the bwrap digest, and started `xverse-studio` with the formal flags plus all three `--dx-*` flags (§6.2 notes this implies the formal pair).
  - Studio must therefore be running before F5, since the credential file exists only while it runs.
  - The developer must have installed Cortex-Debug from the pinned VSIX and run `xverse-dx doctor`.
  - The developer must have run `ide-init`, which also creates the Studio project from the dev blueprint and applies the HDK tokens (`cli.md` §5).
  - The browser still needs the bootstrap sign-in to view the session.

  A short version of this flow exists only in the non-canonical Studio `plan.md` §3. The full guide is a future DX-T011 deliverable. A reader of the canonical design cannot work out the one-time setup versus the daily loop, or where `ide-init` and project creation fit, without reading `cli.md` and `dev-xdl.md` §3.
- **Recommendation:** Add a "§3.0 Setup and daily loop" to `design.md` with numbered operator steps (one-time), developer steps (per workspace), and the per-F5 loop. Name the actor and the command for each step, and link to `contracts/hdk.md` §6, `dev-policy.schema.json`, §6.2, `cli.md` (`doctor`, `ide-init`) and `ide-templates.md` §1.

### DXC1R1-C-07: Nit. The prerequisite 024 milestones (original M0/M1/M2) are not described

- **Location:** `START_HERE.md` Gates 2; `design.md` §2.1 (line 45) and §12 (line 397); `tasks.md` line 7; `contracts/junit-mapping.md` line 3.
- **Evidence:** Original M1 is described once ("Studio STV-T004/T006 native runs"). M0 can be inferred from "m0-final bundle". M2 is never described: junit-mapping says only "the formal lane must be stable; it uses only M1 routes". The gates use both "verified" (M0, M1) and "delivered" (M2) without saying whether they differ.
- **Recommendation:** Add one line per original milestone stating its content and the evidence that counts as "verified" or "delivered".

### DXC1R1-C-08: Nit. The HDK file count reads as both 12 and 13

- **Location:** `design.md` §10 ("HDK | 12 files"); `contracts/hdk.md` §2 (13 entries, including `hdk-manifest.json`), §3 `files` ("exactly the 12 roster entries"); `tasks.md` T3-1 ("exactly 12 files").
- **Evidence:** The directory layout lists 13 files. The 12 are the roster entries, excluding the manifest. T3-1's "exactly 12 files" is ambiguous against a 13-file directory.
- **Recommendation:** Say "12 roster files + `hdk-manifest.json` (13 files total)" in §10 and in T3-1.

### DXC1R1-C-09: Nit. Probe P7 is cited but not described, and the original OI-2/OI-4 risks are lost

- **Location:** `design.md` §2.3 (P1–P6 only), §15 OI-2/OI-4; `spec.md` §10 ("probes P1–P6"); `sources.md` §5 ("P1–P7").
- **Evidence:** OI-2 and OI-4 are "CLOSED by exploratory probe P7", but P7 has no row in §2.3, and spec §10 counts only P1–P6. The OI rows replaced their original risk statement with the closure text, so the reader cannot see what risk was open.
- **Recommendation:** Add a P7 row to §2.3, update spec §10, and keep the original risk text in OI-2 and OI-4 next to the closure.

### DXC1R1-C-10: Nit. The "three new routes" count does not match the route table

- **Location:** `spec.md` D-DX02 ("three dev routes"); `design.md` D-DX02 (line 124, "three new read/admission routes (§6.6)") versus the §6.6 table (five rows, including `POST /api/v1/session/local-client`); Studio README ("three new routes").
- **Evidence:** The reader has to work out that "three" means three paths under `/dx` or `dx-session`, with GET and POST on admissions counted once and the local-client session route excluded.
- **Recommendation:** State the count precisely, for example "four new dev endpoints on three paths plus one new session route".

### DXC1R1-C-11: Nit. Stop-reason semantics are incomplete for `kind=run` and for two enum values

- **Location:** `design.md` §6.7 (trigger table headed "debug kind"; stop-reason enum), §8 reason-code-to-state mapping; `contracts/debug-session.md` §7; `contracts/cli.md` §5 `run`.
- **Evidence:**
  - A `kind=run` wall-clock timeout is reported as `lease-expired`, although the vocabulary ties "lease" to debug sessions.
  - `startup-timeout` and `ownership-unknown` are in the closed enum, but no trigger row produces them.
  - §8 does not map `DX_OBSERVATION_MISSING`, `DX_CONNECTION_REJECTED` or `DX_EVIDENCE_INVALID` to `stopped` or `failed`.
  - `xverse-dx run` defines exits for `run-completed`, `failed` and cleanup `unknown/failed`, but not for a `stopped` run with `lease-expired` and cleanup `released`.
- **Recommendation:** Add a `kind=run` trigger table and triggers for every enum value. Complete the reason-to-state mapping or state that it is informational. Define the `run` exit code for every stopped reason other than `run-completed`.

### DXC1R1-C-12: Nit. "The addendum" is used as an authority but never introduced

- **Location:** `spec.md` header ("the DX addendum `xverse-dx`"); `design.md` lines 5, 117, 121, 151, §16; `sources.md` §2.
- **Evidence:** Several rejections read "rejected by the addendum". The package does not say what the addendum is, who authored it, or what authority it carries relative to this design. `sources.md` §2 gives only its hashes. Under the standard's Alternatives Rule, a rejection rationale should be concrete. Where a concrete trade-off is also given, as in D-DX09(a), this is acceptable.
- **Recommendation:** Define "DX addendum" in §1 in one sentence: its origin, its status as input, and that this package supersedes it where §16 says so.

### DXC1R1-C-13: Nit. Several acronyms are unexpanded

- **Location:** `design.md` §14, START_HERE, header.
- **Evidence:** REF-002 and SADS (§14 explains the register but never expands SADS), EGM, and HDK in START_HERE before its definition. "Elephant design package" (START_HERE line 3) will mean nothing to a new reader.
- **Recommendation:** Expand each on first use.

### DXC1R1-C-14: Nit. The CLI's Problem mapping omits HTTP 413

- **Location:** `contracts/cli.md` §3 "Server `Problem` mapping"; `design.md` §8 (`DX_FIRMWARE_TOO_LARGE` 413).
- **Evidence:** The mapping lists 401/403, 409/412/422, 429, 5xx and connection errors. The server's 413 `DX_FIRMWARE_TOO_LARGE` is not covered. The exit-3 list includes the CLI-side `DX_ELF_TOO_LARGE` but not the server code.
- **Recommendation:** Add 413 to the exit-3 mapping.

### DXC1R1-C-15: Nit. What happens to the dev lane when formal enrollment is refused is unstated

- **Location:** `design.md` §6.2, §11 Rollout.
- **Evidence:** `--dx-hdk` requires `--renode-root`, and therefore the formal flag pair, and dev enrollment runs "after the formal enrollment". §11 says rollout is "opt-in by the three launcher flags", which leaves out the fact that the formal flags are also required. A reader cannot tell whether a refused formal enrollment also makes the dev lane unavailable.
- **Recommendation:** In §6.2, state the dev-lane outcome when formal enrollment is refused. In §11, say that enabling the dev lane needs the formal flags as well.

### DXC1R1-C-16: Nit. The word "run" carries three meanings

- **Location:** `design.md` §1 "Session"; §6.5; `cli.md` §5.
- **Evidence:** "Run" means a Studio run record, the session kind `kind=run`, and the CLI command `xverse-dx run`. §1 handles this, but sentences such as "a run that exposes a GDB endpoint" (for `kind=debug`) need care to read.
- **Recommendation:** Add one sentence to §1 that separates the three meanings.

## What reads well

- `design.md` §2.2 ties every design consequence to an inspected source location, and §2.3 ties every security decision to a measured probe.
- §3 (data flow) maps cleanly onto §6 and the contracts.
- §16's contract index states in one line what each contract governs.
- The numbered list of addendum reinterpretations in §16 is a strong aid to comprehension.
- `acceptance.md` names the stimulus, the expected observables and the implementing tests for every case, and states that BLOCKED is never PASS.
- The maturity statements are consistent everywhere: PLANNED, NOT_RUN, and probes are exploratory.

## Counts

- Blocker: 0
- Major: 6 (C-01 to C-06)
- Nit: 10 (C-07 to C-16)
- Total: 16
