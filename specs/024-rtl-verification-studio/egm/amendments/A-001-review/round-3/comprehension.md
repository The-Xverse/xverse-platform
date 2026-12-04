# Round 3 — Comprehension Goldfish report (A-001 successor 3, A-002)

Mode: REVIEW. Reader: Comprehension Goldfish with no conversation history. Read scope: `egm/amendments/A-001.md`, `egm/amendments/A-002.md`, `egm/amendments/A-001-evidence.json`, the subsection "Closed child environment (amendment A-001)" of `contracts/runtime-and-evidence.md` (plus the M2 trace paragraph that refers to it), and the `implementation-files.json` entries tagged `"amendment": "A-002"`. Some allowlist entries were looked up by path only to check the paths named in the amendments. Standard: `feature-spec-standard.md`.

## Paraphrase — A-001

**What this proposes.** The direct Renode child process no longer inherits the host environment. It gets a complete replacement environment: four variables in trace mode `none` (`DOTNET_EnableDiagnostics=0`, a private `HOME`, a private `TMPDIR`, `XVERSE_TRACE_MODE`) and six in `vcd` (adding the run ID and nonce). The direct Renode child is the one launched by the platform harness `run.py` and by Studio's `renode.verilator` provider. `HOME` and `TMPDIR` point into a per-run `<child-env>` directory with mode 0700. The directory is created empty before launch and removed after the child exits. The harness validates the dict before launch, reads the child's `/proc/<pid>/environ` back as a witness, and records a sanitized `childEnvironment` object. Before launch, a refusal or creation failure records `RTL_INSTALLATION_UNAVAILABLE`. A cleanup failure records `RTL_CLEANUP_FAILED`. Studio builds the same tuple with a pure function. A unit test checks it, and Studio relies on the harness's native qualification instead of a runtime check. RV-T004 (platform) re-qualifies and re-packages on a new "final successor" commit. STV-T004 (Studio) adds the builder and its test.

**How the existing system works, per this document.** Today `run.py` launches Renode with `{**os.environ, ...DIRECT_ENVIRONMENT}` (host environment plus `DOTNET_EnableDiagnostics=0`). It records `environmentAdditions` in the case summary. The contract listed only additive trace variables on an unspecified base. The measurements show three things: without the switch, Renode opens a .NET diagnostics listener; it needs a writable `HOME`; and without a private `TMPDIR` it extracts and loads a native library under the shared `/tmp`. The existing RV-T004 evidence `rv-t004-m0-native-qualification` (commit `d05ef0fc2`) qualified the old behavior and is to be superseded.

## Paraphrase — A-002

**What this proposes.** Studio commit `613fed7c` (task STV-T001) added a static catalog blueprint `m55-rtl-reference`. The design makes it deliberately invalid (it has unresolved artifact tokens) so it can be inspected but not executed. The commit also registered an eighth XDL profile, `io.xverse.verification.rtl`. That breaks seven existing Studio checks that hard-code seven profiles, six namespaces, or "every example is valid". A-002 adds nine Studio files to the allowlist (84 → 93) and extends one existing entry. It then specifies exact edits E1–E9 to those checks, the compatibility config and the baseline document. E10 is a new contract test file with eight tests that pin the blueprint's inert behavior, digests and refusal rules.

**How the existing system works, per this document.** Studio has a profile registry, an example catalog, project/validation/preflight HTTP endpoints and a compatibility checker. The checker pairs adapter schema paths with namespaces and classifies schema origin by list index. `docs/implementation/baseline.md` is a checker-enforced witness of the pinned platform revision (`PLATFORM_REVISION`). The m55 example currently produces six specific schema diagnostics. Its preflight returns `blocked` without creating a run. One test, `test_communication_projections`, already fails at `d1bfbe04` for an unrelated reason.

Both paraphrases could be written. No section is too unclear to paraphrase, so no Blocker is raised on that ground.

---

## Findings — A-001

### R3-C-01 (A-001) — Major — cleanup of `<child-env>` on pre-launch refusal paths is unspecified
- **Location:** A-001 "Implementation" step 3; contract "`<child-env>` directory" and "Native harness behavior"; regression test `test_child_environment_refuses_preexisting_child_env`.
- **Evidence:** Removal is specified only "after the child is observed exited" (step 3; contract: "removes … after the child is observed exited"). The regression tests cover four refusals that happen after the case directory was created and before launch: an extra entry, a missing entry, a wrong value and a wrong `HOME`. In each case no child exists, so the stated removal trigger never fires. For `refuses_preexisting_child_env`, the directory belongs to the test. Deleting it, or leaving it, is equally undefined. The regression assertions check only the failure code, the `unread` witness and that no process ran. They say nothing about the directory afterwards.
- **Why it matters:** These are failure semantics, and readers must guess them. One reader might leave orphaned 0700 directories under `<build-dir>/child-env/`. Another might recursively delete a directory the harness did not create, which is the very case the "fails if the path already exists" rule protects against.
- **Recommendation:** State what happens on a refusal before launch. For example: "a `<child-env>/<runId>` that this call created is removed without following symlinks; a pre-existing path is never touched; removal failure records `RTL_CLEANUP_FAILED`". Add the matching assertion to each regression test.

### R3-C-02 (A-001) — Major — the re-verification pytest command names paths that do not exist as written
- **Location:** A-001 "Required re-verification and retained evidence", first bullet.
- **Evidence:** `pytest examples/rtl-cosim/m55-apb3/tests/test_runner.py tests/test_package.py tests/test_direct_capture.py`. The allowlist places `test_package.py` and `test_direct_capture.py` under `examples/rtl-cosim/m55-apb3/tests/`. The command takes the second and third arguments relative to the current directory. From the repository root, that is `tests/…`, a different location. The command also names no working directory.
- **Why it matters:** This is the literal command whose argv and exit status must be kept as evidence. A copied command either fails to collect tests or runs other tests, and the evidence would not show which.
- **Recommendation:** Give three full repository-relative paths and the working directory, for example `cd <repo-root> && pytest examples/rtl-cosim/m55-apb3/tests/{test_runner,test_package,test_direct_capture}.py`, written out in full.

### R3-C-03 (A-001) — Nit — "final successor" spans two commits
- **Location:** Terms, "Final successor"; "RV-T004 commit sequence".
- **Evidence:** The term is defined as "the clean platform commit … that RV-T004 qualifies". The sequence then creates a source-origin commit followed by a separate provenance commit, and qualifies "that clean tree".
- **Recommendation:** Say that the final successor is the provenance commit (the second one).

### R3-C-04 (A-001) — Nit — the retained-record shape hard-codes `"mode": "none"`
- **Location:** Contract subsection, "Retained record".
- **Evidence:** The record is "shaped exactly as `{"mode": "none", …}`". The next sentence says what changes "in `vcd` mode" but does not say that `mode` becomes `"vcd"`. `fixed` uses the placeholder `"<mode>"`, but `mode` does not.
- **Recommendation:** Write `"mode": "<mode>"`.

### R3-C-05 (A-001) — Nit — project terms used without definition or link
- **Location:** A-001 step 3, STV-T004 paragraph, and the regression-test bullet; contract "Studio" bullet.
- **Evidence:** `<build-dir>`, `run.resc`, "the harness's direct-children list", "CPU unit", `cpu-prepare`, `HostExecutionPermit`, "unknown-release fencing", "operator-selected trust record" (this one is linked) and `qualify` / `package` (the command form is never given). A fresh reader can infer most of them but cannot confirm them from the read scope.
- **Recommendation:** Add a one-line pointer for each, such as the contract section or the `run.py` symbol, or add them to Terms.

### R3-C-06 (A-001) — Nit — shortened Studio path and unstated allowlist status of the platform files
- **Location:** STV-T004 paragraph; "Implementation" headings.
- **Evidence:** `providers/renode_verilator/execution.py` is described as "an existing allowlisted file". The allowlist path is `services/studio-api/src/xverse_studio/providers/renode_verilator/execution.py`. For the platform files `run.py` and `test_direct_capture.py`, the amendment does not say whether they are already allowlisted for RV-T004. They are, but the reader has to check.
- **Recommendation:** Use full repository-relative paths, and say "already allowlisted for RV-T004" for the two platform files.

### R3-C-07 (A-001) — Nit — retained-evidence destination and supersession mechanics are vague
- **Location:** "Required re-verification and retained evidence".
- **Evidence:** The section says to retain evidence "under `specs/024-rtl-verification-studio/evidence/`" without naming a bundle, and to "mark `rv-t004-m0-native-qualification` superseded" without saying where or how. In `A-001-evidence.json`, the sources cite `loop29 evidence/a001-measurements/…`, but "loop29" is not defined. E1's source is "harness observations" with no path.
- **Recommendation:** Name the new evidence bundle ID and the file or field that records the supersession. Define "loop29", or give a resolvable path.

### R3-C-08 (A-001 / A-002) — Nit — identifier collision E1–E3 versus E1–E10
- **Location:** A-001 "Trigger and basis" (measurements E1–E3); A-002 "Exact edits" (E1–E10); A-002 also has its own "E1" in a table column.
- **Evidence:** The two amendments are reviewed together. "E1" means a measurement in one and a test edit in the other.
- **Recommendation:** Prefix the IDs (for example M1–M3 for the measurements, or A002-E1…).

## Findings — A-002

### R3-C-09 (A-002) — Major — the base Studio commit for the edits and the roles of `213616ca`, `d1bfbe04` and `613fed7c` are not stated
- **Location:** "Why existing Studio checks must change" ("Measured at Studio `213616ca` versus `d1bfbe04`"); E7 ("byte-identical to today's"); E9 ("interim Studio commit `613fed7c`").
- **Evidence:** Three Studio commits appear. Only `613fed7c` is explained (the STV-T001 implementation, called "interim" later). The reader must guess several things:
  - whether `d1bfbe04` is the pre-STV-T001 baseline and `213616ca` the post-STV-T001 head;
  - how `213616ca` relates to `613fed7c`;
  - which commit E1–E10 are applied on top of;
  - what "today's" records 1–6 means in E7.
- **Why it matters:** E7's byte-identity check and the claim that E6 "does not repair or hide" the pre-existing failure can be tested only against a named baseline.
- **Recommendation:** Add a short "Baselines" line, for example: "`d1bfbe04` = Studio before STV-T001; `613fed7c` = STV-T001 implementation; `213616ca` = current head containing `613fed7c`. Edits apply on `213616ca`. E7 'today's' = checker output at `213616ca`."

### R3-C-10 (A-002) — Major — the re-verification pass criterion is undefined, given a known failing test
- **Location:** "Re-verification and retained evidence"; "Why…" paragraph about `test_communication_projections`.
- **Evidence:** The amendment says that `test_communication_projections` "also fails at `d1bfbe04` for a different, pre-existing reason" and that E6 does not repair it. Re-verification then "runs E1–E6 and E10 files", and the final candidate "reruns the same seven test files … in addition to the unchanged Linux regression ledger". No expected exit status or expected failure set is stated. "Linux regression ledger" is not defined or linked.
- **Why it matters:** The workflow says failed evidence cannot support acceptance. A reader cannot tell whether a non-zero pytest exit is expected and acceptable, or which test IDs may fail and with which code.
- **Recommendation:** State the expected outcome per file. For example: "all pass except `<exact test id>`, which fails with `PROFILE_UNRESOLVED` as recorded in ledger `<path>`". Define the ledger or link it.

### R3-C-11 (A-002) — Major — ownership per edit and the platform re-pin sequence are not stated
- **Location:** "Exact edits" (no owner per edit); E9 ("first A-002 implementation commit", "Before the final re-pin, RV-T001 runs…"); "Compatibility impact" ("required by the reviewed plan").
- **Evidence:** The amendment never says which task implements E1–E10. The reader has to infer STV-T001 from the re-verification sentence. The allowlist assigns E7, E8 and E9 to both RV-T001 and STV-T001. E9 introduces "the first A-002 implementation commit" and "the final re-pin" without defining either. Several questions are left open:
  - How many `PLATFORM_REVISION` changes are expected?
  - Which platform commit is the final pin? In particular, is it A-001's "final successor", which changes the platform SHA?
  - Which task performs each commit?
  - In what order do A-001's RV-T004 commits and A-002's Studio re-pin happen?
- **Why it matters:** "Who implements what in which repository" cannot be answered without guessing, and the cross-amendment order decides which SHA goes into the E9 table row.
- **Recommendation:** Add an ownership table: edit → task → repository → commit. Define "final re-pin" by naming the target platform commit, or the rule that selects it (for example "the A-001 final successor"). Order the steps relative to A-001.

### R3-C-12 (A-002) — Major — the E9 "replace exactly" table row is malformed Markdown
- **Location:** E9, first bullet.
- **Evidence:** The replacement row is wrapped in one inline code span that itself contains a backtick-quoted `` `<SHA>` ``. In rendered Markdown the code span ends before `<SHA>`. The bare `<SHA>` then becomes an HTML tag and disappears, and the rest appears as a second span. A reader of the rendered page sees a different literal than a reader of the raw source. It is also unclear whether the second cell's backticks belong to the required text.
- **Why it matters:** The edit is specified as an exact literal replacement in a checker-enforced pin witness.
- **Recommendation:** Put the three replacement literals in fenced code blocks, one per replacement.

### R3-C-13 (A-002) — Major — E10 depends on undefined Studio symbols and contradicts "uses only the installed SDK"
- **Location:** E10 preamble and cases 2 and 4–8.
- **Evidence:** E10 says that the file "uses only the installed SDK and literals". The cases then call Studio modules and classes: `rtl_cosim.apply_enrolled_build`, `rtl_cosim.static_resources`, `rtl_cosim.documents`, `rtl_cosim.serialize`, `rtl_cosim.contract_differences`, `create_app`, `XDLAdapter` and `ProfileRegistry`. Several things are unstated:
  - the import path of `rtl_cosim`, and whether it already exists (presumably added in `613fed7c`);
  - the file that defines "the existing pattern" for the client fixture;
  - what "the recorded probe" is, which supplies the digests;
  - what "RTL extension key" means in case 6;
  - whether `SYNTHETIC` holds only the three named keys.
- **Why it matters:** An implementer cannot write the test file without exploring the Studio code. The "installed SDK only" statement points that exploration the wrong way. The allowlist reason adds "(no platform checkout)", which is probably the intended meaning.
- **Recommendation:** Replace the preamble with "uses only the installed SDK, existing Studio modules `<list with import paths>`, and literals; no platform checkout". Name the fixture's source file. Define "recorded probe" (or drop it, since the digests are given as literals), and define "RTL extension key".

### R3-C-14 (A-002) — Nit — "Nine Studio paths tagged" disagrees with ten tagged allowlist entries
- **Location:** "Allowlist" paragraph.
- **Evidence:** `implementation-files.json` has ten entries with `"amendment": "A-002"`: nine new ones and the extended `config/platform-compatibility.json`. The sentence reads as if exactly nine entries carry the tag.
- **Recommendation:** "Nine new Studio paths … plus the existing `config/platform-compatibility.json` entry, also tagged A-002 (ten tagged entries; total 93)."

### R3-C-15 (A-002) — Nit — the allowlist reason cites a section that does not exist
- **Location:** `implementation-files.json` entry for `tests/contract/test_rtl_blueprint.py`.
- **Evidence:** The reason cites "section 'test_rtl_blueprint.py cases'". A-002 has no such section; the cases are under "Exact edits", item E10. The `test_communication_projections.py` entry says "skip reference_configuration", but A-002 E6 says `continue` and never mentions `reference_configuration`.
- **Recommendation:** Point the reason at "E10" and use E6's wording.

### R3-C-16 (A-002) — Nit — "Preserve" is defined but unused, and there is no "Unchanged" section
- **Location:** "Allowlist" paragraph; overall structure.
- **Evidence:** "'Preserve' means …" is defined, but no edit uses the word. Unlike A-001, A-002 has no "Unchanged" section stating that task IDs, acceptance cases, the receipt roster, other Studio tests, the platform `src/` and so on are unaffected. Only the design hash and "no other line of these files changes" are stated.
- **Recommendation:** Remove the unused definition or use it. Add an "Unchanged" list like A-001's.

### R3-C-17 (A-002) — Nit — the E9 `git diff` guard may conflict with "adds the packaged RTL-verification profile schema"
- **Location:** E9, the replacement row and the final sentence.
- **Evidence:** The new baseline row says that the candidate "adds the packaged RTL-verification profile schema and reference fixture". The guard requires `git diff --quiet 7e6f91e3 <SHA> -- src cmake CMakeLists.txt proto` to exit 0. A reader who does not know where the `xverse_xdl` package sources live cannot tell whether adding the packaged schema touches `src/`.
- **Recommendation:** Add one clause saying where the schema and fixture live (outside `src/`), so that the guard visibly agrees with the row.

### R3-C-18 (A-002) — Nit — assorted undefined or vague references
- **Location:** E7, E8, E9, "Compatibility impact".
- **Evidence:** The following are left undefined or vague:
  - `PLATFORM_REVISION` (file or constant? where?);
  - "selected-file set" and "M0 baseline evidence file" (E7);
  - "recompute only fields the existing checker derives" (E8: which fields?);
  - where the E9 `git diff` and checker results are retained;
  - `RV-AC22`;
  - "Autoverse native bridge".
- **Recommendation:** Give a path or a one-line definition for each, and state the retention location of the E9 results.

---

## Counts

| Amendment | Blocker | Major | Nit |
| --- | --- | --- | --- |
| A-001 | 0 | 2 (R3-C-01, R3-C-02) | 6 (R3-C-03 … R3-C-08; R3-C-08 is shared with A-002) |
| A-002 | 0 | 5 (R3-C-09 … R3-C-13) | 5 (R3-C-14 … R3-C-18) |
