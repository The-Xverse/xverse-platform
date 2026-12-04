# A-001 round 1 — Implementation Readiness Goldfish

**Mode:** REVIEW. **Target (frozen):** `reviews/A-001/round-1/target/` — `egm/amendments/A-001.md`, `contracts/runtime-and-evidence.md` (subsection "Closed child environment (amendment A-001)", lines 71–82), the six `"amendment": "A-001"` entries in `implementation-files.json`, `contracts/verification-receipt.md`, `design_draft.md` (context), `src/xverse/maestro/execution/process.py`. **Read-only context:** platform harness `worktrees/platform-024/examples/rtl-cosim/m55-apb3/run.py` and `tests/test_direct_capture.py`; the Studio files the A-001 allowlist entries name, under `worktrees/studio-002/`.

**Standard:** implementation-readiness-standard.md (Zero-Decision Rule; exact file boundary; actionable per-file steps; specific test cases).

**What is ready.** Several parts can be implemented without guessing:
- The two fixed environment entries are given exactly: `DOTNET_EnableDiagnostics=0` and `HOME=<cwd>/home`.
- The excluded classes are named: `PATH`, locale, `LD_*`, other `DOTNET_*`, proxy and display variables.
- The SDK facts are accurate. `FixedProcessInstallation.launch` passes `env=dict(self.environment)` (process.py:110–113), and `installation_digest` hashes the environment tuple (process.py:82–85).
- The six new allowlist entries are present, and the total is now 90.

The findings below are the decisions that the amendment still leaves to the implementer.

---

## Findings

### A001-R1-I-01 — Blocker — How an extra environment entry is refused and tested is undefined, and the test cannot be placed without changing an exact receipt roster

**Location:**
- A-001.md lines 13 and 26 ("refusal of an extra environment entry").
- runtime-and-evidence.md line 82 ("a launch with any additional entry is a refused configuration").
- verification-receipt.md line 77 (direct-capture is an exact roster of "Seven new tests") and §4 (exact case roster and expectedCount).
- A-001.md line 22 ("receipts and their schemas" unchanged).

**Evidence:**
- **No refusal mechanism exists today.** In the harness, the environment is a source constant: `DIRECT_ENVIRONMENT`, merged as `env={**os.environ, **DIRECT_ENVIRONMENT}` in `run_direct_case`. That function has no parameter or seam through which an extra entry could arrive. Studio will also build the tuple from constants. So the "refusal" needs a new seam, and the amendment does not name one.
- **No failure code is given.** The amendment names no code for the refusal, and the hardware `reasonCodes` vocabulary is closed.
- **No test home is given.** The amendment names no test file or test name, either for the harness or for Studio (`test_renode_verilator_owner.py` or `test_renode_verilator_preparation.py`).
- **The roster conflicts.** RV-T004 must re-qualify "refusal of an extra environment entry". But the receipt's direct-capture check is an exact, closed roster that the qualifier enforces (`check_unittest_result(..., REQUIRED_CASE_IDS["direct-capture"])`). Adding a refusal test to that roster changes the receipt contract, which A-001 says is unchanged. Placing the test in the separately retained `direct-regression` set means the refusal is not bound to the receipt at all.

**Recommendation:** Specify all of the following:
1. A single validating builder in each implementation: for the harness, `run.py` (for example `closed_environment(home, trace_mode, run_id=None, nonce=None)`); for Studio, the named module (preparation.py or execution.py).
2. That builder compares the exact name set and fixed values immediately before `Popen` / `FixedProcessInstallation(...)`. On mismatch it raises a named failure code (reuse an existing one, or state the new code and its vocabulary change). No child is launched.
3. The exact test names and files.
4. Whether the harness test joins the receipt roster. If it does, record the roster and `expectedCount` change as a contract delta. If it does not, state that refusal evidence is the separately retained regression result, and how RV-T004 binds that result to the candidate.

### A001-R1-I-02 — Major — The existing trace-environment paragraph contradicts the closed replacement environment, and the conditional trace entries are undefined

**Location:** runtime-and-evidence.md line 188, not amended. It still says the "enrolled fixed command environment contains exactly these provider-owned **additions** … other process environment entries come only from the enrolled fixed installation". Compare lines 73–82, and the table row "`XVERSE_TRACE_RUN_ID`, `XVERSE_TRACE_NONCE` … Supplied only when the existing trace contract requires them".

**Evidence:**
- **The two sections contradict each other.** Line 188 keeps the additive, inherit-from-enrollment model that M0-R1-01 flagged. The new subsection declares a complete replacement.
- **The trace-entry rule is circular.** The new row defers to "the existing trace contract" for when run-id and nonce are present. That contract (line 188) lists all three entries as always present ("contains exactly"). So it is unclear whether `XVERSE_TRACE_MODE=none` is sent with or without run-id and nonce.
- **The native harness case is only half-specified.** The table says the harness "always supplies `none` in M0". It says nothing about the M2 native trace qualification (`--trace-mode vcd`, RV-T005), which must supply `vcd` plus run-id and nonce.
- **The nonce source is unstated.** Nothing says whether `XVERSE_TRACE_NONCE` equals `captureNonce` or is a separate value.

**Recommendation:**
1. Amend line 188 to refer to the closed table and delete "additions" and "enrolled fixed installation".
2. State the exact entry sets:
   - mode `none`: exactly `{DOTNET_EnableDiagnostics, HOME, XVERSE_TRACE_MODE}`, or the alternative set if that is the intent;
   - mode `vcd`: all five entries.
3. Give the value source for run-id and nonce.
4. Make the same statement for the harness in M0 and in M2.

### A001-R1-I-03 — Major — The private HOME's lifecycle is unspecified: creation phase, creation rules, failure code, cleanup and retention

**Location:** runtime-and-evidence.md line 78 ("newly created backend-owned private directory `home` inside the per-run (or per-qualification-case) private command working directory"). A-001.md line 8.

**Evidence:**
- **The amendment fixes only the name and the parent directory.** It does not state:
  - which phase creates HOME (Studio `cpu-prepare` or `cpu-start`; harness before `Popen`);
  - the creation rules: exclusive creation (`mkdir` without `exist_ok`), mode (for example 0700), no-follow/symlink refusal, and whether the path is used as constructed or resolved;
  - the failure code when creation fails;
  - whether HOME is removed, and when, relative to child release ("Reverse cleanup releases the CPU child before staging and its dependent bindings", line 50);
  - whether HOME is part of the owned staging bindings that cleanup accounts for.
- **In the harness, HOME lands in retained evidence.** Each direct-case `work_dir` sits under `evidence/<qualificationId>/direct/<case>/` (run.py: `direct = evidence / "direct"`, outputDir passed to the tests). So `work_dir/home`, with Renode's `.config/renode` config and lock files, would be retained in the qualification evidence directory unless it is removed. Those files are not in any defined evidence roster, and they may carry host-specific data, which is a public-safety concern.
- **In Studio, HOME's interaction with retention is undefined.** It is unclear whether HOME under a run's cwd is included in or excluded from the STV-T007 retention, backup and restore proofs.

**Recommendation:**
1. Specify the creating phase for Studio and for the harness.
2. Specify exclusive creation with mode 0700, refusal of a pre-existing path or symlink, and the failure code.
3. Specify removal (or explicit exclusion from retained, backed-up and evidence content) after the original child is released, and the failure behavior when removal fails.
4. Name the exact owning functions and files, for example run.py `run_direct_case` and Studio preparation.py or owner.py.

### A001-R1-I-04 — Major — No evidence shows that the qualified child actually ran with the closed environment, and the harness's existing environment record is left undefined

**Location:**
- runtime-and-evidence.md line 82 (identity "through implementation source"; checks "valid only for a child launched with exactly this environment").
- A-001.md line 26.
- run.py `DirectCaseResult.summary()` (`"environmentAdditions": DIRECT_ENVIRONMENT`), written to the retained `harness-observations.json`.
- run.py `BUILD_LIMITATIONS` entry "The direct Renode child ran with DOTNET_EnableDiagnostics=0 …".

**Evidence:**
- **The no-listener pass is not tied to a runtime fact about the environment.** The receipt's `directCases` and `stop` objects carry no environment facts. The only link to the closed environment is that `run.py` is bound by the source inventory. Nothing observes the child's actual environment, for example `/proc/<pid>/environ`, which the harness can read for its own child, alongside the existing `/proc` socket inspection.
- **The existing record becomes unclear.** It is not stated whether:
  - the `environmentAdditions` key in `harness-observations.json` is kept (it would now be wrong), renamed, or replaced by a name-only record;
  - the absolute HOME path may appear in any retained record (public-safety);
  - the build-limitations text is updated (it is part of the build receipt `limitations`).
- **Nothing ties Studio to the qualified environment.** No check requires Studio's constants to equal the harness's qualified constants. The qualification only transfers to Studio if the two sets are identical apart from per-run values. It is also unclear whether Studio performs any runtime no-listener check, or only relies on the native qualification. Line 82 uses "admission checks" without saying which side runs them.

**Recommendation:**
1. Require the direct-case inspection to read `/proc/<pid>/environ` once after launch and to fail the case unless the name set and fixed values match exactly. The HOME value is checked against the expected path but not recorded.
2. Define the retained record: either a sorted list of names plus fixed values, with HOME recorded as the literal `<cwd>/home`, or no record at all. Name the replacement key, or state that `environmentAdditions` is removed.
3. Give the exact updated limitation text.
4. Add a Studio unit test asserting that Studio's name set and fixed values equal the contract table.
5. State explicitly whether Studio performs runtime listener inspection.

### A001-R1-I-05 — Major — The `test_profiles.py` edit scope omits a required assertion change and contradicts "preserve every existing assertion"

**Location:** implementation-files.json entry for `tests/contract/test_profiles.py` (reason text). A-001.md lines 16 and 22. Studio `tests/contract/test_profiles.py`.

**Evidence:**
- **Three edits are needed; the reason text names two of them.**
  1. Line 19: `== 7`.
  2. Lines 279–287: the `sources` dict, which `{entry["namespace"] for entry in listing} == set(sources)` checks against.
  3. Line 306: `expected_maturity = "prototype" if kind == "native-runtime" else "fixture" if kind in {...} else "admitted_integration"`. The registry now assigns `"prototype"` to `kind == "rtl-verification"` (profiles/__init__.py in the STV-T001 commit). This assertion therefore fails unless the expression is changed, and the reason text does not mention it.
- **"Keep all prior assertions" is impossible literally.** Changing `== 7` to `== 8` and changing the maturity expression both modify existing assertions.
- **The new `sources` value is unspecified.** It is not stated whether the entry reads `files("xverse_xdl").joinpath("profiles", "rtl-verification-v1.schema.json")` bytes, or whether a pinned SHA-256 literal is also asserted.

**Recommendation:** Enumerate the exact edits:
- (a) line 19 becomes `== 8`;
- (b) add `"io.xverse.verification.rtl": files("xverse_xdl").joinpath("profiles", "rtl-verification-v1.schema.json").read_bytes()` to `sources`;
- (c) add `kind == "rtl-verification"` to the `"prototype"` branch of `expected_maturity`;
- (d) state whether `declared` and `test_reference_examples_have_no_authored_profile_findings` are expected to pass unchanged.

Reword the invariant as "no existing check is removed or relaxed; listed literals are extended exactly".

### A001-R1-I-06 — Major — The `test_model_roundtrip.py` exemption names no diagnostics and leaves CLI-agreement retention open

**Location:** implementation-files.json entry for `tests/integration/test_model_roundtrip.py` ("Exempt exactly m55-rtl-reference and assert its six expected unresolved-artifact diagnostics"). Studio `tests/integration/test_model_roundtrip.py` lines 50–63.

**Evidence:**
- **"Six diagnostics" cannot be checked with the current helper.** `identities()` reduces diagnostics to `sorted({d["code"] ...})`, a set of codes. Six diagnostics that share one code collapse to a single entry.
- **The expected diagnostics are not given.** The amendment names no diagnostic code(s), JSON pointers or document paths.
- **Other details are left open:**
  - whether `mine == tool` (Studio/CLI agreement, including the null semantic and plan digests) is still asserted for the exempt example;
  - whether only `mine["valid"]` is inverted;
  - whether the example is selected by `examples()[i]["id"] == "m55-rtl-reference"` rather than by index. The test is parametrized by `range(len(examples()))`, and the new example sits at index 6 (inserted before the last).
- **The six tokens are not identified.** The blueprint (`rtl_cosim.py`) contains FIRMWARE_URI/DIGEST, MODEL_URI/DIGEST, BUILD_RECEIPT_DIGEST, IRQ_CONNECTED and TRACE tokens. Which six produce diagnostics is not stated.

**Recommendation:** State the exact expected diagnostic list as `(code, document, pointer)` tuples, and how it is obtained (a new local helper over the full diagnostic lists from both tools). State that `mine == tool` is still asserted, that `valid is False` is asserted, and that the example is selected by id.

### A001-R1-I-07 — Major — "Admit exactly the seventh schema path" leaves the record values and an allowlist dependency undefined

**Location:** implementation-files.json entry for `scripts/check_platform_compatibility.py`. Studio `scripts/check_platform_compatibility.py` lines 77–97. Studio `config/platform-compatibility.json` (`xdl.profiles` has 6 entries).

**Evidence:**
- **The loop fails or produces wrong values for the new path.** It zips `adapter.profile_schema_paths` (now 7 entries) with a 6-element `profile_namespaces`, using `strict=True`. For the new entry it would:
  - compute `artifact` with `path.relative_to(ROOT)`, which raises for, or yields an environment-specific venv path for, the installed-SDK file;
  - set `origin="studio_owned"`, which is wrong for an SDK-packaged file.
- **The record values are unspecified.** The amendment does not give the seventh record's `profiles` value (`[{"namespace":"io.xverse.verification.rtl","version":"1.0.0"}]`), `artifact` string, `origin` or `scope`.
- **The manifest must change, but its allowlist reason does not cover it.** The checker compares its output with `config/platform-compatibility.json` byte-equivalently, so that manifest must gain a seventh `xdl.profiles` record. Its existing allowlist reason permits only "SDK pin witnesses". A-001 does not extend that reason.
- **The selected-file set is undecided, and any drift is unfixable.** It is not stated whether the RTL schema joins the `selected` installed-file hash set. That set is compared with `evidence/studio/M0-linux-baseline/verification.json`, which is not allowlisted. If the assembled 024 candidate changes any of the four selected `xverse_xdl` files, the check fails with `SELECTED_XDL_FILE_DRIFT`, and no allowlisted path can repair it.

**Recommendation:** Give the exact seventh record, field by field. Extend the `config/platform-compatibility.json` allowlist reason to "add exactly this record". State that the selected-file set is unchanged. State the stop rule: if selected-file hashes change, a successor amendment is required.

### A001-R1-I-08 — Major — The pin-witness doc edits are not "pin text only", and the target SHA and its timing are unstated

**Location:** implementation-files.json entries for `docs/implementation/baseline.md` and `docs/user/autoverse-from-scratch.md`. Studio baseline.md line 15 and lines 45–49. autoverse-from-scratch.md lines 36–42 and 304–307.

**Evidence:**
- **Swapping only the hash leaves false statements next to it.**
  - The baseline.md row's admission-scope text says "maintenance successor to 12615d4 for c-ares … Library/API/native source bytes are unchanged", followed by "ADR-0034 records this successor admission".
  - The Autoverse guide says "Platform library code and CMake are unchanged from 12615d4". It also instructs `git clone --branch studio/autoverse-sdk-build-fixes … checkout --detach <sha>`, and a 024 candidate may not be on that branch. That would break the user workflow, which the reason text says must not change.
- **The hash table may need updating.** baseline.md's selected-file SHA-256 table (lines 45–49) is a checker-adjacent witness. Whether it changes is not stated.
- **The target SHA is not available when STV-T001 runs.** "Exact assembled 024 candidate" is not known until platform acceptance. The Studio branch currently holds the interim `ba3439a7`. The amendment does not say whether STV-T001 commits the interim pin or defers the doc edit to RV-T001.

**Recommendation:** For each document, give the exact replacement sentences (including revised admission-scope prose and a decision on the branch name), the SHA source and the task (RV-T001) that performs the final re-pin, and whether ADR-0034's reference is superseded.

### A001-R1-I-09 — Major — `test_rtl_blueprint.py` has categories but no test cases or expected values

**Location:** implementation-files.json entry for `tests/contract/test_rtl_blueprint.py`. A-001.md line 26 ("moves its scratch component checks into").

**Evidence:**
- **The reason gives categories only:** "static unresolved blueprint, schema byte identity, compiler-equivalent identities, revision-chained apply and refusals".
- **The "scratch component checks" are not in the reviewed target.** Design STV-T001 (design_draft.md line 350) gives only outcome prose.
- **Nothing concrete is fixed.** No test names, assertions or expected values are given. Examples: the expected schema SHA-256, the unresolved-token pointers, which refusals and their codes, and the Deployment-then-Scenario revision sequence.

**Recommendation:** List each test function, with its inputs and its exact expected values and codes. The list must be enough for a reviewer to compare the file against it.

### A001-R1-I-10 — Nit — Environment tuple order is unspecified

**Location:** runtime-and-evidence.md line 73.

**Evidence:** `installation_digest` canonicalizes `environment` as an ordered array (process.py:82–85). Different orderings therefore produce different launchDigest values for the same environment.

**Recommendation:** Require the tuple to be sorted by name.

### A001-R1-I-11 — Nit — Stale allowlist counts

**Location:** runtime-and-evidence.md line 113 ("the84 production paths … remain unchanged"). verification-receipt.md line 103 ("84-path allowlist remain unchanged").

**Evidence:** The allowlist now has 90 entries.

**Recommendation:** Update the counts, or state that 84 refers to the pre-A-001 set plus six amendment test, script and doc paths. Note any record or validator that asserts the count.

### A001-R1-I-12 — Nit — The scope and measurement basis need clarifying

**Location:** A-001.md line 8; runtime-and-evidence.md lines 73 and 77.

**Evidence:**
- **The measurement claim is ambiguous.** The `env -i` measurement reports a PASS mailbox and a normal exit, but not a socket inspection. "M0 measured zero sockets only with this entry" refers to the inherited-environment runs.
- **No evidence path is cited** for either measurement.
- **"The Renode apphost child … in the native qualification harness" is broad.** It could be read as covering the Robot-launched Renode used by the robot check, which still inherits the host environment.

**Recommendation:**
1. Cite the evidence paths for both measurements.
2. State that the no-listener result under the closed environment is unmeasured until RV-T004.
3. Limit the subsection's scope to `run_direct_case` (the direct apphost).

---

## Counts

- Blocker: 1
- Major: 8
- Nit: 3
- Total: 12
