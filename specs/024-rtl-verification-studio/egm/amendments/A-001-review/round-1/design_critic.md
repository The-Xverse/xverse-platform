# A-001 round 1 — Design Critic (Goldfish) report

Mode: REVIEW. Target: frozen `reviews/A-001/round-1/target/` (amendment A-001, amended `contracts/runtime-and-evidence.md`, `implementation-files.json`, `contracts/verification-receipt.md`, unchanged `design_draft.md`, SDK `src/xverse/maestro/execution/process.py`). Read-only Studio inspection at `worktrees/studio-002` (HEAD `613fed7c`). Standard: feature-spec-standard.md. Line numbers refer to the frozen target files.

Overall: the core idea is correct and well placed. A full replacement environment matches the public API (`FixedProcessInstallation.launch` uses `env=dict(self.environment)`, process.py:110-113, so nothing is inherited), and `installation_digest` already covers the environment tuple (process.py:82-85). Identity separation (constants bound through source/implementationDigest, per-run values only in launchDigest) agrees with contract line 86 and design §7. A private `HOME` is a sound isolation measure. The defects are: the rest of the contract was not reconciled with the new subsection, the failure semantics and verification binding are incomplete, the analysis of the child's write locations stops at `HOME`, and two allowlist scopes are stated inaccurately.

---

## Findings

### A001-R1-D-01 — Major — M2 trace section still defines an open, additive environment
**Location:** runtime-and-evidence.md line 188 (unchanged) vs. lines 71-82 (new).
**Evidence:** Line 188: "The enrolled fixed command environment contains exactly these provider-owned **additions** … other process environment entries come only from the enrolled fixed installation." New line 82: "No other name is admitted".
**Problem:** The amendment's own trigger (M0-R1-01) names this sentence as the defect, but the sentence remains normative. There are now two rules for the same environment: (a) a base environment taken from an unenumerated "enrolled fixed installation" plus three additions, and (b) one exact closed set. The contract's header says a semantic disagreement requires an explicit repair. An implementer reading only §M2 can still build an inherited-base environment.
**Recommendation:** Edit line 188 in the same amendment. Replace "additions … other process environment entries come only from the enrolled fixed installation" with a reference to the closed-environment subsection as the only authority. Add a Changes item saying line 188 is superseded.

### A001-R1-D-02 — Major — Presence of `XVERSE_TRACE_RUN_ID` / `XVERSE_TRACE_NONCE` is undefined, and the exact-set rule makes this a refusal risk
**Location:** runtime-and-evidence.md line 80; line 188; verification-receipt.md line 27; amendment trigger 2.
**Evidence:** The table says "Supplied only when the existing trace contract requires them". The existing contract (line 188) never says when they are required. It lists all three as always "contain[ed] exactly". The M0 measurement used "exactly `DOTNET_EnableDiagnostics=0`, a private `HOME` and `XVERSE_TRACE_MODE=none`", so it had no run ID or nonce.
**Problem:** In `none` mode, one reading gives 3 entries (DOTNET, HOME, MODE) and the other gives 5. Line 82 says "a launch with any additional entry is a refused configuration", so the ambiguity is not harmless. The native harness, Studio's preparation code and the refusal test could each choose differently, and one would refuse the other's valid launch. The same question applies to M2 `vcd` qualification (RV-T005) and to Studio M1, where Studio "always supplies its frozen mode".
**Recommendation:** Replace the conditional row with an exact table keyed by mode, for example `none` → {DOTNET_EnableDiagnostics, HOME, XVERSE_TRACE_MODE} and `vcd` → those three plus RUN_ID and NONCE (or the 5-entry set in both modes). State that the same table applies to the harness and to Studio. Note that the M0 measurement covers only the `none` row.

### A001-R1-D-03 — Major — Failure semantics cover only "additional entry"; missing or wrong values, HOME preconditions, error code, phase and owner are unspecified
**Location:** runtime-and-evidence.md line 82; amendment "Required re-verification".
**Evidence:** "a launch with any additional entry is a refused configuration, not a weaker pass." `FixedProcessInstallation.verify` (process.py:91-103) checks only the tuple shape (≤128 entries, no NUL, no `=` in names, unique names). It does not check which names are present.
**Problem:** The dangerous cases are not covered: a **missing** `DOTNET_EnableDiagnostics`, the wrong value (`1`), or a missing, relative, non-private, pre-existing, symlinked or non-writable `HOME`. A missing or bad HOME makes Renode fail its config lock, which would show up later as `RTL_PROCESS_EXITED_UNEXPECTEDLY` rather than a configuration refusal. The amendment also does not say:
- which component enforces the rule (the public API cannot, so it must be a Studio/harness validator);
- when it runs (it must be before acquisition: cpu-prepare, or the pre-`cpu-start` recheck at line 111);
- which code is reported (for example `RTL_INSTALLATION_UNAVAILABLE`, or a native `RunFailure`);
- whether a refusal before launch leaves `launchDigest=null`.
**Recommendation:** Define one exact-equality check over the name set and each fixed value, plus HOME preconditions: absolute, newly created with no-follow and exclusive creation, mode 0700, empty, and inside the owned cwd. Run it immediately before every launch in both lanes. Assign the error code, phase and `launchDigest` behavior. Require tests for an extra entry, a missing entry, a wrong value and a bad HOME, not only an extra entry.

### A001-R1-D-04 — Major — The required "refusal of an extra environment entry" re-verification has no place in the fixed receipt roster, and the receipt cannot show the closed environment was used
**Location:** amendment lines 22, 26; verification-receipt.md lines 69, 77, 81, 83, 103; design §12 RV-AC23.
**Evidence:** The amendment says "Unchanged: … receipts and their schemas" and "RV-T004 re-qualifies … refusal of an extra environment entry". The receipt fixes "direct-capture | **Seven** new tests in … tests/test_direct_capture.py". The full roster is fixed in `requiredCaseIds` and enumerated at line 81 (positive, negative, malformed, stale, oversize, unexpected exit, watchdog). Line 83: "Additional regression tests may be run and retained separately, but do not replace this exact minimal receipt roster". RV-AC23 requires "exact argv/**environment**/tool identities".
**Problem:** The new test is either an eighth roster test, which changes the receipt roster/examples and contradicts "receipts unchanged", or an unreceipted extra regression whose result never reaches the trust-bound receipt. The receipt's `commands` record argv only, so the only binding of "the qualified direct cases ran under exactly this environment" is source inventory (`sourceFilesDigest`). That may be acceptable, but the amendment should say it explicitly. The Studio-side refusal test is not allocated to any named file.
**Recommendation:** Choose one option and write it down. Either (a) state that direct-positive and direct-negative each assert the exact environment before launch, and that the refusal test is a recorded non-roster regression whose evidence lives in the candidate evidence manifest; or (b) amend the roster, examples and schema. Name the Studio test file (for example `tests/contract/test_renode_verilator_preparation.py`) for the Studio refusal cases. State how RV-AC23's environment identity is satisfied: the fixed names/values recorded, with the per-run HOME path redacted.

### A001-R1-D-05 — Major — Isolation stops at `HOME`; other child write locations (TMPDIR/`/tmp`, .NET/Renode runtime temp files) are not analyzed
**Location:** runtime-and-evidence.md lines 78, 82; amendment trigger 2.
**Evidence:** "`PATH`, locale, `LD_*`, `DOTNET_*` …, proxy and display variables are absent." `TMPDIR`/`XDG_*` are removed but no private replacement is given. The stated reason for HOME is to isolate runs and avoid writing operator state.
**Problem:** With `TMPDIR` absent, .NET `Path.GetTempPath()` and any Renode temporary-file handling use the shared `/tmp`. The pinned Renode 1.17.0 apphost may create per-process temporary directories or runtime-extracted native files there; this is a reviewer assumption to verify on the pinned build. If it does: (a) runs are not isolated, despite the stated goal; (b) files left after a SIGTERM fallback build up outside any owned root; (c) any native code loaded from a world-shared directory is outside the "tool closure verification covers … loaded managed/native runtime files" guarantee (contract line 33). The amendment gives no measurement of the child's file-system writes, so the claim of a minimal, complete environment rests only on "PASS was reached".
**Recommendation:** Add an M0/RV-T004 measurement of every path the child creates or opens for writing under the closed environment (for example inotify or strace on the qualified recipe). Then either add `TMPDIR=<private per-run dir>` to the closed set with the same rules as HOME, or record evidence that no `/tmp` writes or loads occur. Record the result as a limitation or as a closed item.

### A001-R1-D-06 — Major — The child-writable HOME subtree inside the retained run cwd is unbounded and does not interact cleanly with retention, recovery and cleanup
**Location:** runtime-and-evidence.md line 78 (HOME inside the per-run command cwd); line 67 ("no automatic claim deletion"); design §11 ("backup/retention inventories are explicitly enumerated"); Studio `retention/files.py` (`inspect_tree`, `MAX_PROOF_FILES=20_000`, `MAX_PROOF_BYTES=64MiB`, `UNSAFE_RETAINED_PATH`).
**Evidence:** HOME is "a newly created backend-owned private directory `home` inside the per-run (or per-qualification-case) private command working directory".
**Problem:** The child, not the backend, decides what goes in this subtree: Renode config, the lock file, possibly monitor history with absolute paths, and .NET caches. The contract bounds every other run artifact by size, but this subtree has no size or count bound. It is not in the cleanup order (line 49: "Reverse cleanup releases the CPU child before staging"). Up to 128 claims are kept with no deletion. Studio retention computes bounded proofs over whole run directories and rejects non-regular paths, so a lock artifact, socket or FIFO, or many cache files, could make a run's retention or recovery proof fail. Absolute host paths in Renode config/history could also enter retained or exported material, which conflicts with the public-safety rules.
**Recommendation:** Say where HOME lives relative to retained evidence, preferably in staging that is removed after release. Bound it, or remove it after `OwnedChild.stop` returns `released` (and keep it, fenced, when the result is `unknown`). Exclude it from retention, backup and export inventories, or state that it is included and bounded. Add a test that retention and recovery proofs pass on a run root after a real child has written its HOME.

### A001-R1-D-07 — Major — The modified existing checks are kept out of final candidate verification
**Location:** amendment line 26; implementation-files.json lines 831-861; design §12 (RV-AC22, line 405).
**Evidence:** "The Linux regression selection ledger is not changed by this amendment; the two modified existing tests are outside its 81 Studio selectors." `scripts/check_platform_compatibility.py` has no allocated verification run at all.
**Problem:** These are exactly the checks whose expectations 024 changes (8 profiles, the RTL example exemption, the seventh schema record). STV-T001 runs them once, early. STV-T002 to STV-T009 later touch profiles, examples and pins, and the final SDK re-pin is still pending (Studio commit `613fed7c`: "final re-pin pending"). A later regression in these checks would then pass unnoticed at the exact final candidate. This conflicts with the requirement to bind verification to the exact candidate revision.
**Recommendation:** Add `tests/contract/test_profiles.py`, `tests/integration/test_model_roundtrip.py`, the new `tests/contract/test_rtl_blueprint.py` and an invocation of `scripts/check_platform_compatibility.py` to the final-candidate selection (STV-T010/RV-T006). If the ledger must stay frozen, state the separate exact-candidate run that covers them.

### A001-R1-D-08 — Major — `docs/user/autoverse-from-scratch.md` is scoped "pin text only, no workflow change", but the pin is part of a workflow, and the re-pin changes that workflow
**Location:** implementation-files.json lines 873-882; amendment trigger 3; Studio `docs/user/autoverse-from-scratch.md` lines 36-42 and 305-306; Studio `providers/autoverse/platform_installation.py:94`; `scripts/build_native_bridge.py:40-42`.
**Evidence:**
- Doc line 305-306: `git clone --branch studio/autoverse-sdk-build-fixes … && git -C … checkout --detach 7e6f91e3…`, under "Use platform source at the **same pinned commit** as the installed SDK".
- Doc line 36-40: narrative claims tied to that commit ("c-ares `1.18.1-1ubuntu0.22.04.4` pin", "Platform library code and CMake are unchanged from 12615d4").
- Code: the Autoverse bridge manifest must equal `PLATFORM_REVISION`, and the bridge build requires `git rev-parse HEAD == PLATFORM_REVISION`.
- Trigger 3 calls these "pin-witness documents that the plan says must be updated together". The design (§11) and Studio plan list only "pyproject/lock/compatibility/PLATFORM_REVISION". Only `baseline.md` is read by the checker; no checker reads the user doc.

**Problem:** Changing only the SHA produces wrong instructions. The named branch may not contain the 024 commit, and the narrative claims describe a different commit. The rule "no workflow change" forbids the correct fix. More importantly, the re-pin invalidates every existing Autoverse native bridge (manifest/revision mismatch), so Autoverse users must rebuild. That is a user-visible compatibility effect, and the amendment does not record it or carry it into RV-AC22 ("touched integration behavior").
**Recommendation:** Rescope this entry as "pin plus the dependent checkout/bridge-rebuild instructions and the commit-specific narrative". Record the Autoverse bridge-rebuild consequence as a compatibility impact, and select the affected Autoverse bridge-admission tests for the final candidate. Alternatively, defer the user-doc edit to the final re-pin. Correct the trigger: the user doc is a witness by convention, not one enforced by the checker or listed in the plan.

### A001-R1-D-09 — Nit — The checker change is described as "admit exactly the seventh path"; the real change also covers namespace pairing and origin/artifact classification
**Location:** implementation-files.json lines 851-861; Studio `scripts/check_platform_compatibility.py:84-97`; `config/platform-compatibility.json` (6 profile records).
**Evidence:** The checker uses `zip(adapter.profile_schema_paths, profile_namespaces, strict=True)` over a 6-entry namespace list. It sets `origin = "installed_platform_distribution" if index == 0 else "studio_owned"` and `artifact = … if index == 0 else path.relative_to(ROOT)`. The seventh schema comes from the installed `xverse_xdl` distribution (Studio `xdl/__init__.py:64`), so the current logic would label it "studio_owned" and either raise or record a host-dependent `.venv` path.
**Problem:** A change made only to "admit the path" fails. A change that loosens classification (for example `index != 0` → installed) would quietly weaken the check. Reviewers cannot judge "no relaxed or skipped check" without the expected record.
**Recommendation:** State the exact expected seventh record (`io.xverse.verification.rtl`/`1.0.0`, origin `installed_platform_distribution`, artifact `xverse_xdl/profiles/rtl-verification-v1.schema.json`, scope string). Key classification by exact path identity, not by index.

### A001-R1-D-10 — Nit — "No existing test is weakened" overstates; the exact edits should be specified
**Location:** amendment line 22; implementation-files.json lines 831-850; Studio `tests/integration/test_model_roundtrip.py:60-63`; `tests/contract/test_profiles.py:19, 283-305`.
**Evidence:**
- `assert mine == tool and mine["valid"]` holds for every example. The amendment would "exempt exactly m55-rtl-reference and assert its six expected unresolved-artifact diagnostics".
- `test_profiles.py` hard-codes `== 7`. Its `sources` map and its `expected_maturity` expression ("prototype" only for native-runtime) must change for the RTL profile, which Studio registers as `prototype`.

**Problem:** Exempting the RTL example removes its validity assertion. That is a deliberate, narrow weakening, not "no weakening". The amendment also does not say that Studio/CLI agreement (`mine == tool`) is kept for the RTL example, which is the main point of that test. "Six diagnostics" cannot be checked through the existing de-duplicated `codes` set. The `expected_maturity` edit changes an existing assertion expression.
**Recommendation:** State: keep `mine == tool` for all examples; for `m55-rtl-reference` only, invert the validity expectation and assert the exact diagnostic multiset (code plus location). List the `test_profiles.py` edits (count 7→8, the added `sources` entry, `expected_maturity` adding `rtl-verification` → `prototype`).

### A001-R1-D-11 — Nit — The list of per-run values omits `XVERSE_TRACE_MODE`
**Location:** runtime-and-evidence.md line 82.
**Evidence:** "only the private `HOME` path and trace run/nonce are per-run values". From M2 onward the mode is selected per run from the frozen profile (line 188: "The backend maps the frozen profile to these values").
**Recommendation:** Name the mode as a per-run value taken from a closed enum, also bound through plan/functionalConfigDigest.

### A001-R1-D-12 — Nit — The evidence in trigger 2 is from a different recipe than the normative one
**Location:** amendment line 8.
**Evidence:** Under `env -i`, "the reference firmware reached its PASS mailbox value and the process **exited normally**". The normative script must not quit until an owned `stop.json` arrives (contract line 125). Zero sockets were measured under the inherited environment plus the entry, not under the closed environment.
**Problem:** No single measurement yet covers closed environment + capture/wait/stop recipe + no-listener/no-child. RV-T004 re-qualification is correctly required, but the rationale presents the measurements as stronger than they are.
**Recommendation:** Name the recipe used in each measurement, and state that neither measurement is evidence for the final recipe.

### A001-R1-D-13 — Nit — No alternatives recorded
**Location:** amendment (whole); feature-spec-standard "Alternatives Rule".
**Problem:** The amendment proposes one path without weighing alternatives such as: inherit-and-filter, rejected because the base is unenumerated; the narrower `DOTNET_EnableDiagnostics_IPC=0`; a Renode config-path CLI option, if the pinned 1.17.0 CLI has one, instead of overriding HOME; a private `TMPDIR` (see D-05); a HOME outside the retained run root (see D-06).
**Recommendation:** Add a short "Alternatives considered" section with a concrete rejection reason for each.

### A001-R1-D-14 — Nit — Unchanged documents still state the old allowlist size
**Location:** runtime-and-evidence.md line 113 ("the84 production paths … remain unchanged"); verification-receipt.md line 103 ("The package member count and84-path allowlist remain unchanged"); amendment trigger 3 (84 paths). implementation-files.json now has 90 `files`.
**Recommendation:** Update both statements to "84 reviewed paths plus 6 A-001 paths (90)", or reword them without a count. Without this, a verifier that checks the count against the prose fails.

---

## Counts

- Blocker: 0
- Major: 8 (D-01 … D-08)
- Nit: 6 (D-09 … D-14)
- Total: 14
