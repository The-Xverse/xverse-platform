# A-001 round 2 — Comprehension Goldfish report

Mode: REVIEW. Target: `target/specs/024-rtl-verification-studio/egm/amendments/A-001.md`. I also read the parts it points into: `A-001-evidence.json`, the subsection "Closed child environment (amendment A-001)" of `contracts/runtime-and-evidence.md` (lines 71-98, plus the M2 trace sentence at line 203 that A-001 names), and the six `implementation-files.json` entries tagged `"amendment": "A-001"`. I read nothing else. Standard: `feature-spec-standard.md`.

## Paraphrase

### What this proposes

A-001 makes two independent changes to feature 024.

(a) **Closed child environment.** The direct Renode apphost child stops inheriting the host environment. This child is launched by the native harness `run_direct_case` in `run.py` and by Studio's `renode.verilator` provider through `FixedProcessInstallation`. It instead receives exactly four variables in trace mode `none` (`DOTNET_EnableDiagnostics=0`, a private `HOME`, a private `TMPDIR`, `XVERSE_TRACE_MODE`) and six in `vcd` (adding the run ID and nonce). A single builder/validator pair creates and checks this tuple before launch. The private directories are mode 0700 and live outside every evidence and retention inventory. A mismatch refuses the launch with `RTL_INSTALLATION_UNAVAILABLE`/`child-environment`. The harness reads `/proc/<pid>/environ` once and two existing roster tests assert that it matches. The directory is removed after release, and a removal failure is `RTL_CLEANUP_FAILED`.

(b) **Studio allowlist.** Five Studio paths are added to the write allowlist, which goes from 84 to 89 paths, and the existing `config/platform-compatibility.json` entry is extended. The amendment lists exact edits so that Studio's existing tests, checker and pin witness accept the new eighth registry profile and the seventh schema record. It also creates `test_rtl_blueprint.py` with eight enumerated cases. Re-verification is assigned per task: RV-T004, STV-T001, RV-T001/STV-T010/RV-T006 and STV-T003/T004/T007.

### How the existing system works, per this document

Today the harness passes the inherited host environment to the Renode child and adds `DOTNET_EnableDiagnostics=0`. The contract described only additive trace variables on top of an unspecified "enrolled fixed installation" base, and no identity records that extra entry. `FixedProcessInstallation.launch` already passes `env=dict(environment)`. Its `installation_digest` (the per-run launchDigest) hashes command, cwd, environment and file contents. This is separate from the stable `installationDigest`. Constants in provider and fixture source are bound by the `implementationDigest` and the fixture source inventory. Without a private `TMPDIR`, Renode extracts and loads a native library under the shared `/tmp`. Studio's existing tests and checker hard-code seven profiles and six schema records, and they classify origin by index 0.

I could paraphrase both parts. Nothing is a Blocker. The gaps are about locating things, and about stating why and what remains.

## Findings

### A001-R2-C-01 — Major — "final successor" vs "final candidate"; the repository of each section is unstated
- **Location:** Terms ("Final successor"); section 2; "Required re-verification" (RV-T001 / STV-T010 / RV-T006 bullet); section 4 `baseline.md`.
- **Evidence:** "Final successor" is defined as "the clean **platform** commit … that RV-T004 qualifies and packages". The re-verification section then says "at the exact **final candidate**", a term that is never defined. Sections 3 and 4 change Studio (`xverse-studio`, per the allowlist entries). Section 2 changes `examples/rtl-cosim/m55-apb3/run.py`, but nothing says which repository holds it. The reader can only infer "platform" from "No platform `src/` file changes" and from the final-successor definition. `baseline.md` re-pins "to the final successor's SHA", which suggests a two-repo candidate (platform SHA plus a Studio commit). Nothing names the Studio side of that pair.
- **Recommendation:** Define "final candidate" as the pair (platform final successor SHA, Studio commit containing sections 3-4), or replace it with "final successor" if they mean the same thing. Put the repository in front of each file in sections 2-4.

### A001-R2-C-02 — Major — STV-T007 test files and section-3 evidence are unnamed
- **Location:** Section 3, last sentence; "Required re-verification", STV-T003/T004/T007 bullet.
- **Evidence:** "STV-T007's retention/backup/recovery tests assert that no `child-env` path appears in any inventory after a real run." No file or test name is given, so the reader cannot tell whether those files are already allowlisted. The re-verification bullet for STV-T003/T004/T007 says only "implement section 3 and its tests". Every other bullet names commands and retained evidence; this one gives neither. The final-candidate list includes `test_renode_verilator_preparation.py` but not the STV-T007 tests. "After a real run" also implies a Renode-backed run, and the environment for that run is not stated.
- **Recommendation:** Name the STV-T007 test file(s) and test names, state that they are existing allowlisted paths (or add them), and say what a "real run" requires. Give this bullet the same shape as the others: what is run, and which argv, exit status and logs are retained where.

### A001-R2-C-03 — Major — why `m55-rtl-reference` is deliberately invalid is not explained
- **Location:** Section 4, `test_model_roundtrip.py`; `test_rtl_blueprint.py` cases 2-3.
- **Evidence:** The amendment inverts `valid` for one admitted example. It requires exactly six `digest`/`sourceRef` diagnostics and calls this "a deliberate, narrow inversion". It never says why the shipped reference blueprint has missing or invalid `/spec/artifacts/{0,1,2}/{digest,sourceRef}`. A reader can piece together from cases 2-3 ("no `sha256:` text", "inspectable but not executable") that the blueprint is inert on purpose. Read alone, though, the edit looks like a test changed to fit a defect.
- **Recommendation:** Add one sentence with the design reason. For example: the reference blueprint intentionally carries no artifact digests or sourceRefs, so that it can never be executed without a user-supplied build. Cite the design or contract clause that requires this.

### A001-R2-C-04 — Major — unclear which listed changes are already applied and which are pending
- **Location:** Header "Status"; section 1; section 4 opening sentence.
- **Evidence:** Section 1 is written as an instruction ("Replace the subsection … with the successor text"; "replace the additive sentence"). The frozen target contract already contains that subsection and the superseding sentence (runtime-and-evidence.md line 203). The allowlist already has 89 entries, with the five new paths and the extended config entry tagged A-001. The status line says only that "implementation of changed behavior and newly listed paths waits for affected review convergence". The reader has to infer that the contract and allowlist edits were made in this successor and that the code and test edits are pending. "Affected review convergence" is also not defined: which reviews, what criterion, and who decides.
- **Recommendation:** Split "Changes" into (i) "Applied in this successor" (contract subsection and trace sentence, the "84"-path statements, allowlist entries) and (ii) "To be implemented after convergence" (sections 2-4 code and tests). Define the convergence gate concretely, for example "zero open Blocker/Major in the next EGM round, then explicit user acceptance".

### A001-R2-C-05 — Major — the compatibility impact omits the amendment's own observable changes
- **Location:** "Compatibility impact"; section 2 (`environmentAdditions` → `childEnvironment`, limitation text).
- **Evidence:** The only compatibility item covers the `PLATFORM_REVISION` move, which the section itself says is "not by this amendment". The amendment's own changes go unmentioned. It renames a retained observation key (`environmentAdditions` → `childEnvironment`), which affects any consumer or comparison of existing harness evidence. It changes the retained build-limitation text. It also drops `PATH`, locale and the rest of the host environment from the child. "Unchanged" says the receipt and manifest schemas are unchanged, but it does not say whether retained observations have a schema or readers.
- **Recommendation:** State that existing qualification evidence carries `environmentAdditions` and that the new evidence carries `childEnvironment`. Say whether anything reads either key, and confirm that earlier qualifications are superseded rather than compared. Note the removal of `PATH`/locale as a behavior change for the child, mitigated by RV-T004 re-qualification.

### A001-R2-C-06 — Major — alternatives cover only the child environment, not the section-4 decisions
- **Location:** "Alternatives considered".
- **Evidence:** All five alternatives concern the child environment. Section 4 makes several design choices with no alternatives recorded:
  - inverting validity for one example rather than making the blueprint valid or excluding it from "admitted examples";
  - classifying by path identity rather than index-based or explicit per-record origin;
  - reclassifying `test_profiles` maturity;
  - dropping `docs/user/autoverse-from-scratch.md` and leaving its 7e6 clone instructions as is.

  The standard's Alternatives Rule applies to every design choice made in the specification.
- **Recommendation:** Add at least one rejected alternative with a concrete trade-off for the roundtrip inversion and for the checker classification. Give a short rationale for leaving the user guide stale, and say whether any user is misled by it.

### A001-R2-C-07 — Nit — trigger 2 attributes the self-quitting probe to E1-E3, but E1 used the normative recipe
- **Location:** Triggers item 2; `A-001-evidence.json` E1 and `limits`.
- **Evidence:** Trigger 2: "Measurements … (E1–E3) … These used a self-quitting probe, not the normative recipe." In the evidence file, E1 is "(normative recipe)" from RV-T004 harness observations, and `limits` says "E2/E3 used the self-quitting probe".
- **Recommendation:** Say "E2-E3 used a self-quitting probe; E1 is from the normative M0 harness with the inherited environment."

### A001-R2-C-08 — Nit — the evidence sources cannot be located
- **Location:** `A-001-evidence.json` `source` fields; archive hash.
- **Evidence:** "loop29 evidence/a001-measurements/strace.log" and "strace2.log" have no root path or repository, and "loop29" is undefined. The archive hash is truncated ("4ba7c68b..."). The contract calls the file a summary, but a fresh reader cannot find the raw logs.
- **Recommendation:** Give a resolvable path, or state that the raw logs are not retained. Give the full archive hash or a pointer to where it is pinned.

### A001-R2-C-09 — Nit — project identifiers are used without a pointer
- **Location:** Throughout.
- **Evidence:** These are used with no link to their definitions:
  - task and requirement IDs: RV-T001/T004/T006, STV-T001/T003/T004/T007/T010, RV-AC22, M0-R1-01;
  - project terms: "Autoverse" and its "native bridge", `PLATFORM_REVISION` (which file it is in), "interim pin", "eight-member package", "formal single-apphost ownership rule", "Windows hold", "M2/M3 gates", "selected file"/"M0 baseline evidence file", `reference-provenance.json`, "typed authoring", "admitted examples", `<build-dir>`, `qualificationId`.

  The "who implements what" question depends on the task IDs.
- **Recommendation:** Add one line pointing to the tasks file and the design/contract sections that define these terms, and say where `PLATFORM_REVISION` lives.

### A001-R2-C-10 — Nit — test cases 4-5 cite "the contract" without naming it
- **Location:** `test_rtl_blueprint.py` cases 4 and 5.
- **Evidence:** "the contract's synthetic static fixture identities" and "the contract's `m1-one-synthetic-build` example tuple" do not say which contract file. Case 5's "the two packaged profile schemas" does not name them. The truncated digests also use inconsistent tail lengths: `505c15bf…1bda0` and `1ccc7b11…eb30a` have 5 trailing hex digits, while the others have 6.
- **Recommendation:** Name the contract file and section, name the two schemas, and truncate the digests consistently (the full values are already referenced).

### A001-R2-C-11 — Nit — section 1 does not locate the "84"-path statements
- **Location:** Changes §1, third bullet.
- **Evidence:** "Replace the two literal '84'-path statements" does not say which file holds each one (`runtime-and-evidence.md` or `verification-receipt.md`) and does not quote them. The reader cannot check that the replacement was made.
- **Recommendation:** Quote both statements and give their files.

### A001-R2-C-12 — Nit — trigger 3 does not name the "three existing Studio checks"
- **Location:** Triggers item 3.
- **Evidence:** The three checks that "encode pre-024 facts" are not named. A reader can only infer `test_profiles.py`, `test_model_roundtrip.py` and `check_platform_compatibility.py` from section 4.
- **Recommendation:** Name them in the trigger.

### A001-R2-C-13 — Nit — the profile/schema count explanation exists only in the disposition
- **Location:** Section 4 (registry count 7→8; seventh `xdl.profiles` record; seventh `profile_namespaces` element); Disposition, Comprehension nits.
- **Evidence:** The body requires 8 registry profiles but only 7 schema records, and does not explain the difference. Only the disposition's parenthetical says "two domain profiles share one schema", and it does not say which two.
- **Recommendation:** Move that explanation into section 4 and name the two profiles that share a schema.

### A001-R2-C-14 — Nit — the harness's environ-mismatch reason and Studio function signatures are not specified
- **Location:** Section 2 run.py bullet; section 3; contract "Runtime witness".
- **Evidence:** If `/proc/<pid>/environ` differs, the harness "fails the case", but no reason code is given. In contrast, refusal and cleanup each have a code. Studio's builder/validator have "the same names and semantics", but their signatures and refusal mechanism (an exception type or a result) are not stated.
- **Recommendation:** Give the reason code for a witness mismatch. Give the Studio signatures, or state that they are identical to the harness signatures.

### A001-R2-C-15 — Nit — no consolidated risks section; version labels are unclear
- **Location:** Document structure; title "(successor 2)"; header "Round-1 findings (retained unedited outside the target)".
- **Evidence:**
  - **Risks.** They are spread across the contract's "Basis and limits" (vcd unmeasured, single host, probe recipe) and the "unknown release" handling. The amendment has no risks/mitigations summary. One risk in particular is not stated: a `child-env` left behind after an unknown release contains absolute-path history.
  - **"Successor 2".** The title says "successor 2" while the status says "proposed successor after review round 1". The relation between successor numbers and review rounds is not explained.
  - **Unlinked references.** The round-1 report location is not linked. "Reviewed predecessor content set" is not explained (which files it hashes).
- **Recommendation:** Add a short "Risks and limits" list that points to the contract. Explain the successor numbering. Link the round-1 reports and say what the content-set hash covers.

## Checks that passed
- Allowlist count: `implementation-files.json` has 89 entries. Five new A-001-tagged paths (indices 84-88) plus the extended `config/platform-compatibility.json` entry match section 4.
- The contract table (4 entries in `none`, 6 in `vcd`), the refusal code, cleanup code, directory locations and roster test names agree with sections 2-3.
- The M2 trace sentence (contract line 203) refers to the A-001 subsection as section 1 requires.

## Counts
Blocker: 0. Major: 6 (C-01 to C-06). Nit: 9 (C-07 to C-15).
