# A-001 confirmation round — Design Critic (Goldfish) report

Mode: REVIEW. Target: frozen tree `reviews/A-001/confirmation/target/` (amendment `A-001.md`, `A-001-evidence.json`, amended `contracts/runtime-and-evidence.md` "Closed child environment (amendment A-001)" plus the tool-closure limit, `contracts/verification-receipt.md`, `contracts/rtl-source-identity.md`, `implementation-files.json`, `design_draft.md` (SHA-256 `e048f362…797e`, matches the amendment), `evidence/reviews/m0-review-round1.md`, SDK `process.py`/`permissions.py`). Read-only context: platform-024 `run.py` and `tests/test_direct_capture.py` (HEAD `9858f52e8`), Studio-002 `execution.py` (HEAD `8a2d038d`). Standard: feature-spec-standard.md (alternatives, risks and limits, failure modes).

Overall: the closed per-mode table is minimal and backed by measurements (E1–E3). The private `<child-env>` rules, the refusal order (tuple equality before directory rules), the first-failure-wins witness that reuses the existing `result-invalid` owner stop, and the use of the status-change time (ctime) for the escape check (which also catches writes into a stale same-PID directory) are sound. Studio's obligations are proportionate, and Studio's own native inspection (environ, socket fds, descendants), not inference alone, establishes the property for Studio's launch. Two defects remain at Major severity. Both are in the harness termination/cleanup and escape-check semantics, which are the areas this round was asked to confirm.

---

## CF-D-01 — Major — shared-`/tmp` escape check: the "launch" reference instant is undefined, and coarse filesystem timestamps make the gating negative test nondeterministic

**Location:** `contracts/runtime-and-evidence.md`, "Harness cleanup" ("Shared-temporary escape: after reaping a launched child, if `/tmp/renode-<child pid>` exists and its status-change time is not earlier than the launch …"). `A-001.md` RV-T004 test `test_child_environment_shared_tmp_escape_detected`, and item 5 (the test joins `DIRECT_REGRESSION_CASES`).

**Evidence:**
- The contract never says which clock or instant "the launch" is. The existing harness's only wall-clock launch value is `launch_wall_ns = time.time_ns()`, taken immediately before `subprocess.Popen` (`run.py` ~l.1348–1351). An implementer will naturally compare `st_ctime_ns >= launch_wall_ns`.
- Linux inode timestamps come from the coarse clock (`current_time()` → coarse real time, updated once per tick). This host runs kernel `6.8.0-149-generic` with `CONFIG_HZ=1000`, so the tick is 1 ms; Ubuntu 22.04 GA kernels use 250 Hz, a 4 ms tick. A directory created less than one tick after a fine-grained `time.time_ns()` sample can therefore carry a ctime *earlier* than that sample.
- The negative-control test creates the directory inside `environ_reader`, which "creates the directory `/tmp/renode-<pid>` for the pid it receives and then returns the real bytes". It runs immediately after `Popen` returns, typically within a few milliseconds and possibly within one tick of `launch_wall_ns`. In that case the check reports `sharedTmpEscape: false` and no failure. The test, which asserts `result.failure == "RTL_INSTALLATION_CHANGED"` and `sharedTmpEscape is True`, then fails intermittently.
- `qualify` gates on that class: `check_unittest_result(results / "direct-regression.json", DIRECT_REGRESSION_CASES)` (`run.py` ~l.2164). A timing flake in this test therefore blocks the required re-verification step 1. A real Renode escape (written hundreds of milliseconds after launch) is detected correctly. The defect is in the qualification's own negative control and in the unspecified reference.

**Recommendation:** Define the reference instant in the contract, using one clock domain on both sides. For example: "the ctime of `<child-env>/tmp` as returned by `lstat` immediately after its creation". That value comes from the same coarse filesystem clock and still precedes any child write. Alternatively, keep `launch_wall_ns` and state an explicit coarse-clock tolerance. Independently, make the test wait at least a few ticks (for example 20 ms) before `mkdir`, or create the directory from a delayed thread, so the test does not depend on kernel HZ or Popen latency.

## CF-D-02 — Major — the "could not be reaped" cleanup branch relies on a bound and a control flow that the existing `finally` does not have

**Location:** `contracts/runtime-and-evidence.md`, "Harness cleanup" ("In the same `finally`, after the existing descendant inspection … If the child could not be reaped (the wait raised or did not return in the existing bound), the harness records the `TMPDIR` observation, leaves `<child-env>` in place, and the existing `RTL_CLEANUP_UNKNOWN` applies."). `A-001.md` "Implementation" item 3.

**Evidence (existing `run.py` `finally`, ~l.1511–1538):**
```
if process.poll() is None:
    result.fail("RTL_CLEANUP_UNKNOWN")
    try:
        os.killpg(process.pid, signal.SIGTERM); process.wait(timeout=3)
    except (ProcessLookupError, subprocess.TimeoutExpired):
        ... os.killpg(process.pid, signal.SIGKILL) ...
        process.wait(timeout=3)          # a TimeoutExpired here propagates out of finally
process.wait()                           # unbounded
...
result.orphans = own_children()          # "the existing descendant inspection"
...
(work_dir / "harness-observations.json").write_bytes(...)
```
- The `finally` contains no "existing bound" after which the child counts as unreaped. Either the second `wait(timeout=3)` raises and the exception leaves `run_direct_case` (no result is returned and `harness-observations.json` is not written), or the unconditional `process.wait()` blocks forever.
- The contract places the A-001 decision "after the existing descendant inspection", which runs only after that unbounded `wait()` has returned. When control reaches that point, the child has always been reaped. The unreaped branch, and the record values it implies, therefore cannot be reached under the existing control flow that the amendment says to keep. The amendment also does not say what `sharedTmpEscape` holds in that branch. The record grammar allows `true|false|null`, but only "nothing launched" is mapped to `null`.
- The outcome happens to be safe (`<child-env>` is not removed if the exception escapes), but the specified observable behavior (`TMPDIR` record written, `RTL_CLEANUP_UNKNOWN` returned) cannot be produced. No test covers it, so the divergence would go unnoticed. This is the area that cycle-2 D-01/I-01 repaired.

**Recommendation:** Either (a) state the new control flow explicitly: replace the final `process.wait()` with a bounded wait, catch `TimeoutExpired` on both waits, mark the child unreaped, skip the descendant inspection and escape check, set `sharedTmpEscape: null`, keep `<child-env>`, still write `harness-observations.json` and return `RTL_CLEANUP_UNKNOWN`. Or (b) state that an unreaped child raises out of `run_direct_case` as it does today, with `<child-env>` left in place and no record, and remove the unreachable branch text. Option (a) is preferable because it preserves evidence.

---

## Nits

### CF-D-03 — Nit — the "nothing launched" path is described twice, and the two descriptions differ on removal
**Location:** contract "Harness order and refusal" vs "Harness cleanup".
**Evidence:** The refusal paragraph says "`<child-env>` is removed if this call created it (never a path that already existed …) and the result is returned without writing `harness-observations.json`". The cleanup paragraph says "If nothing was launched, or the existing `finally` has reaped the child, the harness records the `TMPDIR` observation …, checks the shared-temporary escape …, and then removes `<child-env>` recursively". If an implementation routes a refusal through the `finally`, the second rule would delete a pre-existing `<child-env>/<runId>`. `test_child_environment_refuses_preexisting_child_env` would catch that, but the text should not invite it.
**Recommendation:** Delete "If nothing was launched, or" from the cleanup paragraph, or say explicitly that the refusal paragraph alone governs the pre-launch path.

### CF-D-04 — Nit — the witness discards a successfully read non-empty environment when `poll()` then reports exit
**Location:** contract "Harness witness" ("reads `/proc/<pid>/environ` once and then calls `process.poll()`. If `poll()` reports exit or the read returned zero bytes … the witness is `unread`").
**Evidence:** A child that is launched with a wrong environment and exits within microseconds of a successful non-empty read is recorded as `unread`, and the evidence loses a real mismatch. The run still fails through the early-exit classification, so this does not affect safety.
**Recommendation:** Classify `unread` only when the read failed or returned zero bytes. Compare any non-empty read regardless of a later exit, and do not record a witness failure code in that case (keep the early-exit code first).

### CF-D-05 — Nit — the witness comparison domain (bytes vs `str`) is unspecified
**Location:** contract "Harness witness" ("readable bytes are split on NUL … giving `matched` when the pairs equal the launched dict exactly").
**Evidence:** The launched dict holds `str` values, while `/proc` yields bytes. Decoding non-UTF-8 bytes could raise inside the `try` instead of producing `mismatched`.
**Recommendation:** Specify the comparison on bytes, for example `{os.fsencode(k): os.fsencode(v)}`, or state that a decode failure counts as `mismatched`.

### CF-D-06 — Nit — the validator's directory rules do not say whether they cover `<child-env>` itself
**Location:** contract "Harness order and refusal" ("only after that does it check that `HOME` and `TMPDIR` meet the directory rules, including mode `0700`").
**Evidence:** The `<child-env>` rules require "only entries … `home` and `tmp`" and mode 0700 on all three directories, but the validator text names only `HOME` and `TMPDIR`. Studio's `verify_child_env_directory(child_env)` takes the parent, so the two implementations may check different scopes.
**Recommendation:** State that the harness validator checks `<child-env>` (exact membership, mode, owner, `lstat`) as well as `home` and `tmp` (empty, mode, owner), matching Studio.

### CF-D-07 — Nit — the same launch failure gets different codes in the harness and in Studio, and the harness code vocabulary is not named
**Location:** contract "Harness order and refusal" ("any other exception (for example `OSError` from `Popen`) records `RTL_ARTIFACT_UNAVAILABLE`") and "Harness witness" (`RTL_INSPECTION_UNAVAILABLE`); Studio `execution.py` `_start_cpu` (`except OSError: _fail("RTL_INSTALLATION_UNAVAILABLE", "LAUNCH_FAILED")`).
**Evidence:** The closed result `reasonCodes` set contains neither `RTL_INSPECTION_UNAVAILABLE` nor the harness's existing `RTL_DIRECT_CHILD_OR_LISTENER`. A launch `OSError` is coded `RTL_ARTIFACT_UNAVAILABLE` in the harness but `RTL_INSTALLATION_UNAVAILABLE` in Studio. The subsection says it "adds … no reason code", which is true only because harness codes form a separate, unnamed vocabulary.
**Recommendation:** Add one sentence saying that harness `failure` codes are a harness-local vocabulary that is not mapped into `HardwareResult.reasonCodes`. Note the intentional difference in launch-failure coding, or align the two.

### CF-D-08 — Nit — the extracted-library record has no reader, and the rationale for not gating it is weaker than it needs to be
**Location:** contract tool-closure "Limit (amendment A-001)"; `A-001.md` Alternatives ("Gating on the extracted library's digest: deferred until repeated measurement").
**Evidence:** "a difference is visible in evidence but does not fail qualification, because the digest was measured once on one host". No acceptance step, evidence check or reviewer checklist is required to read `extractedLibraryMatchesMeasured`, so a `false` value passes silently. The stronger argument goes unused: the bytes are extracted from closure-verified managed assemblies into a mode-0700 private directory, so a mismatch would indicate non-deterministic extraction or a same-user tamper, not an unverified dependency.
**Recommendation:** Record that argument. Require that the RV-T004 evidence review explicitly disposes of any `extractedLibraryMatchesMeasured != true` in either native case. That costs nothing and gives the field a reader.

### CF-D-09 — Nit — the proof transfer to Studio is procedural for enrollment and leaves out the escape property
**Location:** contract "Studio" ("The harness qualification transfers to a Studio launch that uses the same enrolled Renode runtime closure and this same table …"); `A-001.md` "Compatibility impact" ("the operator-selected trust record for M1 is generated from the provenance commit's qualification").
**Evidence:** Nothing in the enrolled bundle, build receipt or trust record states, in machine-checkable form, the environment under which the bundle was qualified. A pre-A-001 bundle (qualified with the inherited environment) is indistinguishable at enrollment, and only operator selection prevents its use. Studio's native test (item 3) checks environ, socket fds and descendants, but not the shared-`/tmp` escape that the harness gates on.
**Recommendation:** Say that the transfer is procedural at enrollment, with the operator selecting a post-A-001 trust record. Add `/tmp/renode-<pid>` absence (with the CF-D-01 reference) to Studio's native live-child inspection, so that Studio establishes the full harness property set directly.

### CF-D-10 — Nit — admission-test edits are assigned to STV-T004, but the allowlist assigns that file to STV-T002/STV-T003
**Location:** `A-001.md` STV-T004 item 4 ("the admission, execution and evidence tests … assert the native outcome under STV-T004's (admission, execution) …"); `implementation-files.json` entry `tests/contract/test_renode_verilator_admission.py` → `"tasks": ["STV-T002","STV-T003"]`.
**Evidence:** The amendment says "A-001 adds no entry" and relies on the path being allowlisted, but the task attribution differs. In addition, `test_enrolled_tuple_preflights_ready_and_dispatch_refuses_before_acquisition` names a gate behavior that will no longer hold. The amendment defers its new assertion to STV-T004's done condition ("Real Renode runs through the public lifecycle …"), which says nothing about this test.
**Recommendation:** Attribute the admission-test edit to a task the allowlist names for that file, or record the task extension. State whether the test is renamed or keeps its name with new semantics.

### CF-D-11 — Nit — the deferral to §11/§12 is sound for evidence formats but contradicts the amendment's own scope statement
**Location:** `A-001.md` "Scope of this amendment" ("It does not restate how Studio's existing tests are written …") vs STV-T004 item 5 (the `fake-child.json` stand-in specification); `design_draft.md` §11 ("All tasks currently remain unstarted").
**Evidence:** Item 5 specifies fixture mechanics, which is reasonable because the closed environment removes `FAKE_*` passing. That is exactly the kind of detail the scope sentence says is deferred. §11 is stale about task state; the amendment's "Current task state" term compensates. §12's manifest rule is generic and does suffice for the evidence files.
**Recommendation:** Narrow the scope sentence: "except where the closed environment breaks an existing fixture mechanism (item 5)".

### CF-D-12 — Nit — the refusal path leaks the open log handle
**Location:** contract "Harness order and refusal"; `run.py` ~l.1347 (`log = (work_dir / "renode-output.log").open("wb")` before `Popen`).
**Evidence:** `<child-env>` creation and validation are placed between the existing `open` and `Popen`. A refusal returns without the existing `log.close()`.
**Recommendation:** Either require the refusal path to close `log`, or move `<child-env>` creation and validation before the log is opened.

---

## Counts

- Blocker: 0
- Major: 2 (CF-D-01, CF-D-02)
- Nit: 10 (CF-D-03 … CF-D-12)
