# A-001 cycle 2 round 1 — Design Critic (Goldfish) report

Mode: REVIEW. Target: frozen tree `reviews/A-001/cycle-2/round-1/target/` only (amendment `specs/024-rtl-verification-studio/egm/amendments/A-001.md`, `A-001-evidence.json`, `contracts/runtime-and-evidence.md` (RE), `contracts/verification-receipt.md`, `contracts/rtl-source-identity.md`, `implementation-files.json`, `design_draft.md`, SDK `process.py`/`permissions.py`). Read-only context: platform harness `run.py` and `tests/test_direct_capture.py` in `worktrees/platform-024`. Standard: feature-spec-standard.md. Line numbers refer to the target files.

Overall: the closed per-mode table, the private `<child-env>`, the harness refusal ordering and the `terminate_for("result-invalid")` witness path are coherent and minimal (four names in `none`, six in `vcd`, each justified by E1–E3). The SDK fits: `FixedProcessInstallation.launch` passes `env=dict(self.environment)` (process.py:111), and `installation_digest` hashes the ordered tuple (process.py:82–85). The reason codes the amendment uses (`RTL_INSTALLATION_CHANGED`, `RTL_ARTIFACT_UNAVAILABLE`, `RTL_CLEANUP_FAILED`, `RTL_CLEANUP_UNKNOWN`) and the `result-invalid` stopReason all belong to the closed vocabularies (RE:178). The remaining defects are in the extracted-library exception, which the amendment adds in this cycle, in how a witness on an exited child is classified, and in how strong the Studio "proof transfer" really is.

---

## C2R1-D-01 — Major — Studio loads the extracted native library without any check, which is the alternative the amendment itself rejects

**Location:** RE:33 (tool-closure exception); RE:98 (Studio); A-001.md:42 (STV-T004 tests), A-001.md:72 (alternatives).

**Evidence:** RE:33 states that "Tool closure verification covers the portable Renode apphost and its loaded managed/native runtime files", then adds the exception: "Studio does not re-hash it at runtime". The amendment's alternatives say: "Trusting the extracted library without a hash: rejected; the harness pins its digest so a different extraction is detected." The STV-T004 native tests (A-001.md:42) assert only environ, listening sockets and child processes. No Studio test or runtime step looks at `<child-env>/tmp`.

**Problem:** On the production path (Studio), nothing checks the native code that every run loads. The harness pin detects a different extraction only during platform qualification on the qualifying host. It says nothing about the Studio host, the Studio data-root filesystem, or later runs. The closure claim in RE:33 is therefore false for Studio, and the amendment's own rejected alternative is exactly Studio's behavior. The pinned constant also exists only as a `run.py` constant, so no Studio identity (implementationDigest, trust record, installationDigest) binds it.

**Recommendation:** Pick one of these:
- (a) After release and before reverse cleanup removes the CPU staging, Studio hashes `<child-env>/tmp` under the same closure rule (pinned constant in Studio provider source, so implementationDigest binds it). A mismatch records `RTL_INSTALLATION_CHANGED` and fails delivery acceptance. This is a detective check, the same as the harness's.
- (b) Make the residual risk explicit. In RE:33, state that Studio's runtime closure excludes one extracted file. Add a STV-T004 integration assertion that the Studio-run `<child-env>/tmp` holds exactly the pinned file. List it as a limitation in Studio provenance.

Either way, remove the internal contradiction with the rejected alternative.

## C2R1-D-02 — Major — The pinned library digest and its survival after exit are not evidenced

**Location:** `A-001-evidence.json` (E3, limits); RE:33; A-001.md:29, A-001.md:34.

**Evidence:**
- E3 records only "TMPDIR (renode-<pid>/<uuid>.tmp, 1575616 bytes, a Renode-shipped native library extracted and then loaded…)", taken from strace.
- The evidence file records no SHA-256. Yet RE:33 and A-001.md:29 pin `2e0950d9…d8ac` as "measured on the pinned build in mode `none`".
- The listed limits are "self-quitting probe", "vcd not measured" and "single host and run".
- The roster tests are to assert `record["tmpFiles"]` "has exactly one entry whose `sha256` equals" the constant after a normal cooperative stop (A-001.md:34).

**Problem:**
1. The normative constant has no recorded provenance in the amendment's evidence: no command, file, or hash appears in the cited JSON.
2. Nothing establishes that the extracted file still exists after the child quits cleanly (stop.json, then `quit`) as opposed to SIGTERM or SIGKILL. Strace write counts show that the file was written, not that it outlives a graceful shutdown. If Renode cleans up its temporary directory on orderly exit, both normal roster cases fail with zero files. The check would then depend on the exit path: one file on SIGTERM or watchdog exit, zero on cooperative quit.
3. Determinism across runs is asserted from a single run. The file name is a per-run UUID, so the design assumes content stability without a second sample.

**Recommendation:** Before convergence, add a measurement E4 to `A-001-evidence.json`. Use the normative capture/wait/stop recipe (or at least the self-quitting probe plus a SIGTERM variant). Record the file listing of `<child-env>/tmp` after release for each exit path (cooperative quit, SIGTERM, SIGKILL), with the SHA-256 and size from at least two runs. If the file does not survive a cooperative quit, redefine the check (for example "zero or one file; if present, the pinned digest") and change the roster assertions to match.

## C2R1-D-03 — Major — The extracted-library closure check is underspecified: failure code, non-regular entries, bounds, traversal safety, and no negative test

**Location:** RE:33, RE:96, RE:102; A-001.md:31–38.

**Evidence:**
- RE:33: "hashes every regular file left in `TMPDIR` … requires exactly one file … any other count or digest fails the case."
- RE:96: "hashes the regular files under `<child-env>/tmp`".
- RE:102: "This subsection adds … no reason code."
- The seven new regression tests (A-001.md:36–38) cover pre-launch refusals and the witness only.

**Problem:**
- **No reason code.** "Fails the case" maps to no admitted code. The harness's `fail()` keeps the first failure, and this check runs last, so for a normal completion the code it records becomes the case failure. The code is unspecified and therefore implementation-chosen. It may even fall outside the closed vocabulary; the harness already emits non-vocabulary codes (see D-10).
- **Non-regular entries are ignored.** Only regular files are hashed and counted, so a symlink, FIFO, device or socket node in `TMPDIR` passes silently. A socket node there is the specific artifact .NET diagnostics creates in `TMPDIR` when enabled, so the check discards a free independent detector of the very regression A-001 guards against. "Exactly one file" also never says whether the `renode-<pid>` directory, or any other directory, is permitted.
- **No bounds.** Count and size are unbounded, so a misbehaving child can make the harness hash arbitrarily much data.
- **No safe traversal rule.** No-follow and `lstat` rules are given for removal ("without following symlinks") but not for the hashing walk.
- **No negative test.** No regression test proves that a wrong digest, zero files or two files fails the case, or that a removal failure yields `RTL_CLEANUP_FAILED`.

**Recommendation:**
- Specify the code (`RTL_INSTALLATION_CHANGED` fits the tool-closure meaning) and its precedence with respect to an earlier failure.
- Define the walk exactly: `lstat` every entry without following links; admit only directories plus exactly one regular file; treat any other node type as a closure failure. Give explicit bounds, for example at most 16 entries and at most 4 MiB, with the hash read through `O_NOFOLLOW` descriptors.
- Add regression tests (seams like `environ_reader` are fine) for: a wrong-digest file, an extra file, a socket/FIFO/symlink node, an empty `tmp` after normal completion, and an `rmtree` failure mapped to `RTL_CLEANUP_FAILED`.
- Update the "15 names" count in `DIRECT_REGRESSION_CASES` accordingly.

## C2R1-D-04 — Major — The witness classification for an exited child does not match Linux behavior

**Location:** RE:94; A-001.md:26, A-001.md:38.

**Evidence:** RE:94: "unreadable because the child has already exited → witness `unread` and no environment failure, so the existing early-exit classification … stands"; "readable but different → failure `RTL_INSTALLATION_CHANGED`, witness `mismatched`, and … `terminate_for("result-invalid")`".

**Problem:** When the direct child has exited but has not yet been reaped (a zombie, which is always the state before the harness's `poll()`/`wait()`), reading `/proc/<pid>/environ` does not fail. The kernel returns zero bytes, because the task has no mm. Under the stated parsing ("splits the bytes on NUL, drops the final empty element"), that is a readable empty set, so the rule classifies it as `mismatched`. The result is `RTL_INSTALLATION_CHANGED` and stopReason `result-invalid` instead of `RTL_READY_MISSING`/`RTL_PROCESS_EXITED_UNEXPECTEDLY`. The exact case the contract meant to protect (an apphost that dies instantly, for example because of an environment it cannot run in) is misdiagnosed as tampering. The amendment's unreadable test injects `PermissionError` and cannot reveal this.

**Recommendation:** Classify by process state, not by read success. After the read (successful or not), call `process.poll()`. If the child has exited, the witness is `unread` and no environment failure is recorded, whatever the bytes. Only when the child is still running does a byte comparison decide `matched`/`mismatched`, and an `OSError` decide `unread` plus failure. Add a regression test in which `environ_reader` returns `b""` while the child is already reaped or forced to exit.

## C2R1-D-05 — Major — The Studio "proof transfer" test is weaker than the harness property it claims to transfer

**Location:** RE:98 ("proven by STV-T004's native integration tests"), RE:102; A-001.md:42.

**Evidence:**
- The Studio test checks that the child "has no listening socket (no socket inode in `/proc/<pid>/fd` appearing as listening in `/proc/net/{tcp,tcp6,unix}`) and no child process", once, "while the Studio-launched Renode child runs".
- The harness it replaces checks more (`run.py` `inspect_direct_process`, `assert_no_descendants_or_listeners`):
  - tables `tcp,tcp6,udp,udp6,raw,raw6,unix`;
  - `socketCount == 0`;
  - fail-closed `InspectionUnavailable`;
  - at least 3 samples every 10 ms from launch to capture;
  - subreaper orphan detection.

**Problem:** The Studio launch differs from the harness launch in more than its environment. Per `process.py`:
- `stdin=PIPE` instead of `DEVNULL`;
- stdout and stderr go to `DEVNULL` instead of a log file;
- no `start_new_session`;
- different cwd and argv.

The property therefore has to be demonstrated directly, which the contract asserts it is. As specified, the test:
- does not see UDP or raw sockets;
- does not require zero sockets;
- has no sampling schedule (a single sample can miss a transient helper or socket);
- has no fail-closed rule (an unreadable table could read as "no listener");
- cannot detect a descendant that double-forks or exits between samples, because Studio has no subreaper and an orphan reparents away from the test process.

RE:98 and RE:102 nonetheless claim the property is "established".

**Recommendation:** Normatively require the STV-T004 integration test to reuse the harness criteria:
- all seven tables and `socketCount == 0`;
- fail-closed reads;
- sampling at most every 50 ms from first observation after `cpu-start` through capture, with a minimum sample count;
- orphan detection, either by running the test process as `PR_SET_CHILD_SUBREAPER` or by comparing the descendant sets before and after against the test's process tree.

Otherwise, weaken RE:98/RE:102 to say exactly what is sampled.

---

## Nits

**C2R1-D-06 — Nit — Overloaded `result-invalid` stopReason.** RE:94 maps an environment mismatch to stopReason `result-invalid`, while the harness's `INTENT_FAILURES["result-invalid"]` is `RTL_RESULT_INVALID`. Correctness depends on recording `RTL_INSTALLATION_CHANGED` before `terminate_for`, which the contract leaves implicit; first-wins ordering is only described in A-001.md:27. Also state what happens when a concurrent owner intent (for example `user-stop` in `test_capture_control_races`) was selected first: stopReason `user-stop` with failure `RTL_INSTALLATION_CHANGED`. Recommendation: state the ordering ("record the failure, then call `terminate_for`") and note that `result-invalid` here denotes "owner-invalidated run", not capture invalidity.

**C2R1-D-07 — Nit — Undefined code for "any exception before the child exists".** RE:92: "A refusal, a creation failure (`RTL_ARTIFACT_UNAVAILABLE`), or any exception before the child exists records that code". For a generic exception, for example `Popen` failing with `ENOENT`/`EACCES` on the apphost or a `chmod` error, "that code" is undefined. Precedence is also unspecified when a tuple mismatch and a directory-rule failure both apply (the wrong-HOME test relies on the tuple-mismatch code winning). Recommendation: map unclassified pre-launch exceptions to one admitted code (for example `RTL_ARTIFACT_UNAVAILABLE`) and state that tuple validation precedes directory checks.

**C2R1-D-08 — Nit — Removal condition considers only the direct child.** RE:96 removes `<child-env>` once "the harness knows the child is no longer running". In `run.py` the `finally` block SIGKILLs and reaps the child, then SIGKILLs orphans, but never re-checks `own_children()` for grandchildren reparented afterwards. Such a process can still write into `HOME`/`TMPDIR` during `rmtree`, causing a spurious `RTL_CLEANUP_FAILED` or an incomplete hash. Because of that `finally`, the "directory stays with `RTL_CLEANUP_UNKNOWN`" clause is effectively unreachable in the harness. Recommendation: condition hashing and removal on "direct child reaped and a re-checked orphan set empty", and state that the stay-clause applies only when `wait()` cannot complete.

**C2R1-D-09 — Nit — Provenance update wording can be read against rtl-source-identity.md.** A-001.md:40 says "successor revision = commit (1), per-file entries for the two changed files". rtl-source-identity.md §2 requires "Every `sourceRevision` equals `successorRevision` when nonnull". A literal reading updates `sourceRevision` on two entries only. Recommendation: say "every `files[].sourceRevision` becomes commit (1); the size/hash pins change for the two edited files".

**C2R1-D-10 — Nit — Vocabulary claims versus existing harness codes.** A-001.md:61 and RE:102 state that the reason-code vocabulary is unchanged, which holds for the codes A-001 adds. However, the harness that A-001 edits already records `RTL_INSPECTION_UNAVAILABLE` and `RTL_DIRECT_CHILD_OR_LISTENER`, which are not in RE:178. Recommendation: state that harness-observation `failure` strings form a harness-local superset that is not projected into `HardwareResult.reasonCodes`, or map them, so that reviewers do not read "closed vocabulary" as covering the harness record.

**C2R1-D-11 — Nit — "backups-for-export" is undefined, and the Studio exclusion has no owner.** RE:88 forbids placing `<child-env>` in "backups-for-export or portable exports". Design §9 requires that "the new collections/files must be included in backup/restore". Under unknown-release fencing, Studio retains `<child-env>` (an extracted 1.5 MB library, plus history containing absolute paths) with the CPU staging indefinitely. No task (STV-T007 owns backup/retention) or test enforces the exclusion. Recommendation: define the term, reconcile it with §9, and allocate an STV-T007 assertion.

**C2R1-D-12 — Nit — Test seams can forge the witness unseen.** The `environ_reader` hook (A-001.md:26) can return any bytes, including a perfect `matched` result, and the retained `childEnvironment` record does not show that a seam was used. Recommendation: add `"seams": true|false` to the record, or refuse the seams when `XVERSE_RTL_QUALIFICATION_CONTEXT` is qualifying.

**C2R1-D-13 — Nit — "launchDigest binds the tuple" is a record, not a check.** The alternatives at A-001.md:71 justify the absence of a permit field because "launchDigest binds the exact per-run tuple". Its preimage contains private absolute paths that are deleted with the staging, and RE:106 forbids comparing it with anything, so nobody can recompute or verify it later. The real binding is the pure function plus the STV-T004 tests. Recommendation: reword it as "launchDigest records…; enforcement is the source-bound pure function and STV-T004".

**C2R1-D-14 — Nit — Standard compliance: the amendment has no explicit risks section.** The amendment has alternatives and compatibility impact but no explicit Risks & Mitigations section. The residual risks (single-host/single-run measurement, unverified Studio library, accumulation of `<build-dir>/child-env/*` from interrupted harness runs, since the parent is never pruned) are scattered or missing. Recommendation: add a short risk list with mitigations or accepted-limit statements.

---

## Counts

- Blocker: 0
- Major: 5 (C2R1-D-01, C2R1-D-02, C2R1-D-03, C2R1-D-04, C2R1-D-05)
- Nit: 9 (C2R1-D-06 … C2R1-D-14)
