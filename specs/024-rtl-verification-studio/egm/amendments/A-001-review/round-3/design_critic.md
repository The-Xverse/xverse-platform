# Round 3 — Design Critic Goldfish report (A-001 successor 3, A-002)

Mode: REVIEW. Target: frozen `reviews/A-001/round-3/target/`. Read-only context: platform harness `run.py`, `tests/test_direct_capture.py` (worktree platform-024) and the Studio files named by A-002 (worktree studio-002, HEAD `01b0794d`). No tests were executed. All statements about failing tests come from reading the source.

Paths are relative to `specs/024-rtl-verification-studio/` in the target unless otherwise noted.

---

## A-001: closed child environment

### R3-D-01 — Major — A-001 — new regression tests break `qualify` (missing roster constant update)

- **Location:** `egm/amendments/A-001.md` "Implementation" (run.py items 1–5; test bullet "New regression tests in `DirectRecipeRegressionTests`"); harness `run.py` lines 415–417 and 2155–2160.
- **Evidence:** A-001 adds five tests to `DirectRecipeRegressionTests`: "`test_child_environment_refuses_extra_entry` … `test_child_environment_refuses_preexisting_child_env`". `qualify` runs that class and then calls `check_unittest_result(results / "direct-regression.json", DIRECT_REGRESSION_CASES)`. That check requires `sorted(names) == sorted(roster)`. `DIRECT_REGRESSION_CASES` is a fixed list of eight names in `run.py`, and none of A-001's five run.py steps changes it. The check raises `RunFailure` directly, so the failure is not collected as a supplementary failure. As specified, `qualify --trace-mode none` on the final successor therefore fails, and RV-T004 cannot produce the final successor's receipt.
- **Recommendation:** Add a sixth run.py item that appends the five exact names to `DIRECT_REGRESSION_CASES`. Say that the receipt roster stays unchanged because this list is supplementary only.

### R3-D-02 — Major — A-001 — the witness is not bound to anything durable, and its negative path is never tested

- **Location:** `contracts/runtime-and-evidence.md` "Retained record" and "Native harness behavior"; `contracts/verification-receipt.md` §5; A-001 "Required re-verification".
- **Evidence:**
  - The record is deliberately constant. It contains "No absolute path or per-run value", and `paths`/`fixed` hold literal placeholders. Every run in a mode therefore has a byte-identical `childEnvironment` except for `witness`.
  - The receipt's `directCases` holds only `ready`, `capture` and `stop`. The contract states that it "adds no receipt, manifest, schema or HTTP field".
  - In practice, the only durable binding of "witness matched" is that two roster tests asserted it and the `direct-capture` check passed. The retained `childEnvironment` records under `specs/…/evidence/` are self-assertions that no qualificationId, digest or receipt field binds.
  - The `mismatched` and `unread` outcomes after launch are not exercised by any test. The five new regression tests all fail before launch, and the override is "applied to the built dict before validation". A comparator that always returns `matched` would pass every specified test.
- **Recommendation:**
  1. State explicitly that the witness reaches the trust chain only through the roster tests' assertions. Those assertions are bound by `sourceFilesDigest` and the `direct-capture` check.
  2. Require the retained `harness-observations.json` copies to be indexed by qualificationId/case with their SHA-256, next to the receipt's command-log digests.
  3. Factor the `/proc/<pid>/environ` comparison into a pure function, such as `compare_environ(raw: bytes, expected: dict) -> str`. Unit-test it with synthetic bytes covering an extra entry, a missing entry, a duplicate name, a wrong value, a trailing NUL and an empty buffer. The supplementary regression class or `test_runner.py` can host these tests without touching the closed receipt roster.

### R3-D-03 — Major — A-001 — Studio: invariants the contract asserts are neither enforced nor tested

- **Location:** `contracts/runtime-and-evidence.md` "`<child-env>` directory" (Studio bullet) and "Studio behavior"; A-001 "STV-T004".
- **Evidence:**
  - The contract makes the directory rules general: "all three are created with `mkdir` mode `0700` that fails if the path already exists, and they are empty when the child starts".
  - It also says "the trusted backend binds the complete tuple into the `HostExecutionPermit` and `FixedProcessInstallation`".
  - Studio's only check, however, is "a pure function … its correctness is a unit-test invariant of STV-T004", and the test "asserts the exact names, fixed value and per-mode entries against literals equal to the table".
  - Several things are therefore never verified on the Studio side:
    - that the tuple actually handed to `FixedProcessInstallation(environment=…)` (`process.py` line 72; `launch` passes `env=dict(self.environment)`) is that function's output;
    - that `HOME`/`TMPDIR` are the `cpu-prepare`-created directories;
    - that they are still empty and mode-0700 at `cpu-start`.
  - The contract already rechecks the rendered scripts "Immediately before `cpu-start` acquisition … `RTL_SOURCE_CHANGED`". The same window lets anything with the owning uid plant `HOME/.config/renode/config` without detection.
  - Placement also differs from what was natively qualified. The harness uses `<build-dir>/child-env/<runId>`, outside the child's cwd. Studio uses `child-env` inside the CPU staging, which is the cwd holding markers and, in vcd, trace files. "Relies on the native qualification of this identical table" transfers the name/value shape, not the placement.
- **Recommendation:** Pick one of these two options:
  - (a) Extend the STV-T004 test to build the actual `FixedProcessInstallation` through `cpu-prepare`. Assert that its `environment` tuple and `HOME`/`TMPDIR` equal the created staging subdirectories. Add the emptiness/mode check of `child-env` to the existing pre-acquisition script recheck, reusing `RTL_SOURCE_CHANGED`. This adds no new reason code and no `/proc` read.
  - (b) Narrow the general "empty when the child starts" sentence to the harness and record the Studio gap as a limitation. Under either option, also record the placement difference as a stated limit.

### R3-D-04 — Major — A-001 — the extracted native library falls outside the closure claim in "Installed descriptor and native authority"

- **Location:** `contracts/runtime-and-evidence.md` "Installed descriptor and native authority" (the `installation.py` paragraph); "`<child-env>` directory"; "Basis and limits"; `egm/amendments/A-001-evidence.json` E3.
- **Evidence:**
  - E3 records that Renode writes "renode-<pid>/<uuid>.tmp, 1575616 bytes, a Renode-shipped native library extracted and then loaded" into `TMPDIR`.
  - The unchanged authority paragraph still claims "Tool closure verification covers the portable Renode apphost and its loaded managed/native runtime files, not only the small executable launcher". It also says "`installation.py` verifies content closure before loading any native library".
  - With A-001, a loaded native library now lives, by design, in a per-run directory that the child writes and that no installation pin covers.
  - A-001 improves the previous state, where the library sat in shared `/tmp`. The amendment discovered the fact, but neither the contract nor A-001 reconciles it with the closure claim, and it is not listed as a risk or limit. A-001 "Unchanged" lists limits as unchanged.
- **Recommendation:** Add a sentence to "Basis and limits":
  - the extracted library is not covered by closure verification;
  - its integrity rests on its source being inside the verified Renode closure and on the private, fresh, mode-0700 `TMPDIR`;
  - Studio's evidence and exports exclude it.

  Optionally, require the RV-T004 qualification to record the extracted file's SHA-256 and size, so drift between hosts becomes visible.

### R3-D-05 — Major — A-001 — `child-env` cleanup and ordering on non-normal paths are unspecified

- **Location:** `contracts/runtime-and-evidence.md` "`<child-env>` directory" (harness bullet) and "Native harness behavior"; A-001 run.py item 3; harness `run.py` `run_direct_case` (`try` begins after `Popen`; `finally` reaps orphans and then writes `harness-observations.json`).
- **Evidence:** The only removal rule is "removes `<build-dir>/child-env/<runId>` … after the child is observed exited". It leaves these cases open:
  - **(i) Refusal after creation.** In the extra, missing, wrong-value and wrong-home tests, the directories are created and then refused, but no child ever exits. The directories are never removed, so every `qualify` run leaves four directories behind. Because the early return happens before the `try`, `harness-observations.json` is also not written for those runs.
  - **(ii) Partial creation.** If `home` is created and `tmp` then fails, the result is undefined.
  - **(iii) Cleanup `unknown`.** If the child is never observed exited, the extracted library and the history containing absolute paths stay in `build/` with no record of it.
  - **(iv) Ordering.** The harness detects orphaned descendants only in `finally`, after `process.wait()`. If removal runs at "child observed exited" in the normal path (after `cleanup()`), it can race with a surviving descendant that still uses `TMPDIR`. If removal runs after the `finally` write, `RTL_CLEANUP_FAILED` is missing from the retained summary.
- **Recommendation:** Specify one removal point inside `finally`, ordered as: after `process.wait()` and orphan reaping, before `harness-observations.json` is written. Specify removal of directories the harness itself created on refusal and partial-creation paths, while never removing a pre-existing path. When cleanup is `unknown`, retain the directory and say so in the record. Add a filesystem assertion for the refusal path to the regression tests.

### R3-D-06 — Nit — A-001 — the table contradicts its own sort rule

- **Location:** `contracts/runtime-and-evidence.md` "Exact environment".
- **Evidence:** The text says "Entries, sorted by name in ASCII byte order", but the rows run `XVERSE_TRACE_MODE`, `XVERSE_TRACE_RUN_ID`, `XVERSE_TRACE_NONCE`. In ASCII order, `NONCE` comes before `RUN_ID`. STV-T004 asserts "against literals equal to the table".
- **Recommendation:** Swap the last two rows.

### R3-D-07 — Nit — A-001 — wording of the record shape

- **Location:** "Retained record".
- **Evidence:** The shape shows `"mode": "none"` as a literal rather than `"<mode>"`. In `vcd`, `fixed` contains `XVERSE_TRACE_RUN_ID`/`XVERSE_TRACE_NONCE`, which are per-run values, not fixed ones.
- **Recommendation:** Use `"<mode>"`, and either rename the key or note that `fixed` holds per-mode literals and placeholders.

### R3-D-08 — Nit — A-001 — parsing rule for `/proc/<pid>/environ`

- **Location:** "Native harness behavior": "splits it on NUL bytes".
- **Evidence:** The kernel buffer ends with a NUL, so a naive split yields a trailing empty element. Depending on the implementation, that is either a spurious mismatch or a silently ignored malformed entry.
- **Recommendation:** Define the rule exactly: strip exactly one terminal NUL, reject any other empty element, and split each entry on its first `=`.

### R3-D-09 — Nit — A-001 — the "no reason code" claim versus the harness vocabulary

- **Location:** "Basis and limits": "adds … no reason code"; A-001 uses `RTL_INSTALLATION_UNAVAILABLE` and `RTL_CLEANUP_FAILED` as harness `result.fail` codes.
- **Evidence:** `RTL_INSTALLATION_UNAVAILABLE` is an HTTP `Problem` code and is not in the closed result `reasonCodes` vocabulary. The harness already uses codes outside that vocabulary, such as `RTL_INSPECTION_UNAVAILABLE` and `RTL_DIRECT_CHILD_OR_LISTENER`. A fresh reader cannot tell whether the claim refers to the result vocabulary or to the harness failure set.
- **Recommendation:** State that the harness failure field is a separate, unenumerated native-qualification vocabulary, and that A-001 adds its first use of `RTL_INSTALLATION_UNAVAILABLE` there.

### R3-D-10 — Nit — A-001 — what the witness can prove

- **Location:** "Native harness behavior"; A-001 "Trigger and basis".
- **Evidence:** The dict has already been validated in process and passed as `env=`, so the `/proc` read confirms mainly that `Popen` honoured `env=`. It does not detect the E1 hazard (the listener); the existing per-sample inspections do that.
- **Recommendation:** Say this in one sentence, so readers do not mistake `witness: matched` for no-listener evidence.

---

## A-002: Studio allowlist consequences

### R3-D-11 — Blocker — A-002 — E4 is incomplete and the "no other line changes" rule forbids the fix

- **Location:** `egm/amendments/A-002.md` E4 and "Allowlist" ("Edits below are complete; no other line of these files changes"); Studio `tests/integration/test_project_inspection.py` lines 113–142.
- **Evidence:**
  - E4 adds only `"io.xverse.verification.rtl": "admitted"` to the first, dict-valued assertion.
  - The same test has a second, ordered assertion over the tampered import: `assert statuses == [("io.xverse.experiment", "conflict"), …, ("io.xverse.studio.native-runtime", "admitted"), ("io.xverse.studio.domain.process-control", "admitted"), …]`.
  - `_bound_export` binds every `/api/v1/profiles` item. The registry order places `RTL_NAMESPACE` right after `NATIVE_RUNTIME_NAMESPACE` and before the domain entries (`profiles/__init__.py` source list). After E4, the test therefore still fails, now at the second assertion. The failing first assertion currently hides this.
  - The amendment forbids any other edit to the file, so the required STV-T001 re-verification cannot pass without a further successor.
- **Recommendation:** Extend E4 to insert `("io.xverse.verification.rtl", "admitted")` immediately after the native-runtime tuple in `statuses`. Then re-run all seven edited files at the implementation base, and record their actual post-edit outcome, before claiming the edit list is complete.

### R3-D-12 — Major — A-002 — the E6 branch is unreachable, and the re-verification has no pass criterion for this file

- **Location:** A-002 E6; the "`test_communication_projections` also fails at `d1bfbe04` for a different, pre-existing reason" paragraph; "Re-verification and retained evidence".
- **Evidence:**
  - The pre-existing failure is "an example returns `PROFILE_UNRESOLVED` instead of `CAPABILITY_UNSUPPORTED`". `CAPABILITY_UNSUPPORTED` is expected only for `providerId != "studio.reference"`. Among the examples before m55, that means the three Autoverse entries `examples()` inserts at indices 3–5. m55 is at index 6 (A-002's own `[6]`).
  - The test is a single loop, not a parametrized one. It therefore fails at index 3–5 and never reaches the E6 branch.
  - The amendment nonetheless requires the STV-T001 commit to "run E1–E6 … retaining argv, exit status". The final verification also "reruns the same seven test files". Neither says what outcome counts as acceptable for a file known to fail.
  - As a result, E6's correctness is never observed. A test that fails for a known reason also masks any new failure in the same test.
- **Recommendation:** Do one of the following:
  - (a) Record the exact expected failure (node ID, assertion and failing example ID) as a known pre-existing failure in the evidence. Verify the m55 branch's behaviour (compile invalid, documents unchanged) elsewhere, for example by adding the `reference_configuration`-free equivalent to E10 case 3.
  - (b) Justify, and allowlist, a minimal per-example parametrization.

  Either way, state the acceptance rule that applies to this file.

### R3-D-13 — Major — A-002 — measurements predate the provider descriptor install; there is no general stop rule and the checker's provider check is not addressed

- **Location:** A-002 "Measured at Studio `213616ca` versus `d1bfbe04`"; E3 ("already covers m55 unchanged"); E7; E10 case 3; Studio `scripts/check_platform_compatibility.py` line 99 and `providerDescriptorSnapshots`.
- **Evidence:**
  - The Studio worktree is now at `01b0794d`, "STV-T003: install renode.verilator descriptor and public preparation mapping". That commit comes after the measurement base.
  - The exact literals A-002 hard-codes depend on whether and how `renode.verilator` is registered when nothing is enrolled. These include the preflight status and the exact diagnostic code set `{"PROVIDER_UNAVAILABLE", "XDL-SCHEMA-FORMAT", "XDL-SCHEMA-INVALID"}`, and E3's reliance on `PROVIDER_UNAVAILABLE`.
  - The checker also hard-fails `if [p["providerId"] for p in providers] != ["studio.reference", "xverse.lite"] … raise BaselineDrift("PROVIDER_BASELINE_CHANGED_REQUIRES_REVIEW")`, and it snapshots every descriptor into `providerDescriptorSnapshots`. If `descriptors()` now, or after STV-T004, lists `renode.verilator`, then E7/E8 are incomplete. A-002 says nothing about this dimension.
  - E7 has a stop rule ("if a selected file hash ever differs, stop and write a successor amendment"), but no stop rule covers the other measured literals.
- **Recommendation:**
  1. Re-measure at the actual implementation base, recording that base.
  2. State the checker's provider-list outcome explicitly. Either `renode.verilator` is absent from `descriptors()` without enrollment, with evidence, or E7/E8 must cover line 99 and the descriptor snapshot.
  3. Add a general rule: any listed literal that differs at implementation time stops work and requires a successor amendment.

### R3-D-14 — Nit — A-002 — the E8 constraint "recompute only fields the existing checker derives" is vacuous

- **Location:** A-002 E8; `implementation-files.json` entry for `config/platform-compatibility.json`.
- **Evidence:** The checker derives the entire expected manifest and compares every section. Every field is "derived", so the phrase constrains nothing.
- **Recommendation:** Enumerate the fields expected to change: `sourceRevisions.xverse-platform.revision`, `xdl.identity.revision`, `dependencies.lockFiles["uv.lock"]` and the new `xdl.profiles[6]`. State that any other difference stops work.

### R3-D-15 — Nit — A-002 — E9: purpose and failure action of the `git diff` gate; replacing a wrapped sentence

- **Location:** A-002 E9; Studio `docs/implementation/baseline.md` lines 20–26.
- **Evidence:**
  - "`git diff --quiet 7e6f91e3… <SHA> -- src cmake CMakeLists.txt proto` (must exit 0)" does not say what it guards. Presumably it guards bridge-relevant native sources, which ties into the Compatibility impact. It also does not say what happens on a nonzero exit.
  - The third sentence to "replace exactly" spans three wrapped lines in the file (lines 23–25).
- **Recommendation:** State the rationale and "nonzero → stop, successor amendment". Specify that the replacement may reflow the paragraph's line breaks.

### R3-D-16 — Nit — A-002 — the Compatibility impact omits that the pin is unresolvable

- **Location:** A-002 "Compatibility impact"; E9 row text "Local unpublished candidate".
- **Evidence:** The checker requires the `uv.lock` source to be `https://github.com/The-Xverse/xverse-platform.git?rev=<SHA>` and the direct requirement to be `git+https://…@<SHA>`. For an unpublished commit, a clean `uv sync` cannot resolve either. `baseline.md` records an earlier precedent ("temporary local Git URL rewrite").
- **Recommendation:** State how the candidate is installed (a URL rewrite or a local mirror), and that fresh-clone installation is NOT_RUN until publication.

### R3-D-17 — Nit — A-002 — counting and robustness

- **Location:** A-002 "Why existing Studio checks must change"; E2.
- **Evidence:**
  - The text says "Seven existing Studio checks", but the table lists `test_profiles.py` as "(two tests)", which makes eight tests plus the checker.
  - E2's helper dereferences `location["documentId"]`. Studio sets `documentId` to `None` when `source not in document_ids` (`xdl/__init__.py` line 46), and a diagnostic may have `location` set to `None`. Either case raises a `TypeError` instead of failing the comparison.
- **Recommendation:** Correct the count. Have `diagnostic_sites` map a missing or `None` location to an explicit sentinel, so a drift fails the equality assertion rather than crashing.

### Justification and narrowness of the A-002 edits (no finding)

- E1(a–c), E2, E3, E5, E7 and E10 each follow from the reviewed design: the static unresolved blueprint (§6, §10 step 1, `enrollment-authoring.md` §4), the eighth registered profile, and STV-T001's otherwise unallocated component tests.
- Each is limited to the m55 example or the new namespace. E2 and E10 replace the dropped `valid` assertion with exact diagnostic sites, which is stronger than before.
- Classification by path identity in E7 keeps records 1–6 unchanged, and its stop rule protects the selected-file set.
- Apart from E4 (R3-D-11) and E6 (R3-D-12), I found no edit that weakens an unrelated check.

---

## Counts

| Amendment | Blocker | Major | Nit |
| --- | --- | --- | --- |
| A-001 | 0 | 5 (R3-D-01…05) | 5 (R3-D-06…10) |
| A-002 | 1 (R3-D-11) | 2 (R3-D-12, 13) | 4 (R3-D-14…17) |
