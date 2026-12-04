# A-001 cycle 2 round 4 — Design Critic (Goldfish) report

**Mode:** REVIEW. **Target:** frozen `reviews/A-001/cycle-2/round-4/target/` (A-001.md, A-001-evidence.json, contracts/runtime-and-evidence.md "Closed child environment (amendment A-001)" plus the tool-closure limit and their interaction with the rest of the contract, verification-receipt.md, rtl-source-identity.md, implementation-files.json, design_draft.md §3/§6/§7/§9/§11/§12, m0-review-round1.md, SDK `process.py`/`permissions.py`). Read-only context: platform `run.py` and `tests/test_direct_capture.py`; Studio `execution.py`. **Standard:** feature-spec-standard.md.

**Standard compliance:** problem/trigger (M0-R1-01), scope/non-goals ("Scope", "Unchanged"), architecture (per-mode table, harness and Studio paragraphs), alternatives with concrete rejection reasons, and a risks section are all present. The alternatives rule is met. The two Majors concern correctness of the cleanup semantics and an unsupported mitigation claim in the risks section.

Overall the closed per-mode environment is minimal (each entry has a measured or contractual reason) and safe: it closes `LD_PRELOAD`, `LD_LIBRARY_PATH`, `DOTNET_*` and host Renode configuration leakage. The validator rebuilds the expected dict from its own arguments, so the `environment_override` seam cannot launch a non-table environment. Refusal codes stay inside the closed result vocabulary, and `RTL_INSPECTION_UNAVAILABLE` is an existing harness-only code. I checked the SDK facts quoted by the contract and they are accurate: `launch` uses `env=dict(self.environment)`, `close_fds=True` and stdin `PIPE`, and `installation_digest` canonicalizes the ordered tuple. Each named source and test file is in the 84-path allowlist.

---

## Findings

### C2R4-D-01 — Major — runtime-and-evidence.md:96 ("Harness cleanup") against `run.py` `run_direct_case` `finally`: the rule for removing or keeping `<child-env>` contradicts the existing cleanup semantics

**Evidence**
- Contract: "when the child is known not to be running (never launched, observed exited, or **killed and reaped by the existing cleanup**), the harness records the `TMPDIR` observation … then removes `<child-env>` …" and "If the existing cleanup reports that the child may still be running (`RTL_CLEANUP_UNKNOWN`), the directory is left in place."
- Existing code records `RTL_CLEANUP_UNKNOWN` in cases where the child is definitely reaped:
  - `finally`: `if process.poll() is None: result.fail("RTL_CLEANUP_UNKNOWN"); os.killpg(..., SIGTERM); process.wait(timeout=3) … SIGKILL … process.wait(timeout=3)`, followed by an unconditional `process.wait()`.
  - `cleanup()`: `result.cleanup = "released" if exited is not None else "unknown"` and `if exited is None: result.fail("RTL_CLEANUP_UNKNOWN")`. The `finally` safety net then kills and reaps the same child.
- So on the safety-net path both clauses apply at once: the child was "killed and reaped" and `RTL_CLEANUP_UNKNOWN` was recorded. Once the unconditional `process.wait()` returns, the harness never has a child that "may still be running". The "left in place" branch either never fires, or it fires exactly when the child is known dead and leaks a directory holding an extracted native library and monitor history with absolute paths.
- The condition cannot be evaluated as written. `DirectCaseResult.fail` keeps only the first code, so after an earlier failure "reports `RTL_CLEANUP_UNKNOWN`" is not observable from `result.failure`. `result.cleanup == "unknown"` is a different signal from the safety-net code.
- The `childEnvironment` record for the left-in-place branch is unspecified. Defaults (`tmpFiles: []`, `extractedLibraryMatchesMeasured: null`) are given only for "nothing was launched".
- Edge case: an uncaught `TimeoutExpired` from the post-SIGKILL `process.wait(timeout=3)` leaves the `finally` before the new observation and removal run. This path is also unspecified.

**Recommendation:** Key the decision on an observable reaped state, not on a reason code. For example: after the existing `finally` kill/wait and orphan reaping, if `process.returncode is not None`, always observe and remove. Otherwise (only reachable if an exception escapes the waits) leave the directory and set the record to an explicit "not observed" form. Either delete the `RTL_CLEANUP_UNKNOWN` clause or restate it in terms of that state. Specify the record fields for the not-observed branch.

### C2R4-D-02 — Major — A-001.md:70 (Risks, first bullet), with runtime-and-evidence.md:102 and A-001.md:83: the claim that "writes elsewhere" are detected has no check behind it

**Evidence**
- A-001 Risks: "A Renode build that reads other variables **or writes elsewhere** surfaces as a qualification or native-test failure, because the environment is closed and the no-listener/no-child checks are direct."
- Nothing in the harness, the roster or regression tests, or Studio obligation 3 checks the child's filesystem writes. The checks cover env equality (witness), sockets, descendants and orphans, the `TMPDIR` contents (recorded only, not gating), and markers. A write to shared `/tmp` or to the real user home (for example through a `getpwuid` fallback instead of `HOME`) would pass silently.
- The private `TMPDIR` exists to avoid shared `/tmp` ("Shared `/tmp`: rejected by E2/E3"). Its only basis is E3: one strace of the self-quitting probe on one host, which is not the normative capture/wait/stop recipe (`A-001-evidence.json` limits: "E2/E3 used the self-quitting probe …", "single host and run").
- By its own measurement the property is cheap to check. E2 shows the escape path is predictable: `/tmp/renode-<pid>/<uuid>.tmp`, where `<pid>` is the direct child's PID, which the harness knows.

**Recommendation:** Either add a bounded, non-intrusive check to `run_direct_case` (after release, require that `/tmp/renode-<child pid>` does not exist, and record the result in `childEnvironment`), or reword the risk so it says the design does not detect writes outside `<child-env>` and that E3 is the only basis. If the check is added, decide whether it gates qualification; it is cheap enough to gate.

### C2R4-D-03 — Nit — runtime-and-evidence.md:98 (last two sentences): proof transfer is "same table" by review only, and the launch differences are not listed

**Evidence:** "The harness qualification transfers to a Studio launch that uses the same enrolled Renode runtime closure and this same table". The table is bound separately on each side: "Names and `DOTNET_EnableDiagnostics=0` are source constants (bound by the fixture source inventory and Studio implementationDigest)". No receipt, trust or enrollment value lets Studio detect that the package it enrolls was qualified under a different table. A-001 deliberately adds no receipt field.

Studio's launch also differs from the harness launch:
- `FixedProcessInstallation.launch` uses `stdin=subprocess.PIPE`, DEVNULL stdout and stderr, and no `start_new_session`.
- The harness uses `stdin=DEVNULL`, a log file, and `start_new_session=True`.
- The cwd also differs.

Studio's own live-child test is the real proof for Studio. The "transfer" is supplementary.

**Recommendation:** State that table equality is a review-time equivalence, checked on the Studio side only by `test_child_environment_table`. List the known launch differences and why they do not affect the environment or listener property. Alternatively, describe the transfer as corroboration rather than proof.

### C2R4-D-04 — Nit — runtime-and-evidence.md:94 ("Harness witness"): termination wording, and inconsistency with the existing inspection path

**Evidence**
- "`terminate_for("result-invalid")`, which stops and releases the child at once". `terminate_for` calls `cleanup(owner.selected_ns)`, which publishes `stop.json` and waits up to `COOPERATIVE_STOP_NS` (1 s) before SIGTERM. Right after launch the script cannot yet act on the marker, so release is about 1 s plus SIGTERM handling, not "at once".
- A witness read error records `RTL_INSPECTION_UNAVAILABLE` and stops the run. The existing `sample()` records the same code on an unreadable `/proc` fact and does not stop. One code now carries two termination behaviors.
- `stopReason` `result-invalid` now also means "launch environment invalid or unverifiable". That is acceptable within the closed enum, but undocumented.

**Recommendation:** Say "selects `result-invalid` and runs the existing owner cleanup (marker, ≤1 s cooperative window, SIGTERM)". Add one sentence saying that, in the harness, `result-invalid` also covers launch-witness failures, and that the witness read error deliberately stops the run while a sampled inspection error does not.

### C2R4-D-05 — Nit — runtime-and-evidence.md:33 (tool-closure limit) and :100 (record): the extracted-library record has untraceable or ambiguous parts

**Evidence**
- The contract fixes the digest `2e0950d9…a4d8ac` "measured once on one host". `A-001-evidence.json` E3 records only the size `1575616 bytes` and no digest, so the constant cannot be traced to the retained measurement summary.
- "extracts one native runtime library **from its own closure-verified managed assemblies**": E3 says only "a Renode-shipped native library extracted and then loaded". The source of the extraction is inferred, not measured.
- "whether exactly one file has the measured digest" can mean "exactly one of the files has the digest" or "there is exactly one file and it has the digest".
- Behavior is unspecified in two cases. When `tmpTruncated` is true, files were not all hashed, so `extractedLibraryMatchesMeasured` could be a false negative. A file that straddles the 32 MiB hash budget may be partially hashed.
- "Gating … deferred until repeated measurement" has no trigger or owner.

**Recommendation:** Add the digest, and the file it came from, to the E3 entry, or cite the strace evidence that names it. Soften "from its own closure-verified managed assemblies" to "measured as Renode-shipped". Define the boolean exactly, and make it `null` when truncated. Say that a file is hashed only if it fits the remaining budget, otherwise counted as truncated. Name where the repeated measurements accumulate (RV-T004 qualify plus pytest, and the STV-T010/RV-T006 reruns) and who decides on gating.

### C2R4-D-06 — Nit — A-001.md:52 (Studio obligation 3): edge cases in the live-child inspection, and "established" overclaims sampling evidence

**Evidence**
- "no other descendant exists" from "first sight". The SDK child exists as a forked Python image (`/proc/<pid>/exe` = interpreter) until exec. A sampler that sees it pre-exec finds a descendant that is not the apphost.
- "intervals of at most 10 ms" is a scheduler- and GIL-dependent bound when sampling runs in the same process as the backend. As an asserted bound it is flaky; as a target it is weaker than it reads.
- "at least 5 samples" does not say whether these must be samples with non-empty `environ`. If all samples are empty the environment property holds vacuously.
- "no other descendant" assumes the Studio backend task runs inside the test process. An out-of-process worker would itself be a descendant.
- runtime-and-evidence.md:102 says the no-listener/no-child property "is established" by RV-T004 and the STV-T004 tests. Both are 10 ms sampling, which cannot rule out short-lived grandchildren reaped by Renode. This was already observed (M0-R1-07); E2/E3 strace ("1 execve") is the only complete-coverage evidence, and it is for the probe.

**Recommendation:** Define "first sight" as the first sample in which `exe` resolves to the apphost; ignore earlier samples of the same PID. Require at least 5 samples with non-empty `environ`. State the in-process assumption. Change "established" to "checked by sampling" and cite E2/E3 as the strace basis.

### C2R4-D-07 — Nit — runtime-and-evidence.md:92 ("Harness order and refusal") against Studio `_start_cpu`: launch-error mapping diverges, and the catch scope is loose

**Evidence**
- Harness: "any other exception (for example `OSError` from `Popen`) records `RTL_ARTIFACT_UNAVAILABLE`".
- Studio's existing launch maps `except OSError: _fail("RTL_INSTALLATION_UNAVAILABLE", "LAUNCH_FAILED")`. That code is not in the closed result vocabulary, so `classify.add()` drops it from `reasonCodes`. The same event therefore gets different codes in the harness and in Studio.
- "Any exception" would also catch `KeyboardInterrupt` or `SystemExit`.
- In the existing code `log = (work_dir / "renode-output.log").open("wb")` precedes `Popen`, so the refusal path leaks that handle unless the order changes.

**Recommendation:** Narrow the catch to `Exception`. Place `<child-env>` creation and validation before opening the log, or close it on refusal. Either align Studio's launch `OSError` mapping with an admitted code (`RTL_ARTIFACT_UNAVAILABLE` or `RTL_INSTALLATION_CHANGED`) under STV-T004, or note the divergence explicitly.

### C2R4-D-08 — Nit — runtime-and-evidence.md:92 and :100: the record for a refused launch is never retained

**Evidence:** The refusal path ends with "the result is returned without writing `harness-observations.json`". The "Retained record" paragraph nevertheless defines contents "also for a refused launch" and "When nothing was launched". That record exists only in memory, where tests read it through `result.child_environment`.

**Recommendation:** Say that the refused-launch record is in-memory and asserted by the regression tests, not retained. Alternatively, write `harness-observations.json` on refusal too; work_dir already exists at that point.

### C2R4-D-09 — Nit — runtime-and-evidence.md:98 ("Studio"): removal of the Renode-written subtree by the existing reverse cleanup is assumed

**Evidence:** "Studio's `<child-env>` is removed with the CPU staging directory by the existing reverse cleanup after release." `_remove_unit("cpu")` calls `remove_tree(self.runtime_root, path, expected_identity=identity)`. Before A-001 that tree held only Studio-written files. Now it also holds Renode-created nested content (E3: `home/.config/renode/{config,config.lock,history}` and `tmp/renode-<pid>/<uuid>.tmp`). The managed-I/O tree removal's depth, entry-type and bound behavior is not in the evidence. A refusal there would return `"failed"` on every run, giving `RTL_CLEANUP_FAILED`. STV-T004 native tests would surface this, but the contract states it as fact.

**Recommendation:** Add "subject to the STV-T004 native tests confirming that `remove_tree` removes the Renode-written subtree". Also note that `freeze_generated_scripts`/`recheck_generated_scripts` must tolerate the extra `child-env` entry in the CPU directory.

### C2R4-D-10 — Nit — runtime-and-evidence.md:89 (native harness parent): orphaned per-run directories have no lifecycle

**Evidence:** "The harness never removes the parent." Per-run directories survive any abnormal end of the harness process itself (SIGKILL of `qualify` or pytest, or the `finally` escape in D-01). They contain monitor history with absolute paths and the extracted library, and they live under `build/rtl-verification/` indefinitely. `cmake --build --clean-first` does not touch them. Run IDs are nonce-derived, so there is no collision, only accumulation of private host data.

**Recommendation:** Add an operator note: leftover `<build-dir>/child-env/*` may be removed while no harness holds `.runner.lock`. Optionally have `qualify` remove stale entries under the lock.

### C2R4-D-11 — Nit — `verify_closed_child_environment` in mode `none`, and Studio validation asymmetry

**Evidence:** The validator "requires valid run ID/nonce grammar in `vcd`". The contract does not say what mode `none` does with a non-`None` `run_id` or `nonce` (ignore or refuse). Studio has no pre-launch tuple validator, so table correctness there rests only on `test_child_environment_table`.

**Recommendation:** Require `run_id is None and nonce is None` in mode `none`, or state that they are ignored. Add one sentence noting that Studio has no runtime tuple validator by design.

### C2R4-D-12 — Nit — records and allowlist wording

**Evidence:**
- `rv-t004-m0-native-qualification/SUPERSEDED.md` is hand-authored but lands under the `generatedOutputGlobs` entry `xverse-platform/specs/024-rtl-verification-studio/evidence/**`.
- The A-001 review reports and `status.md` under `egm/amendments/A-001-review/` are not in `recordsAllowed`.
- verification-receipt.md:103 says "The package member count and allowlist (84 reviewed paths plus the paths added by recorded amendments …) remain unchanged". That wording admits additions and then calls the allowlist unchanged.

**Recommendation:** State that evidence-directory notes and EGM amendment records are covered (or add them to `recordsAllowed`). Reword to "the reviewed 84 paths are unchanged; amendment-added paths are recorded in implementation-files.json".

---

## On the deferral to §11 and §12

The deferral is sound as scoped:
- §12's candidate evidence manifest already requires argv, working-directory role, nonsecret environment identity, tool identities, exit status, log digests, hashes and the portable host-prefix transformation. The retained `childEnvironment` record carries no paths.
- A-001 keeps the load-bearing Studio obligations (items 1–3) and a non-substitution constraint (item 4). §11's STV-T004 and STV-T006 done conditions ("Real Renode runs through the public lifecycle…", "real captures from STV-T004") cannot be met while fixtures bypass the closed builders.

The residual weakness is D-06: the native inspection's edge cases are normative in A-001 itself, so they cannot be deferred to fixtures.

## Counts

- Blocker: 0
- Major: 2 (C2R4-D-01, C2R4-D-02)
- Nit: 10 (C2R4-D-03 … C2R4-D-12)
