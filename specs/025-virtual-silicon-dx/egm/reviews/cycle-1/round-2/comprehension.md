# EGM cycle 1 round 2 — Comprehension Goldfish report

**Reviewer:** Comprehension Goldfish (naive reader, fresh context, read-only).
**Mode:** REVIEW.
**Target (frozen):** `target/platform/025-virtual-silicon-dx/design.md`, with entry points `spec.md` and `START_HERE.md`. I followed references only into files inside `target/` and did not open `egm/`. Files read: `START_HERE.md`, `spec.md`, `design.md`, `acceptance.md`, `tasks.md`, `sources.md`, `probe-summary.json`, `implementation-files.json` (keys and action summary), every `contracts/*.md`, the `dev-policy.schema.json` description, and `target/studio/003-virtual-silicon-dx/{README,plan}.md`.
**Standards:** `agents/comprehension.md`, `resources/document_standards/feature-spec-standard.md`.

## Paraphrase

### What this proposes
This feature adds a second, exploratory **developer lane** next to the existing **formal** RTL verification lane of feature 024. An embedded developer on one Linux workstation builds a new Cortex-M55 ELF in VS Code. A thin CLI (`xverse-dx`) places the ELF in a local inbox. Studio admits it against the reference memory map under an operator policy. Studio then runs it in Renode with the trusted Verilator RTL model, which is packaged as a separately trusted, data-only "virtual HDK". The run is either an unattended `kind=run` session or a `kind=debug` session. A debug session exposes one GDB connection, but only through a same-user 0600 Unix socket; the GDB stub itself sits in a private network namespace created by bubblewrap. Two layers stop accidental debugger reads of the IP register aperture, which would advance RTL time: generated GDB memory regions, and an RSP packet filter in the forwarder. Studio shows the same session read-only, with stop/cancel controls. A dev run never produces a verdict or assessment. The feature also adds an opt-in local client credential (`--local-client`) so the CLI can get ordinary Studio sessions, and a headless formal regression (`xverse-dx test`) that writes JUnit and does not depend on the dev lane.

Milestones:
- **M0-DX:** this design package, closed by a converged review.
- **M1-DX:** DX1 (HDK, admission, run sessions, CLI core) + DX2 (isolated debug attach) + DX3 (Studio visibility).
- **DX4:** JUnit.
- **DX5–DX7:** deferred.

Success means live execution on the exact candidate pair against DX-AC01–DX-AC16f, an independent review, and explicit user acceptance.

### How the existing system works, per this document
Studio is a local FastAPI + React app bound to 127.0.0.1. It authenticates only through a one-use 300 s bootstrap file that produces a cookie session. It runs providers through preflight → frozen snapshot → run, and the platform Maestro service records a durable claim per run, at most 128 per root, never deleted. Feature 024 (provider `renode.verilator`) runs one receipt-bound, operator-trusted reference firmware against RTL in nine lifecycle phases. It uses a closed child environment (A-001) and a two-snapshot oracle that yields a firmware verdict and a separate case assessment. It refuses any other ELF and has no debugger. 024's M0 bundle (`m0-final`) and M1 Studio runs are prerequisites. The paths listed in `implementation-files.json` `forbiddenPaths` stay byte-identical, while 16 Studio files shared with 024 tasks are edited additively.

I could paraphrase every section, so no section fails comprehension outright. The findings below are places where the parts disagree or where a reader has to guess.

## Findings

### DXC1R2-C-01 — Major — The Studio implementation baseline `d2f11311` is presented both as a known commit and as an unknown future SHA
- **Location:** `design.md` §3.1 table row "Studio verified M1 base" (l. 94) and rebase precondition (l. 98); §2.2 row "Original 024 M1" (l. 58); §16 OI-9 (l. 376); `START_HERE.md` Gates item 2 (l. 19); `sources.md` §1 (l. 12); Studio `README.md` "Base".
- **Evidence:** §3.1 says "plus the M1 repair successor in progress, recorded as **`d2f11311`** when it exists". §2.2 calls `d2f11311` the "verified pair". START_HERE and the Studio README tell the implementer to rebase "onto `d2f11311`, successor of `d15369db`". OI-9 says "`d2f11311` SHA not yet known". The token looks like an abbreviated Git SHA, yet the text says the commit may not exist. The package never says what the "M1 repair" fixes, or whether DX depends on its content.
- **Why it blocks comprehension:** The baseline is the first thing an implementer needs. A reader cannot tell three things:
  - whether `d2f11311` is a real commit to fetch or a placeholder label;
  - which commit the §3.2 inventory actually binds to (`d15369db`, per `$STUDIO_WT`, an undefined variable);
  - what happens if the repair successor gets a different SHA.
- **Recommendation:** Pick one representation:
  - If the commit exists, give the full 40-hex SHA and mark it verified.
  - If it does not exist yet, use a symbolic name (for example `<STUDIO_M1_FINAL>`), state that it is unknown, and state the fallback if it never appears.

  In both cases, add one sentence on what the M1 repair changes and why DX needs it. Define `$STUDIO_WT`, or replace it with the SHA.

### DXC1R2-C-02 — Major — Feasibility-evidence status of the v1.1 sandbox argv contradicts itself (P1–P7 vs P8; "not yet probed" vs "closed")
- **Location:** `design.md` header (l. 4: "probes P1–P7"), §3.3 table (P1–P7 only; P7 row "v1.1 argv re-qualified by NS-01/NS-11", l. 134), §16 OI-2 (l. 369: "Closed by exploratory probes P7 … and P8 (v1.1 argv …)"); `START_HERE.md` l. 3 ("probes P1–P7"); `spec.md` §10 (l. 62: "probes P1–P7"); `sources.md` §5 (l. 53 lists `probe-summary.json` as "P1–P8"; l. 62: "the v1.1 argv adds `--tmpfs /tmp` and `--tmpfs $XDG_RUNTIME_DIR` and is not yet probed"); `probe-summary.json` contains a `P8-argv-v11` entry reporting success.
- **Evidence:** Four places say the evidence set is P1–P7. One place (OI-2) cites P8 as closing OI-2 for the v1.1 argv. `sources.md` says the v1.1 argv has not been probed. The §3.3 table, which the design calls the feasibility-evidence section, has no P8 row.
- **Why it blocks comprehension:** The exact bwrap argv is the isolation mechanism behind DX-FR-006 and D-DX10. A reader cannot tell whether the argv that will ship has any feasibility evidence, or whether OI-2 is open or closed. The package itself stresses keeping exploratory and unproven claims apart, which is exactly what this contradiction undermines.
- **Recommendation:** Add P8 to §3.3 with its observation and consequence. Change "P1–P7" to "P1–P8" in the header, `START_HERE.md` and `spec.md` §10. Correct the `sources.md` §5 limitation sentence, and list the P8 log file with its hash if one exists. If no P8 log exists, say so, and downgrade OI-2 to "partially addressed".

### DXC1R2-C-03 — Major — "What changes" undercounts the existing Studio files modified (16 stated; the allowlist modifies 23)
- **Location:** `design.md` §2.3 (l. 73: "16 Studio files … are edited **additively**"); `spec.md` §7 Compatibility impact (l. 53: "16 shared Studio files edited additively"); compare `tasks.md` DX-T004 step 13 (l. 62) and `implementation-files.json` (23 `modify` entries in `xverse-studio`).
- **Evidence:** `implementation-files.json` also modifies seven existing files that §2.3 and `spec.md` §7 never mention:
  - `tests/contract/test_profiles.py`
  - `tests/integration/test_model_roundtrip.py`
  - `tests/integration/test_project_import.py`
  - `tests/integration/test_project_inspection.py`
  - `tests/integration/test_deployment_variants.py`
  - `tests/integration/test_communication_projections.py`
  - `scripts/check_platform_compatibility.py`

  They appear only as the OI-3 step in `tasks.md`. §2.3 is titled "Preserved boundary (single definition)" and is the only place the design answers "what changes vs. stays unchanged". `spec.md` §7, the compatibility-impact statement, repeats the 16 count with no other existing-file edits.
- **Why it blocks comprehension:** A reader assessing compatibility will conclude that no existing regression test is edited. Yet DX-AC16a ("all pass") runs a regression set that includes these edited tests, which changes what "existing regressions still pass" means. The 16 count is accurate only under the narrow reading "files that 024's allowlist also assigns", and nothing signals that reading.
- **Recommendation:** In §2.3 and `spec.md` §7, give the full count of modified existing Studio files (23), split into 16 shared with 024 STV/RV tasks and 7 existing tests or scripts whose assertions are extended for the dev namespace (OI-3). State that these 7 are part of the R-1 regression set and are edited additively.

### DXC1R2-C-04 — Major — Who produces the HDK is contradictory: the hardware engineer per the actors and vocabulary, the operator per the setup flow
- **Location:** `spec.md` §2 actor table (l. 12: "Hardware engineer | HDK data releases"); `design.md` §1 HDK definition (l. 32: "release by a hardware engineer"); `contracts/hdk.md` §1 ("the hardware engineer's immutable data release"); against `design.md` §4.1 "One-time, operator (same UID)" step 2 (l. 161: operator runs `build_hdk.py`), and the deployment model §2.1 and `spec.md` §2, which name only "host operator" and "embedded developer" as roles of the single UID.
- **Evidence:** The builder takes the host's `--renode-root` and the operator's formal trust file, and the setup flow assigns it to the operator. The hardware engineer never appears in the deployment model or in §4.1. Nothing says whether the hardware engineer runs on this workstation, hands over an HDK directory, or only authors the committed sources (`README.md`, `xverse_ref_ip.h`, `LICENSE-NOTICES.md`) that the operator then builds.
- **Why it blocks comprehension:** "Who uses it" is a basic question for a feature specification. Trust separation ("the HDK is independently trusted data, authorized only by an operator record") depends on knowing who produces the HDK and who authorizes it. A reader cannot tell whether the hardware engineer is a separate person or host, a third role of the same UID, or a role with no runtime presence in 025.
- **Recommendation:** Add the hardware engineer to §2.1 and `spec.md` §2 with a precise scope. For example: "In 025 the hardware engineer's contribution is the committed HDK sources and the qualified M0 bundle; the operator runs `build_hdk.py` on the workstation and authors the HDK trust record. Distributing HDKs from another host is out of scope (DX7)." Make §4.1 step 2 and the `contracts/hdk.md` §1 wording consistent with that.

### DXC1R2-C-05 — Nit — Project-specific identifiers used without definition in the design
- **Location:** `design.md` §2.2 / §2.3 / §3.1 / §3.2 / §13 / §16 / §5.
- **Evidence:**
  - `SP/` prefix (§2.3 table): defined only in `tasks.md` and `contracts/debug-session.md`.
  - `STV-T*`, `RV-T*`, `RV-AC` (§2.2, §2.3): 024 task and case families.
  - "S1 `4201de94`", "S2 evidence" (§3.1).
  - "A-002 class" (OI-3).
  - "SDK" (§3.2 "SDK process ownership", "SDK limits").
  - Model names Astra, Sol, Terra, Luna (§13, `START_HERE.md`).
  - "v1.0" as a design version (§3.3 P7, D-DX06, D-DX13), used as a label without saying it is the round-1 target.
  - "Palladium parity" (`spec.md` §3 non-goals).
- **Recommendation:** Add one-line vocabulary entries, or inline glosses: `SP/` path prefix; STV/RV = 024 Studio/platform task families; S1/S2 = 024 Studio M1 slices; A-002 = the 024 amendment on profile-count tests; "SDK" = Maestro public SDK (`xverse.maestro`); model names = agent model tiers (task-based recommendation only); v1.0 = this design's pre-review version.

### DXC1R2-C-06 — Nit — Vocabulary defines the "024 D03 single-apphost rule" but the design never uses it or states the dev-lane deviation
- **Location:** `design.md` §1 (l. 28); §7.8; `contracts/debug-session.md` §4.
- **Evidence:** The term is defined, but no section says whether the dev lane's three-process tree `bwrap → bwrap → renode` deviates from D03 deliberately and why that is acceptable outside the formal lane.
- **Recommendation:** Add one sentence to §7.8 or D-DX10: "D03 governs the formal lane only; the dev lane launches bwrap (owned) and is not bound by D03." Otherwise, drop the vocabulary entry.

### DXC1R2-C-07 — Nit — §7.7 budget arithmetic uses an undefined "budget" and derives `wallTimeoutSeconds ≤ 300` from arithmetic that does not produce it
- **Location:** `design.md` §7.7 (l. 265).
- **Evidence:** "permit validity `= budget + 60`" never says whether `budget` is `leaseSeconds` (debug) or `wallTimeoutSeconds` (run). The arithmetic yields `leaseSeconds ≤ 3540`. "Hence … `wallTimeoutSeconds` ≤ 300" does not follow from it: 300 is a policy or design choice.
- **Recommendation:** Define `budget` = `leaseSeconds` for debug and `wallTimeoutSeconds` for run (plus any watchdog margin). State the 300 s run cap as a separate decision with its reason.

### DXC1R2-C-08 — Nit — Endpoint count "nine endpoints on seven paths" is arithmetically off (eight distinct paths)
- **Location:** `design.md` §7.6 (l. 260); Studio `README.md` ("nine on seven paths").
- **Evidence:** The §7.6 table lists eight distinct paths:
  1. `/session/local-client`
  2. `/dx/firmware-admissions`
  3. `/dx/firmware-admissions/{id}`
  4. `/dx/firmware-retention/plans`
  5. `/plans/{planId}/apply`
  6. `/plans/{planId}`
  7. `/dx/status`
  8. `/runs/{runId}/dx-session`

  Nine endpoints is correct.
- **Recommendation:** Correct the count to eight, or say which paths are being counted together.

### DXC1R2-C-09 — Nit — Milestone-to-case allocation has gaps: DX-AC06 is in no sub-milestone, and DX-AC12 (DX1) needs DX3 Studio visibility
- **Location:** `design.md` §2.2 table (l. 61–63).
- **Evidence:** DX1 closes with DX-AC01–04, 12, 13; DX2 with DX-AC07–11; DX3 with DX-AC05, 14. DX-AC06 (`ide-init`, DX-T007) appears only in the M1-DX total. DX-AC12's expected result includes "both visible in Studio", which is DX3 behavior.
- **Recommendation:** Add DX-AC06 to DX2. Either note that DX-AC12's Studio clause is verified at DX3, or move DX-AC12 to M1-DX only. Alternatively, state that DX1–DX3 are descriptive groupings, never accepted separately, so per-sub-milestone case lists are informative.

### DXC1R2-C-10 — Nit — DX4's dependency on 024 M2 is stated without a reason, and the contract says DX4 uses only M1 routes
- **Location:** `design.md` §2.2 (l. 59, 65); `contracts/junit-mapping.md` header ("Depends on original 024 M2 being delivered; it uses only M1 routes").
- **Evidence:** A reader cannot see why M2 (VCD, import, comparison, rerun) gates a feature that uses none of it.
- **Recommendation:** Add the reason in one clause (for example, the assembly or re-pin order with 002, or the stability of the `hardware-result` shape after M2). If there is no technical reason, call it a scheduling gate.

### DXC1R2-C-11 — Nit — The acceptance outcome taxonomy omits outcomes the cases themselves use (UNSUPPORTED; NOT_RUN as an expected result)
- **Location:** `acceptance.md` header (l. 3: PASS/FAIL/BLOCKED), DX-AC09 (UNSUPPORTED), DX-AC16d (expected "recorded NOT_RUN"); `tasks.md` DX-T009 Done (l. 110: "PASS … or BLOCKED").
- **Evidence:** A reader cannot tell which status DX-AC09 gets when baselines are nondeterministic and the user accepts the limitation, or whether DX-AC16d counts as PASS when Windows is not run.
- **Recommendation:** Extend the header taxonomy. For example: "UNSUPPORTED = qualified limitation; counts toward closure only with recorded user acceptance (design §2.2)"; "DX-AC16d PASS = NOT_RUN correctly recorded".

### DXC1R2-C-12 — Nit — The evidence bundle format is delegated to a document outside this package
- **Location:** `design.md` §14 (l. 359: "Evidence per 024 §12 manifest rule").
- **Evidence:** The vocabulary claims that "the one-line definitions below are sufficient to read this package", but the evidence manifest rule has no entry. `tasks.md` Rules partly compensates by listing SHAs, argv, tool versions, exit status, bounded logs and hashes.
- **Recommendation:** Summarize the 024 §12 manifest rule in one line in §14, or point to the `tasks.md` Rules list as the operative content.

### DXC1R2-C-13 — Nit — The schema file name `debug-readiness.schema.json` does not match its content (the `xverse.dx-session/1.0` projection)
- **Location:** `design.md` §17; `contracts/debug-session.md` header; `contracts/evidence-dev.md` header.
- **Evidence:** A reader looking for the session projection schema would not guess the file is named "readiness".
- **Recommendation:** Add "(defines the `xverse.dx-session/1.0` projection, including readiness)" to the §17 index row.

### DXC1R2-C-14 — Nit — Several decisions lack the alternatives that the feature-spec standard requires
- **Location:** `design.md` §5: D-DX07 (Linux only), D-DX14 (language allocation), D-DX15 (JUnit of formal results only), D-DX18 (formal capacity accounting).
- **Evidence:** Most decisions list rejected alternatives with reasons; these four do not. For D-DX07 and D-DX14 the reasons can be found elsewhere (ADR-0069 in §3.2, attributes in §10), but rejected alternatives are not named.
- **Recommendation:** Add a short *Alternatives* clause to each. For example: D-DX15, JUnit of dev sessions (rejected: dev runs have no verdict); D-DX18, rotate or delete formal claims (rejected: forbidden by 024).

### DXC1R2-C-15 — Nit — The re-pin procedure embeds a host-specific absolute path
- **Location:** `design.md` §7.1 (l. 224: `url.file://<HOME>/xverse-platform.insteadOf`).
- **Evidence:** A reader on another host has to guess what to substitute. The limitation sentence covers portability by others but does not name the variable part.
- **Recommendation:** Write `url.file://<local platform clone>.insteadOf`, and keep the concrete path only in `sources.md` as an authoring-host fact.

## Counts
- Blocker: 0
- Major: 4 (DXC1R2-C-01, DXC1R2-C-02, DXC1R2-C-03, DXC1R2-C-04)
- Nit: 11 (DXC1R2-C-05 … DXC1R2-C-15)
- Total: 15
