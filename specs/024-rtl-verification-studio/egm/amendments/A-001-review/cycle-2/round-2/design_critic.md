# A-001 cycle 2 round 2 — Design Critic Goldfish report

**Mode:** REVIEW. **Target:** frozen `reviews/A-001/cycle-2/round-2/target/` (amendment `A-001.md`, `A-001-evidence.json`, `contracts/runtime-and-evidence.md` "Closed child environment (amendment A-001)" and its interaction with the rest of that contract, `verification-receipt.md`, `rtl-source-identity.md`, `implementation-files.json`, `design_draft.md` §3/§6/§7/§9/§11, SDK `process.py`/`permissions.py`). **Read-only context:** platform `run.py`, `tests/test_direct_capture.py`; Studio `providers/renode_verilator/execution.py`. **Standard:** feature-spec-standard.md (alternatives rule, risks and limits).

Canonical design hash verified: `design_draft.md` SHA-256 `e048f362…797e` matches the amendment header.

**Isolation disclosure.** While checking D-01 and D-06 I also opened some Studio files outside the allowed set: `tests/contract/test_renode_verilator_admission.py`, `tests/contract/test_renode_verilator_owner.py`, `tests/integration/test_hardware_verification_evidence.py`, `security/managed_io.py` and `providers/renode_verilator/owner.py`. Each finding below rests on the allowed material. Where an out-of-scope file confirms a finding, the finding says so explicitly, so the Elephant can discount that confirmation.

## What holds up

- The closed table is minimal and has evidence behind it (E2/E3: firmware PASS mailbox, zero `socket()` calls, one `execve`). The SDK passes `env=dict(environment)` and `installation_digest` hashes the environment tuple in order (`process.py` L82–85, L110–113). So for Studio, a closed environment holds by construction, and `tuple(sorted(...))` puts the entries in the stated ASCII order.
- Each run gets a fresh, empty, private `HOME` and `TMPDIR`. This removes the shared-`/tmp` extraction and the cross-run Renode config state that E2 shows, with no change to argv.
- The harness refusal semantics are coherent with the existing code. Nothing launches before validation. Cleanup removes only what the call created. "First recorded failure is kept" matches `DirectCaseResult.fail`, and `terminate_for` keeps any intent selected earlier.
- Cleanup ordering matches the existing `finally` block: the descendant/orphan pass, then removal, then `harness-observations.json`. In practice the harness always reaps the child (`process.wait()` in `finally`), so the "may still be running" branch is almost never taken.
- The provenance sequence (code commit = `successorRevision`, provenance commit = containing `sourceRevision`) satisfies `rtl-source-identity.md` §2: the successor differs from the containing revision, and the provenance file is excluded from `P.files`.
- The new limitation text is 213 characters, within the 256-character bound on `limitations`.

## Findings

### C2R2-D-01 — Major — The Studio change scope and re-verification leave out tests and evidence that the change invalidates

**Location:** `A-001.md` "Implementation" STV-T004 steps 1–5 and "Re-verification" (Studio); `implementation-files.json`; `execution.py` L565–577.

**Evidence.**
- `execution.py` currently fails every Studio run at cpu-prepare: `_fail("RTL_ARTIFACT_UNAVAILABLE", "CHILD_ENVIRONMENT_PENDING_A001")`. Any existing test that drives a run through dispatch therefore currently encodes that refusal or a skip.
- The amendment names only three Studio files: "`execution.py`, `tests/contract/test_renode_verilator_owner.py`, `tests/integration/test_renode_verilator_execution.py`". Step 5 is unscoped: "Remove the 'pending A-001' skips and replace the interim assertions that expected `CHILD_ENVIRONMENT_PENDING_A001`".
- The Studio re-verification runs only `test_renode_verilator_owner.py` and `test_renode_verilator_execution.py`.
- `implementation-files.json` assigns run-driving test files to other tasks: `tests/contract/test_renode_verilator_admission.py` → STV-T002/STV-T003, and `tests/integration/test_hardware_verification_evidence.py` → STV-T002/STV-T006. (Out-of-scope confirmation: both files carry A-001 gates. The admission file asserts `("failed", "RTL_ARTIFACT_UNAVAILABLE", "complete")` under `forbid_processes`, and has a second test that waits for a run to "settle at the pending A-001 gate without any launch". The evidence file has a `pending A-001` skip on the fresh native run.)
- The amendment also supersedes the platform bundle ("not used downstream"). Yet STV-T002's exit evidence ("Real native package/trust admission and rejection checks pass", §11) was produced against the earlier package. The amendment schedules no repeat for it; it says only that "STV-T010/RV-T006 reruns both", meaning the two commands above.

**Impact.** Once the gate is removed, owner-of-record tests in other tasks either fail (a process is launched under `forbid_processes`, or the interim tuple assertion breaks) or stay skipped. The prescribed evidence would not detect this. The amendment also edits files owned by STV-T002/T003/T006 without allocating them. Under the repository rules, stale or skipped evidence cannot support acceptance, and this gap would first surface at STV-T010.

**Recommendation.**
- Enumerate every Studio file containing an A-001 gate, skip or interim assertion. State each file's new expected outcome and record the task-ownership extension (or have the owning tasks reopen).
- Extend the Studio re-verification to those files, with the same "all pass, none skipped" rule.
- State which earlier STV-T002/T003 evidence bound to the superseded bundle must be regenerated against `m0-final`, and in what order relative to STV-T004.

### C2R2-D-02 — Major — The Studio native proof that is meant to transfer the no-listener/no-child property starts too late, may not reach its sample count, and is weaker than the harness it replaces

**Location:** `A-001.md` STV-T004 step 4; contract "Studio" paragraph ("its native integration tests prove the property for Studio's own launch settings by inspecting the live child").

**Evidence.**
- Step 4 reads: "from the run's `ready.json` until its stop marker, sample at most every 50 ms and at least 10 times … any unreadable `/proc` file during the window fails the test."
- In `execution.py`, `_observe` selects completion as soon as a verified capture appears while the child is running, then `request_stop` publishes `stop.json`. The ready-to-stop window is therefore about the wall time of `RunFor 0.1` plus `RunFor 0.01` plus a 10 ms poll.
- E1 reports only "~23 /proc inspections per direct case" at a 10 ms poll over the whole launch-to-capture interval. Most of that is .NET startup, before ready.
- No test seam holds the window open.
- The harness, by contrast, samples from launch (`wait_for` calls `sample()` before ready). It also uses `PR_SET_CHILD_SUBREAPER` plus `own_children()` to catch orphaned descendants.

**Impact.**
1. "At most every 50 ms" can be read either as a maximum interval or a minimum interval. Under the minimum-interval reading, ten samples need at least 450 ms, which the window may not offer. The test would then be nondeterministic or unsatisfiable.
2. Sampling begins only at ready, so a transient helper or socket created during startup and closed before ready is not observed.
3. "No process has the child as parent" cannot see a double-forked descendant that has been re-parented to init. The harness catches exactly this case.
4. The child quits within about 10 ms of reading the stop marker. A sample already in flight when the marker is published can hit vanished `/proc` entries, and "any unreadable file fails" turns that race into a spurious failure. The harness avoids this by classifying it through `ProcessLookupError` and `poll()`.

**Recommendation.**
- Define the window as running from child discovery (immediately after cpu-start returns) until the test observes `stop.json`.
- Fix a sampling interval of 10 ms or less, and require a minimum count with a stated basis (or none, plus a first sample before ready).
- Classify vanishing `/proc` entries after the marker as end-of-window, not as a failure.
- Make the test process a child subreaper, or include descendant enumeration, so orphans are detected as in the harness.
- If a minimum sample count is retained, add a test-only hold before completion selection.

### C2R2-D-03 — Major — The threat-model reasoning for the extracted-library limit is not anchored in the design and contradicts the contract's own mutation-detection posture

**Location:** contract "Installed descriptor and native authority" L33 ("Limit (amendment A-001) …"); `A-001.md` Alternatives ("Pinning the extracted library's hash … rejected") and Risks.

**Evidence.**
- The limit text reads: "a same-user actor is outside the threat model because it could equally modify the enrolled runtime or staging."
- The same paragraph requires that staging "must resist source replacement: open no-follow regular descriptors … compare both source identity and expected hash … Verify again before every activation". Elsewhere: "An observed mutation latches admission unavailable until explicit restart/re-enrollment."
- `design_draft.md` §§3, 6, 7, 9 and 13 contain no statement that excludes same-user actors. The SDK docstring says only "not a hostile-code sandbox".

**Impact.** "Equally" is false. A modification to the enrolled runtime or to staging is detected by closure or staging verification; a modification to the extracted library is not. The rejection therefore rests on a premise the design never states and that the contract's own controls contradict. That fails the standard's requirement for concrete trade-off rationale.

The extracted file is Renode's CPU translation core, which is the semantically most important native code in the run. The rejected alternative is cheap and non-intrusive: hash the file after the run, before removal, as a non-gating observation, or compare it against a measured constant. The library is "derived from closure-verified assemblies", so its bytes should be deterministic.

**Recommendation.** Rewrite the rationale around facts that hold:
1. A fresh, empty, run-private mode-0700 `TMPDIR` means no pre-existing or cross-run bytes can be substituted.
2. The bytes are written by the closure-verified apphost from pinned embedded resources.
3. The residual window between write and load is reachable only by a concurrent process with the run's UID. Cite or add an explicit threat-model statement for this (for example in design §13) instead of asserting it.

Then either adopt a non-gating post-run hash in `childEnvironment` or harness observations (no path, digest only), or record why even that is rejected.

### C2R2-D-04 — Nit — The witness's early-exit rule does not cover a child that is mid-exit

**Location:** contract "Harness witness"; `A-001.md` Risks ("the `poll()` rule classifies that case as an early exit rather than as tampering").

**Evidence.** The rule says to read `environ` and then call `poll()`, and that only if `poll()` reports exit is the witness `unread`. A child that has released its address space but has not yet completed exit notification returns empty `environ` bytes while `waitpid(WNOHANG)` still reports it running. Per the rules, empty readable bytes become `mismatched`, which records `RTL_INSTALLATION_CHANGED` and stopReason `result-invalid`. The likeliest trigger is an apphost that fails immediately after `execve`, which is exactly the early-exit case.

**Recommendation.** Treat zero-length `environ` as inconclusive: re-`poll()` after a bounded short wait, and classify by the existing early-exit path if the child has exited. Otherwise soften the Risks claim.

### C2R2-D-05 — Nit — Vocabulary semantics of the witness failure path

**Location:** contract "Harness witness"; Result model L178; `run.py` `INTENT_FAILURES`, `sample()`.

**Evidence.**
- Environment mismatch and unreadability are recorded with stopReason `result-invalid`. In both codebases this stopReason otherwise pairs with result, ready or identity invalidity: `INTENT_FAILURES["result-invalid"] = "RTL_RESULT_INVALID"`, and Studio `_FAILURE_REASONS` maps `RTL_READY_INVALID` and `RTL_RESULT_IDENTITY_MISMATCH` to it.
- An unreadable `/proc` fact is already coded `RTL_INSPECTION_UNAVAILABLE` by the existing harness (`sample()`). The new rule codes an unreadable `/proc/<pid>/environ` as `RTL_INSTALLATION_CHANGED`. That is two codes for one class of fact.

**Recommendation.** Add one sentence to the Result model stating that `result-invalid` also covers a launch-environment witness failure, always paired with `RTL_INSTALLATION_CHANGED`. State explicitly why `unread` takes `RTL_INSTALLATION_CHANGED` rather than the harness's existing inspection code, or align the two.

### C2R2-D-06 — Nit — Studio exception mapping can contradict the contract's `RTL_ARTIFACT_UNAVAILABLE`

**Location:** contract "Studio" ("A failure in either phase fails startup with reason code `RTL_ARTIFACT_UNAVAILABLE`"); `execution.py` `_prepare_cpu` L560–577.

**Evidence.** `create_child_env_directory(anchor, directory)` runs inside `with create_directory(...)`, whose handler is `except SafeIOError: _fail("RTL_SOURCE_CHANGED", "STAGING_UNAVAILABLE_OR_STALE")`. If the new function uses the module's managed-I/O helpers (which raise `SafeIOError`), its failure surfaces as `RTL_SOURCE_CHANGED`. (Out-of-scope confirmation: `managed_io.create_directory`/`make_directory` raise `SafeIOError`.)

**Recommendation.** Require `create_child_env_directory` and `verify_child_env_directory` to translate every error into `RunFailure("RTL_ARTIFACT_UNAVAILABLE", <token>)`. Add a contract test that a creation failure (not only a cpu-start re-check failure) yields that code.

### C2R2-D-07 — Nit — The directory rule prescribes path-based primitives

**Location:** contract "`<child-env>` directory" ("created by `os.mkdir(path, 0o700)` followed by `os.chmod(path, 0o700)` … checked with `lstat`").

**Evidence.** Studio's existing staging uses anchored, fd-relative creation (`create_directory(self.runtime_root, directory)` returning an anchor, with `fchmod` on the descriptor). The literal prescription pushes Studio toward a path-following `chmod`. The harness rule checks the `child-env` parent but not `<build-dir>` itself.

**Recommendation.** State the rule semantically: exclusive creation, final mode exactly 0700 regardless of umask, real directory, owned by the current user, checked without following links. Permit anchored or `dir_fd` implementations. Optionally require that `<build-dir>` is not group- or world-writable.

### C2R2-D-08 — Nit — Validator precedence and the code for a `Popen` `OSError`

**Location:** contract "Harness order and refusal".

**Evidence.** The validator raises `RTL_INSTALLATION_CHANGED` for a tuple mismatch or `RTL_ARTIFACT_UNAVAILABLE` for a directory-rule failure, without stating which check runs first when both fail. The text also says "any other exception (for example `OSError` from `Popen`) records `RTL_ARTIFACT_UNAVAILABLE`". A missing or non-executable apphost is an installation fact, and Studio maps the analogous `LAUNCH_FAILED` to `RTL_INSTALLATION_UNAVAILABLE`.

**Recommendation.** Fix the order (tuple first, then directory rules) so the refusal tests are deterministic, and record the rationale for coding a launch `OSError` as `RTL_ARTIFACT_UNAVAILABLE`, or choose the closest admitted code consistently with Studio.

### C2R2-D-09 — Nit — The retained record is underspecified

**Location:** contract "Retained record".

**Evidence.** `"perRun": [<sorted names of per-run entries>]` relies on the earlier sentence that "`<child-env>`, mode, run ID and nonce are per-run values". That implies `["HOME","TMPDIR","XVERSE_TRACE_MODE"]` for `none`, but the list is never stated. For a pre-launch refusal (an override adding `PATH`), it is unspecified whether `names` lists the table's names or the attempted dict's names.

**Recommendation.** Give literal `names` and `perRun` arrays for each mode. State that the record always reflects the mode's table, with `witness` carrying the outcome, and that refused tuples are not echoed.

### C2R2-D-10 — Nit — One Studio test is tautological

**Location:** STV-T004 step 3, `test_fixed_installation_uses_exact_child_environment`.

**Evidence.** The test checks "the prepared `FixedProcessInstallation.environment` equals `tuple(sorted(closed_child_environment(...).items()))`". It compares the function with itself, so a wrong table would pass. `test_child_environment_table` covers the literal values, but only for the function, not for the launched binding.

**Recommendation.** Compare the prepared binding's environment with the literal table, instantiated with the run's expected `<CPU staging>/child-env/{home,tmp}` paths.

### C2R2-D-11 — Nit — The premise for transferring the proof to Studio is implicit

**Location:** contract "Studio" and "Basis and limits".

**Evidence.** Studio performs no runtime `/proc` inspection and relies on test-time inspection. That is sound only while the production launch uses the same Renode closure and the same provider launch code as the tested run. Neither the amendment nor the contract states this dependency.

**Recommendation.** Add a sentence stating that the property transfers to production only for a run whose enrolled `renodeClosureDigest` and provider `implementationDigest` equal those of the STV-T004 evidence. Any change to either requires rerunning the RV-T004 qualification and the STV-T004 native tests.

### C2R2-D-12 — Nit — Fenced Studio runs retain sensitive `<child-env>` content with no backup consequence allocated

**Location:** contract "`<child-env>` directory" ("their contents … are never copied") and "Studio" ("retained with it under unknown-release fencing"); design §9 ("the new collections/files must be included in backup/restore").

**Evidence.** Under unknown-release fencing, the CPU staging is retained indefinitely, and with it the history containing absolute paths and the 1.5 MB extracted library. Design §9 requires new owned roots to be included in backup and restore, while the contract forbids copying this content.

**Recommendation.** Allocate to the STV-T007 backup/retention inventory an explicit exclusion (or redaction) of `staging/*/cpu/child-env`, and state how a fenced run's retained `child-env` is handled during host maintenance.

## Counts

- Blocker: 0
- Major: 3 (C2R2-D-01, C2R2-D-02, C2R2-D-03)
- Nit: 9 (C2R2-D-04 through C2R2-D-12)
