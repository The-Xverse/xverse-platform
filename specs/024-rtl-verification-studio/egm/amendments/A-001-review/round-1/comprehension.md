# A-001 round 1 — Comprehension Goldfish report

**Role:** Comprehension (naive reader), Mode: REVIEW.
**Read scope:** `egm/amendments/A-001.md` (whole file); the subsection "Closed child environment (amendment A-001)" in `contracts/runtime-and-evidence.md` (lines 71-83); the six `"amendment": "A-001"` entries in `implementation-files.json`. I read nothing else. Terms defined only outside this scope count as gaps when the amendment depends on them to explain what changes, why, or what must be re-verified.
**Standard applied:** `feature-spec-standard.md` (core principle: a fresh engineer can understand the change, its motivation and its risks).

## Paraphrase

### What this proposes

There are two independent changes. First, the Renode 1.17.0 apphost child process gets a fixed environment that replaces the host environment entirely. This applies when the native qualification harness starts it and when Studio's `FixedProcessInstallation` starts it. The environment contains only `DOTNET_EnableDiagnostics=0`, a `HOME` that points to a new private directory inside the per-run working directory, and the existing `XVERSE_TRACE_*` entries. Nothing is inherited. The names and values are hard-coded in trusted source, and the per-run values feed the dynamic launch digest. A launch with any extra entry is refused, and the no-listener/no-child checks count only under this exact environment. Second, six Studio paths are added to the implementation allowlist. These are a new STV-T001 contract test file, narrow changes to two existing tests and to one compatibility checker, so that they accept the new RTL profile, blueprint and seventh schema path, and pin-text updates in two documents.

### How the existing system works, per this document

Before A-001, the contract closed only the three provider-owned `XVERSE_TRACE_*` entries. Everything else was left to "the enrolled fixed installation", which no reviewed document lists. The M0 harness therefore added `DOTNET_EnableDiagnostics=0` on top of an inherited host environment, and nothing recorded that entry in any identity. Without that entry, the .NET apphost opens a listening diagnostics socket. `FixedProcessInstallation` already passes an explicit `env=dict(environment)` to the child and hashes that tuple into a dynamic `installation_digest`, also called launchDigest. The reviewed allowlist (84 paths) gave STV-T001 no test file. Three existing Studio checks hard-code pre-024 facts: seven profiles, every catalog example validates, and six adapter schema paths.

I could paraphrase every section, so no section is incomprehensible. The findings below are places where I had to guess.

## Findings

### A001-R1-C-01 — Major — the identity wording mixes up `installation_digest`, launchDigest and installationDigest
- **Location:** Contract subsection, first paragraph ("includes that tuple in its dynamic `installation_digest` (launchDigest)") and last paragraph ("enter launchDigest and are never compared with the stable installationDigest or a native qualification identity"); amendment Changes item 1.
- **Evidence:** The code attribute `installation_digest` is called dynamic and equal to launchDigest. A few sentences later, "installationDigest" is called *stable* and is something launchDigest must never be compared with. Neither term, nor "implementationDigest", "fixture source inventory" or "native qualification identity", is defined in scope. Trigger 1 says the problem was that "no identity records the extra entry", so the fix depends on which identity records the environment. I cannot tell from the text which identity changes when a constant name or value changes, or whether `installation_digest` in code is the same thing as the stable installationDigest.
- **Recommendation:** Add a short table of identities: name, stable or per-run, what it covers, where it is defined. State which identity changes when (a) a constant environment name or value changes and (b) the private `HOME` or trace nonce changes. Either rename the code attribute reference or state explicitly that `installation_digest` (code) ≠ installationDigest (contract).

### A001-R1-C-02 — Major — refusing an extra environment entry has no failure semantics
- **Location:** Contract subsection, last paragraph ("a launch with any additional entry is a refused configuration, not a weaker pass"); amendment "Required re-verification" ("refusal of an extra environment entry").
- **Evidence:** The text does not say which component checks the environment, at what point (before spawn or at admission), what the caller observes (error code, receipt status, HTTP response) or whether evidence is produced. The names and values are constants in trusted source, so I also cannot tell how an extra entry could reach a launch, or how RV-T004 would stimulate one to test the refusal. The amendment also says "no receipt, manifest or HTTP field" is added, which suggests an existing refusal path is reused, but none is named.
- **Recommendation:** Name the component that enforces the rule and the existing refusal code or outcome it uses. State how the RV-T004 refusal case is constructed, for example by a test-only installation given an extra entry.

### A001-R1-C-03 — Major — re-verification leaves out RV-T001 and the checker and pin-witness changes
- **Location:** Amendment "Required re-verification after acceptance"; allowlist entries for `scripts/check_platform_compatibility.py`, `docs/implementation/baseline.md` and `docs/user/autoverse-from-scratch.md` (all tagged `RV-T001`, `STV-T001`).
- **Evidence:** Three of the six new paths are allocated to RV-T001. The re-verification section mentions only RV-T004, STV-T003/T004 and STV-T001. It never says that the modified compatibility checker must be run, or that the pin witnesses must be checked against "the exact assembled 024 candidate". It explicitly says the two modified tests are outside the Linux regression ledger. That leaves open what evidence shows they pass, and whether the checker is in the ledger.
- **Recommendation:** Add RV-T001 to the re-verification list with its concrete checks: run the checker, update and verify the pin witnesses. State where each modified or new test and the checker produce retained evidence, given that they are outside the 81-selector ledger.

### A001-R1-C-04 — Major — the closed environment was never measured with `XVERSE_TRACE_MODE=vcd`, and re-verification does not cover it
- **Location:** Trigger 2; contract table rows `XVERSE_TRACE_MODE` (`none` or `vcd`) and `XVERSE_TRACE_RUN_ID`/`XVERSE_TRACE_NONCE`; re-verification section.
- **Evidence:** The `env -i` measurement used only `XVERSE_TRACE_MODE=none`. The table says the native harness always uses `none` in M0, which implies Studio can launch with `vcd` plus the run ID and nonce. No requirement anywhere checks a `vcd` launch under the closed environment, either for functional PASS or for no-listener/no-child. STV-T003/T004 only "build the environment exactly as specified". Trigger 2 also does not say that sockets or children were checked during the closed-environment (`env -i`) run. The zero-socket observation came from the earlier inherited-environment runs.
- **Recommendation:** State whether a `vcd` launch under the closed environment is in scope. If it is, add a re-verification case, both functional and no-listener/no-child, and name the task that owns it. Say explicitly that RV-T004 provides the first no-listener/no-child evidence under the closed environment.

### A001-R1-C-05 — Major — the amendment does not identify which code implements the environment change
- **Location:** Amendment Changes and Unchanged ("No platform `src/` change"); contract first paragraph ("The public `FixedProcessInstallation` already launches with `env=dict(environment)`"); re-verification ("STV-T003/STV-T004 build the `FixedProcessInstallation` environment").
- **Evidence:** All six new allowlist paths are Studio tests, scripts and documents. None of them is the native harness or the Studio code that builds the environment. I have to assume those files are already among the 84 allowlisted paths, but the amendment does not say so. "Platform" is also not defined: `FixedProcessInstallation` is "public", and I cannot tell whether it lives in the platform or in Studio, so I cannot tell whether "No platform `src/` change" covers it. The Status line says the "changed behavior" must not be implemented before review, but it does not say where that behavior lives.
- **Recommendation:** List the already-allowlisted paths, with their repositories, that implement the closed environment in the native harness and in Studio, and confirm they need no allowlist change. Define or qualify "platform" in "No platform `src/` change".

### A001-R1-C-06 — Major — the status of the already-modified M0 harness and the meaning of "final successor" are unclear
- **Location:** Status line ("before the changed behavior ... [is] implemented"); trigger 1 ("the native harness added `DOTNET_EnableDiagnostics=0`"); re-verification ("RV-T004 re-qualifies the final successor").
- **Evidence:** The harness already contains the entry, yet the Status forbids implementing the changed behavior until review. The text does not say whether the current M0 harness and its evidence are now nonconforming, are kept as a candidate, or will be replaced. "Final successor" (a successor of what, and final according to which rule) is not defined in scope. Without that, I cannot tell which artifact RV-T004 qualifies, or whether the earlier M0 qualification evidence still means anything.
- **Recommendation:** State how the existing M0 harness revision and its measurements stand: superseded, or kept as evidence only. Name the candidate that RV-T004 must re-qualify. Define "final successor" or replace it with a concrete reference.

### A001-R1-C-07 — Nit — project terms and task IDs are used without glosses
- **Location:** Throughout: "both direct cases", "enrollment" ("must stay invalid until enrollment"), "the eight-member package", "pin witness", "the plan", "the formal lane", "Windows hold", "M2/M3 gates", task IDs RV-T001/RV-T004/STV-T001/T003/T004.
- **Evidence:** None of these is defined in scope. The review scope includes the canonical design "for context", but the amendment is meant to stand on its own. "Both direct cases" carries the most weight because it defines what RV-T004 runs.
- **Recommendation:** Add a few one-line glosses, or a pointer per term to the section of the design or tasks file that defines it. At least define "both direct cases" and the scope of each task.

### A001-R1-C-08 — Nit — the M0 measurements have no evidence reference
- **Location:** Trigger 2; contract table "Reason" for `DOTNET_EnableDiagnostics` ("M0 measured zero sockets only with this entry").
- **Evidence:** The measurements justify the change but do not point to any evidence bundle, log or hash, so a reader cannot locate or check them.
- **Recommendation:** Cite the retained evidence (path and hash) for both measurements and the revision they ran against.

### A001-R1-C-09 — Nit — the lifecycle of the private `HOME` is not stated
- **Location:** Contract table row `HOME`.
- **Evidence:** The directory is created inside the private command working directory. The text does not say who removes it, whether it is retained, or whether its contents (Renode's configuration and lock files) could fall into any working-directory capture, hashing or evidence set defined elsewhere in the contract.
- **Recommendation:** State creation permissions, the cleanup or retention rule, and whether `HOME` contents are excluded from the captured outputs.

### A001-R1-C-10 — Nit — the superseded wording is not identified
- **Location:** Trigger 1 quotes the prior contract's deferral to "the enrolled fixed installation"; Changes item 1.
- **Evidence:** The amendment adds a subsection but does not say whether the earlier deferral sentence is removed or overridden. If both stay, the contract contradicts itself.
- **Recommendation:** Say explicitly which prior sentence or sentences this subsection supersedes, and whether they are removed.

### A001-R1-C-11 — Nit — the profile count and the schema-path count do not obviously match
- **Location:** Allowlist entries `tests/contract/test_profiles.py` ("seven pre-024 profiles ... admit exactly the additional `io.xverse.verification.rtl` 1.0.0") and `scripts/check_platform_compatibility.py` ("fixed list of six; admit exactly the seventh").
- **Evidence:** Profiles go from 7 to 8 while adapter schema paths go from 6 to 7. That is plausible if one pre-024 profile has no adapter schema, but nothing says so, and a reader may suspect an off-by-one.
- **Recommendation:** Add half a sentence explaining why the two counts differ.

### A001-R1-C-12 — Nit — the post-amendment target identity is not stated
- **Location:** Status line (base content set `3753…`); trigger 3 ("84 paths").
- **Evidence:** The amendment gives the base content-set hash and allowlist size but not the resulting size (presumably 90) or the identity of the amended content set or allowlist, which acceptance would bind to.
- **Recommendation:** State the resulting allowlist count and the amended target's content identity, or say where the frozen amendment target's hash is recorded.

## Counts

- Blocker: 0
- Major: 6
- Nit: 6
- Total: 12
