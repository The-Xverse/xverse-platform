# A-001 round 4 — Design Critic (Goldfish) report

Mode: REVIEW. Target: frozen `reviews/A-001/round-4/target/` (A-001.md, A-001-evidence.json, contracts/runtime-and-evidence.md, contracts/verification-receipt.md, implementation-files.json, design_draft.md §3/§6/§7/§9/§11, SDK `process.py`/`permissions.py`). Read-only context: platform harness `run.py` and `tests/test_direct_capture.py`. Standard: feature-spec-standard.md (alternatives, risks and limits).

Line numbers refer to the target files. "RE" = `contracts/runtime-and-evidence.md`. "A1" = `egm/amendments/A-001.md`.

---

## R4-D-01 — Major — An early child exit before the witness read gets reported as an environment-integrity failure

**Location:** RE:94 ("Harness witness after launch"). A1:36 (witness tests). Harness `run_direct_case` (`fail()` keeps the first failure code; early-exit paths at the `state == "exited"` branches).

**Evidence:** RE:94: "After launch and before accepting `ready.json`, the harness reads `/proc/<pid>/environ` once … On a mismatch it records failure `RTL_INSTALLATION_CHANGED` and witness `mismatched`; on a read error it records the same failure and witness `unread`." The harness keeps the first code: `def fail(self, code): if self.failure is None: self.failure = code`.

Suppose the apphost exits before the read, for example because model or ELF loading crashes. On Linux, `/proc/<pid>/environ` of an exited but not yet reaped child reads 0 bytes, because the child no longer has an mm. That yields a "missing entry" comparison, so the witness is `mismatched` and the failure is `RTL_INSTALLATION_CHANGED`. If the child has already been reaped, the read raises `ENOENT`/`ESRCH`, giving witness `unread` and the same failure. Either way, the case later reaches `RTL_READY_MISSING` or `RTL_PROCESS_EXITED_UNEXPECTEDLY`, but first-wins suppresses that code. A crash is then reported as environment tampering. This is a false integrity alarm, and it hides the real failure from diagnosis.

"After launch and before accepting `ready.json`" also leaves room for a late read, for example after the first `wait_for` polls. A late read makes this window larger.

**Recommendation:**
- Read immediately after `Popen` returns, before the first poll.
- Classify the outcome against the child state:
  - Empty bytes, or `ESRCH`/`ENOENT`, together with `process.poll() is not None`, gives witness `unread` and no `RTL_INSTALLATION_CHANGED`. The existing exit codes then apply.
  - Only a non-empty, mismatching block from a live child gives `mismatched`/`RTL_INSTALLATION_CHANGED`.
- Alternatively, state an explicit precedence in which exit codes win over a witness `unread`.
- Add a regression test: `environ_reader` returns `b""` while the child is reported exited, and the test asserts the exit code is not replaced.

## R4-D-02 — Major — The witness-failure path ends with `stopReason="completed"`, and the rejection rationale for immediate termination is factually wrong

**Location:** RE:94 ("proceeds exactly like a case with an invalid capture … `stopReason` follows the existing rules"). A1:63 (alternative "Terminating the child immediately …"). RE:178 (`stopReason` enum).

**Evidence:**
- A1:63 says immediate termination is "rejected; it needs a new `stopReason`". The closed enum at RE:178 already contains `result-invalid`. The harness already terminates on an invalid ready marker with that value: `return terminate_for("result-invalid")`. No new value is needed.
- In the harness, the invalid-capture path that RE:94 adopts selects normal completion: `if owner.select("completed"): result.stop_reason = "completed"` even when `result.failure is not None`. A witness-mismatched child therefore runs the full workload for up to 30 s. That child may have, for example, an unexpected `DOTNET_EnableDiagnostics` value and an open diagnostics listener. It is then retained as `stopReason="completed"` with a normal cooperative stop and `failure=RTL_INSTALLATION_CHANGED`.
- The same witness failure yields `result-invalid` instead if the ready marker is also invalid. The recorded `stopReason` for one witness failure thus depends on unrelated later events.
- The A1:36 witness tests do not assert `stopReason`, so this behavior is unpinned.

**Recommendation:** Pick one:
- Preferred: on `mismatched`/`unread` (subject to R4-D-01), select terminal intent `result-invalid` through the existing `terminate_for` path. This adds no enum value; first-wins keeps `RTL_INSTALLATION_CHANGED`.
- Or keep the current behavior, and both state the resulting `stopReason` (`completed`, or the intent value) in RE:94 and assert it in both witness tests.

In either case, correct the A1:63 rationale.

## R4-D-03 — Major — The harness cleanup trigger is keyed to the wrong state, which leaks private directories in roster cases and leaves no recovery path

**Location:** RE:96 ("Harness cleanup"). RE:92 (refusal cleanup). A1:33–36.

**Evidence:**
- RE:96 says: "After the child is released (observed exited) … removes `<build-dir>/child-env/<runId>` … If cleanup is `unknown`, the directory is left in place."
- In the harness, `result.cleanup` is set only inside `cleanup()`. Several paths return with `cleanup=None` and never call it: the early-exit branches (`RTL_READY_MISSING`, `RTL_RESULT_MISSING`, `RTL_PROCESS_EXITED_UNEXPECTEDLY`) and the `publish_stop=False` watchdog path. These include two of the seven roster tests, `test_unexpected_child_exit` and `test_owner_wait_watchdog`, which run on every qualification.
- The contract does not say whether `cleanup=None` removes the directory. A1:33 asserts removal only for the two positive roster tests.
- For `unknown`, the harness `finally` safety net signals and then `process.wait()`s the child. By the time the removal step runs, the child is reaped, so leaving the directory has no justification.
- No rule ever removes or reports a left-behind directory. Such a directory holds the monitor history with absolute paths and the extracted native library.
- RE:92 covers only validator and directory-rule refusals. Other pre-launch exceptions in `run_direct_case` (`copy_verified`, `render_template`, `need(not own_children())`) are not covered if `<child-env>` is created before them. Creation order is unspecified.

**Recommendation:**
- Define removal as "in the `finally` path, after the original child is reaped and orphan handling has run, independent of `result.cleanup`". Leave the directory only when reaping itself did not complete.
- Make `<child-env>` creation the last step before validation and launch. Require any exception after creation to remove it.
- Have `qualify` list and refuse, or at least report, stale `<build-dir>/child-env/*` entries at start.
- Add removal assertions to `test_unexpected_child_exit` and `test_owner_wait_watchdog`.

## R4-D-04 — Major — Studio's environment identity is asserted, not bound: launchDigest cannot be reproduced and nothing ties Studio's table to the qualified table

**Location:** RE:75, RE:86, RE:98 ("Studio … relies on the native qualification of the identical table under the operator-selected trust record"), RE:102 ("adds no receipt … field"). A1:64. design_draft §7 (launchDigest).

**Evidence:**

(a) launchDigest cannot be recomputed by any reader. Its preimage (`process.py` `installation_digest`) contains `workingDirectory`, the file paths and the environment tuple with the absolute `<child-env>` paths. The SDK says "environment/path values themselves never enter a summary". RE:100 retains "No absolute path or per-run value". So the launchDigest retained in provenance is an opaque commitment, not evidence that a reader can check against the closed table. The claims "the tuple is bound by launchDigest" (RE:98) and "launchDigest already binds the exact tuple" (A1:64) overstate what it proves after the run.

(b) Nothing enforces "identical table". The harness table is bound only through `run.py` in the receipt's `sourceFilesDigest`. Studio's table is bound only through Studio's `implementationDigest`. The receipt carries no environment record (RE:102). Enrollment and the trust record therefore never compare the two. The only equality check is an STV-T004 unit test against literals in the other repository (A1:40). This is the same class of gap that M0-R1-01 raised: a proof depends on an environment that no binding identity records.

(c) The qualified no-listener property also depends on launch parameters that differ between the two sides. The harness uses `Popen(..., stdin=DEVNULL, stdout=log, start_new_session=True)`. The SDK `launch` uses `stdin=PIPE, stdout/stderr=DEVNULL`, with no new session. The location of `<child-env>` also differs. Equality of the environment table alone does not carry the harness result over to Studio.

**Recommendation:**
- Define a path-free canonical environment *shape*: names in order, fixed values, and per-run entries as placeholders. Fix its SHA-256 as a contract constant in RE. This needs no new receipt, schema or HTTP field.
- The harness asserts the constant and records it in `childEnvironment`.
- The STV-T004 test asserts that Studio's builder output, with paths replaced by placeholders, hashes to the same constant.
- State explicitly in "Basis and limits" that launchDigest is a non-reproducible per-run commitment.
- State that Studio-side equality with the qualified table is established by the shared contract constant and tests, not by the trust record.
- Name the remaining launch-parameter differences as a limit carried to M1 qualification.

## R4-D-05 — Major — The extracted-library closure exception is unbounded and unverified, and a cheap verification alternative was not considered

**Location:** RE:33 (tool-closure exception). RE:102. A-001-evidence.json E3 and `limits`.

**Evidence:**
- RE:33: "the pinned apphost extracts one native runtime library … those extracted bytes are not separately pinned … This is a recorded limit."
- The only basis is E3. A-001-evidence.json describes it as a "self-quitting probe, NOT the normative capture/wait/stop recipe". Its limits are "trace mode vcd not measured" and "single host and run".
- Nothing in RV-T004 or STV-T004 checks that exactly one file is extracted, or what its bytes are. RE:88 forbids copying `<child-env>` contents and requires their removal, so no evidence of the extraction survives.
- The exception therefore admits any number of unpinned loaded native files, in either mode, without detection. This weakens the "loaded managed/native runtime files" closure that renodeClosureDigest is meant to represent.
- The stated protection (mode-`0700` `TMPDIR` "prevents other users from substituting them") is correct as scoped. It does not state that same-uid processes are outside the threat model.
- The amendment's alternatives (A1:56–64) do not consider pinning the extracted bytes. The extraction is deterministic, so its hash could be pinned and checked after release.

**Recommendation:**
- Before removing `<child-env>`, after release, inventory `<child-env>/tmp`: count, sizes and SHA-256 values, recorded path-free (for example `childEnvironment.extracted: [{sizeBytes, sha256}]`).
- Require exactly the expected single entry, with a pinned hash as a source constant or trust-record closure fact. Fail with `RTL_INSTALLATION_CHANGED` otherwise.
- Apply the same check in Studio during cleanup, before staging removal. Otherwise downgrade the wording from "extracts one" to "was observed to extract one in E3".
- State the same-uid assumption explicitly.
- Add the rejected or accepted pinning alternative to the alternatives list.

## R4-D-06 — Nit — The permit rejection rationale contradicts the public API and design §7

**Location:** A1:64. RE:98 ("no other permit field carries it").

**Evidence:** A1:64 says "the SDK permit has no per-run field". `permissions.py`: `class HostExecutionPermit: """Host-supplied single-run grant …"""`, with `runtime_binding_digest: str | None = None`, checked by `validate(..., runtime_binding_digest=...)`. design_draft §7: "The host-bound `HostExecutionPermit` contains the exact preparation/lifecycle/runtime binding".

**Recommendation:** Give the actual reason. Most likely the tuple's per-run values (`<child-env>`, and the scripts rendered with the nonce) exist only after `cpu-prepare`, after permit validation, so launchDigest cannot be known when the permit is issued. Alternatively, state how `runtime_binding_digest` relates to launchDigest.

## R4-D-07 — Nit — The `childEnvironment.fixed` record mixes actual values and placeholders, and contradicts the per-run classification

**Location:** RE:86, RE:100.

**Evidence:** RE:86 says "`<child-env>`, the mode, run ID and nonce are per-run values; they enter launchDigest only". RE:100 retains the mode twice (`"mode"` and `fixed.XVERSE_TRACE_MODE`), and `<mode>` there "is the actual mode". In `vcd`, `fixed` also contains `"<captureNonce>"`/`"<runId>"` "as literal placeholders". One map then holds real values next to placeholder strings, under the name "fixed" for values that are not fixed.

**Recommendation:** Classify XVERSE_TRACE_MODE as a retained mode-selected constant rather than per-run. Move the nonce and run-ID names to a separate list, for example `"perRun": ["XVERSE_TRACE_NONCE", "XVERSE_TRACE_RUN_ID"]`. Keep `fixed` for true constants only.

## R4-D-08 — Nit — Studio refusal and lifecycle details are incomplete

**Location:** RE:88–90, RE:98, RE:106/131. design_draft §9 (backup/retention).

**Evidence:**
- RE:90 attaches "created in `cpu-prepare` together with the generated scripts" to the CPU staging directory. It never says which phase creates `<child-env>` and its subdirectories.
- RE:98 adds a directory check in `cpu-start` "before constructing `FixedProcessInstallation`". RE:131 adds the script recheck "Immediately before `cpu-start` acquisition" with `RTL_SOURCE_CHANGED`. Their order and precedence are unstated.
- The `execution.stopReason`/`childState` values for this pre-acquisition refusal are not given. They are presumably null.
- §9 requires new files to be "included in backup/restore". If CPU staging persists under unknown-release fencing (RE:98), `<child-env>`, with its absolute-path history and extracted library, could be swept into backups. RE:88 excludes only "Argus evidence, retained qualification evidence or portable exports".

**Recommendation:**
- Name the creating phase (`cpu-prepare`).
- Order the two checks and allow both codes in `reasonCodes`.
- State `stopReason=null` and `childState=null`.
- Add backup/restore to the exclusion list.

## R4-D-09 — Nit — Harness implementation details that affect correctness are unstated

**Location:** RE:89, RE:92, RE:94. A1:35.

**Evidence and recommendation:**
- **Absolute paths:** qualification passes `"buildDir": str(args.build_dir)`, which may be relative (`build/rtl-verification`). HOME and TMPDIR must be absolute (RE:80–81) and the child's cwd is `work_dir`. State that `<build-dir>` is made absolute before `<child-env>` is derived.
- **Directory modes:** `mkdir(0o700)` is reduced by the umask. Require an explicit `chmod` or a post-creation mode check.
- **`/proc` environ parsing:** specify it. Strip the single trailing NUL, split each entry at the first `=`, compare bytes, and bound the read size.
- **Scope of directory removal:** RE:92's "the directories this call created are removed" conflicts with the A1:35 oracle "no directory created by the call remains". The latter includes `work_dir`, which `run_direct_case` creates, so its staging and scripts would be deleted. That conflicts with retaining ordinary failure diagnostics (verification-receipt.md §2). State which directories are meant.

## R4-D-10 — Nit — The Robot check keeps the inherited host environment inside the receipted qualification

**Location:** RE:73. A1:9. verification-receipt.md §4 (robot group).

**Evidence:** "The standalone Robot/`renode-test` check keeps its existing recipe and is out of scope". That check is still a receipted group (`robot`) of the same `qualify`. Its Renode runs with the inherited, host-dependent environment, which is the M0-R1-01 condition.

**Recommendation:** Add a limitation sentence. The robot group's Renode environment is inherited and unrecorded, and that group makes no no-listener or environment claim.

## R4-D-11 — Nit — Two reused reason codes stretch their meaning

**Location:** RE:92, RE:98, RE:242.

**Evidence:**
- `RTL_ARTIFACT_UNAVAILABLE` (mapped to `404` at RE:242) is used for a private scratch-directory rule failure.
- `RTL_INSTALLATION_CHANGED` is used for a disagreement between the harness's own builder and validator, which in practice only test overrides can cause.

Both are in the closed vocabulary, so this is consistent but semantically loose.

**Recommendation:** Add one sentence to the vocabulary paragraph recording these two mappings, so readers do not interpret them as artifact-store or enrollment events.

---

## Counts

- Blocker: 0
- Major: 5 (R4-D-01, R4-D-02, R4-D-03, R4-D-04, R4-D-05)
- Nit: 6 (R4-D-06 to R4-D-11)
