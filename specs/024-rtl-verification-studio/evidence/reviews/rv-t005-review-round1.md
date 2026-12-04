# RV-T005 implementation review, round 1 (independent, read-only)

- **Date:** 2026-11-28
- **Reviewer role:** independent implementation reviewer with no prior context. No repository file was modified; only this report was written.
- **Worktree / branch:** `${VSDX_ROOT}/worktrees/platform-024`, `feature/024-rtl-verification-studio`, HEAD `f351115f8`.
- **Under review:** code `136218553`, provenance `2467adcac`, evidence `85a8a051c`, amendment A-003 `f351115f8`; diff `fb5b95a3a..f351115f8 -- examples/ contracts/ egm/amendments/A-003.md` plus `evidence/rv-t005-m2-vcd-qualification/`. (The range also contains the records commit `e1eb2ca51`, which is not part of RV-T005.)
- **Normative text read:** `design_draft.md` §5 (trace row), §9, §11 RV-T005 row, §12 RV-AC16; `contracts/runtime-and-evidence.md` (A-001 closed environment l.71–102, M2 trace l.206–220, status/result tables); `contracts/verification-receipt.md` (§2, roster table, l.93–103); `contracts/build-receipt.md` l.114; `implementation-files.json`; `egm/amendments/A-001.md`, `A-003.md`; `evidence/reviews/a001-impl-review-round1.md`; `AGENTS.md`.
- **Upstream source checked:** pinned Verilator 5.032 `share/verilator/include/verilated_vcd_c.cpp` (`open`, `openNextImp`, `closePrev`, `close`, `flush`, `bufferFlush`, `finishLine`, destructor).
- **Executed (writes only under gitignored `build/` and the reviewer scratchpad):**
  1. `PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m pytest -q -p no:cacheprovider examples/rtl-cosim/m55-apb3/tests/` (directory form, as requested) → **4 failed, 52 passed** (see R5-04).
  2. Minimal reproduction: `test_direct_capture.py::DirectRecipeRegressionTests::test_child_environment_refuses_extra_entry`, `test_runner.py::RunnerTests::test_cancellation_kills_descendant_that_ignores_term`, `test_trace_bounds.py::TraceBoundsTests::test_repeated_close` in one process → `test_repeated_close` fails; the same without the first test → 2 passed.
  3. The evidence's own order (`test_runner.py test_package.py test_direct_capture.py test_trace_bounds.py`) → **56 passed, 0 skipped**, exit 0.
  4. Afterwards: `git status --porcelain --untracked-files=all` empty; `build/rtl-verification/child-env/` empty; no `trace*` file in `$RENODE_ROOT`; `nm -D` of the vcd `libVtop.so` shows exported `xverse_trace_probe` (T) and `xverse_trace_capability` (R).

## Findings

### R5-01 — Major — A-003's safety check "not inside the Renode runtime root" is implemented as "not equal to the process cwd"

- **Location:** `examples/rtl-cosim/m55-apb3/sim/renode_adapter.cpp:115–121` (check), `:81–89` (comment says "not the process cwd"); `contracts/runtime-and-evidence.md:208` and `egm/amendments/A-003.md` ("is not inside the Renode runtime root").
- **Evidence:**
  - The code compares only `st_dev/st_ino` of the opened directory with `stat(".")`. A user-owned subdirectory of the runtime root that holds regular `run.resc` and `capture.py` passes; so does any path whose intermediate components are symlinks into the runtime root (`O_NOFOLLOW` applies only to the last component).
  - The check's meaning depends on the measured Renode chdir. If a launcher or Renode version does not change the cwd to the runtime root, the comparison checks nothing about the runtime root (and instead refuses a correct launch whose cwd is the command directory).
  - The amendment that introduced this rule was written after the code and describes a stronger property than the code has.
  - Practical exploitability is low: the last argv element is set by a trusted launcher, the runtime root contains no such pair of files, and `qualify` re-verifies the runtime closure. This is a conformance defect in a safety rule that this change itself introduced, not a demonstrated escape.
- **Repair:** determine the runtime root independently of the cwd (for example the directory of `realpath(/proc/self/exe)`, and also the cwd at `Init()`), then walk the opened directory's ancestors with `openat(fd, "..")` up to `/`, refusing if any ancestor (or the directory itself) has the runtime root's `st_dev/st_ino`. Alternatively amend A-003 to state exactly what is checked and why it suffices. Add a probe/unit case with a command directory nested in a runtime-root-like directory.

### R5-02 — Major — Every normal reference run is partial (cycle-cap) and the waveform never covers the second snapshot; needs an owner decision before Studio M2 builds on it

- **Location:** design constant `design_draft.md` §5/§9 (`maxCycles: 110000`), `renode_adapter.cpp:43`, `run.py` `TRACE_MAX_CYCLES`; evidence `candidate-evidence-manifest.json` `traceFacts.normalRunCoverage`; build-receipt limitation text `run.py:2334–2341` (`VCD_LIMITATIONS`).
- **Evidence:**
  - All 17 native vcd runs that reached the close report `partial / cycle-cap`, `lastCycle 110000`, `lastObservedCycle 110061–110067`. No native run can produce `complete`.
  - Decoding the retained `poll-and-irq/trace.vcd.xz` (psel rising edges with paddr): the trace contains the firmware's IP accesses (cycles 2–84) and the **first** snapshot's IP reads (0x10/0x14/0x18 at cycles 100057/100060/100063), but none of the second snapshot's reads, which occur after cycle 110000. The waveform therefore stops during the second RunFor.
  - The implementation follows the reviewed constant and the "count every edge including reset and bus ticks" rule, so this is not a code defect. But §9 defines `complete` as "the entire requested trace interval was captured", and with this cap every Studio M2 run will carry `RTL_TRACE_PARTIAL` and a waveform that misses the second capture phase.
  - The build-receipt limitation text (`VCD_LIMITATIONS`) says the trace "was qualified natively" but does not disclose that a normal run is always partial; that fact is only in the evidence manifest and the commit message.
- **Repair:** present to the user and record a decision before STV-T007: either an amendment raising the cycle bound with a fixed margin (e.g. derived from the measured ≤110067 edges; at about 26 bytes/cycle the 8 MiB cap still holds) or explicit acceptance that normal runs are partial. In either case state the outcome in the vcd limitation text, and make the native tests assert the exact expected status (see R5-05).

### R5-03 — Major — The shipped trace-capable model exports an undeclared test entry point that bypasses the A-003 directory checks and the constant caps

- **Location:** `renode_adapter.cpp:592–657` (`xverse_trace_probe`, `visibility("default")`); `tests/test_trace_bounds.py:45–107`; no mention in `runtime-and-evidence.md`, `verification-receipt.md` or `A-003.md` (only the commit message and the evidence `limitations`).
- **Evidence:**
  - The probe is in the packaged, trust-bound `libVtop.so` (`nm -D`: `T xverse_trace_probe`).
  - It writes `trace.vcd(.tmp)` / `trace-status.json(.tmp)` into the **process cwd** (`open(".")`, `:613`) without the owner / `run.resc` / `capture.py` / runtime-root checks, and with caller-selected byte and cycle caps. Both contradict the contract text: "the adapter does not use the process working directory" (A-003) and limits as source constants.
  - Guards limit the risk: it refuses after `Init()` (`model != nullptr`, `:606`), so it cannot run inside a Renode process that loaded the model normally; it needs `XVERSE_TRACE_MODE=vcd` with valid tokens; Renode never resolves this symbol. Calling it requires code execution in the loading process, which already implies full control, so the attack surface is not materially widened. The concern is contract conformance and the principle (A-001) that product code carries no test hooks without a recorded decision.
  - The byte-cap, write-failure and below-header/dump cases of the trace roster are proven only through this entry point. The production cycle cap is also exercised natively, but the production 8 MiB cap is not.
- **Repair:** record the probe in an amendment (A-003 successor or A-004): its symbol, its guards, that the receipt's trace group depends on it, and that its directory and caps are test-only. Optionally harden it: refuse unless the cwd passes the same owner checks and is not the runtime root (R5-01 helper), and refuse when the process executable is the Renode apphost. Mention it in the vcd limitation text.

### R5-04 — Major — The four fixture test files fail when collected in default (directory) order: a test-isolation regression introduced by `test_trace_bounds.py`

- **Location:** `tests/test_runner.py:117–160` (`test_cancellation_kills_descendant_that_ignores_term`), `run.py:1283–1286` (`become_subreaper`), `run.py:1724` (`need(not own_children(), …)`); first native call in `tests/test_trace_bounds.py:261`, `:299`, `:310`, `:353`.
- **Evidence:**
  - `pytest … examples/rtl-cosim/m55-apb3/tests/` → 4 failed (`test_cancel_before_close`, `test_malformed_close_command`, `test_repeated_close`, `test_trace_disabled_equivalence`), all with `RunFailure: The harness already has child processes; cannot attribute descendants`.
  - Cause: alphabetical collection runs `test_direct_capture.py` first, whose `run_direct_case` makes the pytest process a child subreaper for the rest of the session. `test_runner.py`'s descendant test then leaves a SIGKILLed orphan; it is re-parented to pytest (not init, contrary to the test's comment "until the host init reaps it") and never reaped. Every later `run_direct_case` refuses. Reproduced with three tests (see Executed 2).
  - Before RV-T005 no native test ran after `test_runner.py` in directory order, so the suite passed; `test_trace_bounds.py` sorts last and exposes it. The evidence's "56 passed" used a different explicit order (runner first). `qualify` runs each file in its own interpreter, so the receipts are not affected.
- **Repair:** make the descendant test reap what it orphans (for example `os.waitpid(pid, 0)` when the pid is its own child after re-parenting, or run the leader under a non-subreaper helper), or have `run_direct_case` restore the previous subreaper state, or reap stale zombie children before its precondition. Re-run and retain the directory-order command as well.

### R5-05 — Nit — Native trace assertions accept outcomes that the qualified build never produces

- **Location:** `tests/test_direct_capture.py:193–194`; `tests/test_trace_bounds.py:303`, `:322`, `:357`.
- **Evidence:** they accept `status in ("complete", "partial")`; the three trace-bounds sites do not restrict `reason`, so a native `partial/io-error` or `partial/byte-cap` would pass. Every native run is deterministically `partial/cycle-cap`, `lastCycle "110000"` (R5-02). `observe_trace_outputs` does enforce `cycles == max_cycles` for `cycle-cap`, but not that the reason is `cycle-cap`.
- **Repair:** assert the exact expected `(status, reason, lastCycle)` (or derive it: `cycle-cap` iff `lastObservedCycle > TRACE_MAX_CYCLES`, otherwise `complete`).

### R5-06 — Nit — Session lifetime and `Init()` re-entry are not guarded

- **Location:** `renode_adapter.cpp:478`, `:572–581`.
- **Evidence:** the global `session` is never cleared when the static `native_session` is destroyed at exit, so an evaluation from another thread during static destruction would use a destroyed object (the same pattern already exists for `model`/`agent`). A second `Init()` call would re-run `session->start()` on an already-open writer: `VerilatedVcd::open` returns early, the staged header is empty, the trace is marked `missing-signals`, and the directory fd from `open_command_directory()` leaks. Neither happens in the measured runs.
- **Repair:** clear `session` in `~Session`; make `start()` idempotent, or call it only once.

### R5-07 — Nit — A1I-05 and A1I-06 repairs are in code only; the contract text still says otherwise

- **Location:** `contracts/runtime-and-evidence.md:100` ("When nothing was launched, … `sharedTmpEscape` null"; "Reaching either limit … sets `tmpTruncated`").
- **Evidence:** the code now records `sharedTmpEscape: null` with `RTL_INSPECTION_UNAVAILABLE` **after** a launch (`run.py:1528–1541`, `:1995–2001`), and treats exactly 64 entries / exactly 32 MiB as not truncated (`test_child_tmp_walk_limits`). The evidence manifest acknowledges "Contract text not edited". The authoritative contract and the qualified code disagree, which is the same pattern as A1I-01.
- **Repair:** docs-only contract edit for both points, presented with the candidate.

### R5-08 — Nit — Task attribution of RV-T004-allowlisted tests

- **Location:** `implementation-files.json` (`tests/test_direct_capture.py`, `tests/test_package.py`: tasks `["RV-T004"]`); commit `136218553`.
- **Evidence and judgment:** RV-T005 edited both files, for trace-mode awareness, the trace-capability refusals and the RV-T004 A1I repairs. No path outside the 84-path allowlist was touched. The amendment policy governs additional paths, not cross-task edits. `verification-receipt.md:99/103` places the "trace upgrade" refusal and the trace-mode receipt logic in exactly these files, and A-003 records the cross-task edit. **Acceptable.** Two small points: the commit message says "attribution is per file", but it does not split the A1I (RV-T004) hunks from the RV-T005 hunks within `test_direct_capture.py`; and `implementation-files.json` task lists remain stale.
- **Repair:** record the cross-task edit in the RV-T005 task/traceability record, naming the RV-T004-owned hunks (A1I repairs).

### R5-09 — Nit — A-003 was recorded after implementation and only author-accepted; evidence still calls the deviation unrecorded

- **Location:** `egm/amendments/A-003.md`; `evidence/rv-t005-m2-vcd-qualification/candidate-evidence-manifest.json` `deviation.id`/`status` and `limitations[1]` ("needs a recorded amendment").
- **Evidence:** AGENTS.md requires decisions to be recorded before implementation and the user's explicit acceptance. A-003 is an author decision under the autonomy instruction. The retained manifest (correctly left unedited) now disagrees with `f351115f8`.
- **Repair:** present A-003 (with R5-01/R5-03) to the user explicitly at candidate acceptance; note in an evidence addendum that RV-T005-D1 is recorded by A-003.

### R5-10 — Nit — Command-directory path grammar silently disables tracing for common host paths

- **Location:** `renode_adapter.cpp:64–73` (`portable_path`).
- **Evidence:** only `[A-Za-z0-9_./-]` is admitted. A Studio data root or harness build directory containing a space, `+`, `@`, `~` or non-ASCII yields `unavailable/missing-status`, with no diagnostic. This is fail-closed, but A-003 does not state this restriction and Studio cannot predict it.
- **Repair:** state the grammar in A-003/the contract, and have Studio preflight refuse or warn for a vcd run whose staging path violates it.

### R5-11 — Nit — In vcd mode without a session, the close write ticks the RTL

- **Location:** `renode_adapter.cpp:502` (`session != nullptr` guard), `:572–581`; `design_draft.md` §9 ("Only when trace mode is vcd and all three values match does it … return without ticking RTL").
- **Evidence:** when `XVERSE_TRACE_MODE=vcd` but the command directory is refused (or tokens are invalid), the fixed script still writes the magic value, and it is forwarded to `APB3::write` as an ordinary reserved write (RTL ticks; there is no HAL effect because it occurs after the second snapshot). The comment at `:576–577` shows this is intentional, but it deviates from the §9 wording.
- **Repair:** record this behavior in A-003, or intercept the exact pair whenever the mode is vcd.

### R5-12 — Nit — RV-T005 state is not yet recorded

- **Location:** `tasks.md:77` (RV-T005 still PLANNED), `validation.md`, `traceability.json`, `review.md`.
- **Evidence:** the records commit for M0/M1 precedes RV-T005. No RV-T005 entry, qualification IDs or limitation set appears in the records. This is presumably deliberate until review; listed so it is not lost.
- **Repair:** record after repairs (status, both qualification IDs, the A-003 decision, R5-02 outcome).

## Verified (no finding)

- **Byte cap before write:** `BoundedVcdFile::write` stages at most `capacity − committed − staged` bytes. An over-size write discards the whole staged transaction, latches `byte-cap` and returns the full length. This matches the pinned `bufferFlush` loop (returning 0 would spin, negative is fatal). Bytes reach disk only in `commit()`, which is called once per header/dump transaction after `VerilatedVcd::flush`. Intermediate `bufferFlush` calls from `finishLine` only stage. Staging never exceeds the cap. Probe evidence: caps 0/1/header−1 → 0 bytes; header..first-dump−1 → header only; `ends[k]−1` → exact prefix ending at `ends[k−1]`; full size → identical complete waveform.
- **Truncation semantics:** a retained file is always a byte prefix of the uncapped waveform at a transaction boundary. `lastCycle` is the last committed cycle (`null` with no committed dump). `status` is `unavailable` without a dump, `partial` with a reason, otherwise `complete`. An io-error mid-transaction `ftruncate`s to the last commit (RLIMIT_FSIZE probe). The harness independently rechecks the header, the 20 leaves under `TOP`/`TOP.top` only, timescale, contiguous 500 ns stamps from 0, `lastCycle` vs last stamp, the cycle-cap end, and size vs status.
- **Cycle cap:** after committing transition `2·maxCycles` (falling edge of cycle 110000), the next evaluation stops with `cycle-cap`. `cycle-cap-exact` is complete and `cycle-cap-minus-one` ends at the falling edge of `total−1`. Natively every run ends at exactly cycle 110000.
- **Status atomicity:** status JSON is written to `trace-status.json.tmp` (`O_EXCL|O_NOFOLLOW`, 0600, via the directory fd) only after the stream closes. Then `renameat2(RENAME_NOREPLACE)` publishes the waveform and then the status. A failure at any step leaves no final status, so the trace is unavailable. Unfinalized `.tmp` bytes are never read (cancel-before-close natively: only `trace.vcd.tmp`, classified `missing-status`). The status key set and values match the contract and are bound to `runId`/`captureNonce`.
- **Sideband:** the exact `(width 4, offset 0xfc, 0x58565443)` is intercepted before `check_access`/`APB3::write` and calls the idempotent `close()` with no tick (1/2/3 closes give identical observed cycles, status and waveform bytes). Wrong width/range/alignment is refused (4). A wrong value or address is forwarded (+3 cycles each). A read at 0xfc stays 0. The status is not published before the close. The trace-off script never writes the sideband.
- **Trace-off unchanged:** the `none` recipe compiles no trace code (`#if VM_TRACE`). Its only change is the `xverse-trace-capability:none` marker. A vcd build in mode `none` creates no file. The native none vs vcd seven-word captures are identical and equal the oracle. The none qualification passes the six M0 groups and 23/23 direct regression cases.
- **A-003 derivation (apart from R5-01):** only the last `/proc/self/cmdline` element is used, bounded to 64 KiB. It must be absolute, portable, without `//`, `/./` or `/../`, and end in `/run.resc`. The directory is opened `O_DIRECTORY|O_NOFOLLOW|O_CLOEXEC`, must be owned by the euid, and must hold regular (`AT_SYMLINK_NOFOLLOW`) `run.resc` and `capture.py`. All writes go through that fd with `O_EXCL|O_NOFOLLOW`, and renames do not replace. No trace file appeared in `$RENODE_ROOT` (the tests assert this, and so did my own runs).
- **Closed environment, vcd:** six names in ASCII order. `XVERSE_TRACE_RUN_ID`/`XVERSE_TRACE_NONCE` equal the run's `runId`/`captureNonce`, with grammar checked in the builder, the validator and the adapter. Retained `childEnvironment` names/perRun match the contract, and the witness matched in all live vcd runs. The none mode table is unchanged.
- **Receipt/package/trust:** `check_order` gives six groups for none and seven ending in `trace` for vcd. Every receipt input `traceCapability` must match the capability measured from the actual model bytes (exactly one marker). Trace upgrade and downgrade, a missing/short/skipped trace group and an unknown capability are refused. Trust candidate and build receipt carry the measured capability. Retained receipts: none `sha256:49bad283…`, vcd `sha256:e09cd9f3…` (vcd checks end with `trace`). File digests equal the manifest.
- **A1I repairs:** A1I-02 (flag set before checks, test), A1I-03 (`launch = started/1e9` from the pre-`Popen` monotonic sample, owner-aware wait, test), A1I-04 (retained message `child environment unreadable: EACCES`, no pid), A1I-05 (code and test; contract see R5-07), A1I-06 (lazy `scandir`, bounded; contract see R5-07), A1I-07 (validator order, typed builder, test), A1I-09 (assertions present), A1I-10 (helper with equal/newer/older/absent/unreadable cases). All correct.
- **Provenance:** `2467adcac` changes only `reference-provenance.json`. 27 entries equal the tracked fixture subtree at `136218553` (excluding the provenance file itself). Sizes/SHA-256 match and every `sourceRevision`/`successorRevision` is `136218553`. Examples are unchanged between `2467adcac` and HEAD.
- **Evidence completeness and sanitization:** all 428 `retention-manifest.json` entries exist with matching retained size/hash. Only the two manifests are unlisted. 246 omissions carry original hashes and reasons. The single xz VCD decompresses to the recorded original digest `270dbe55…`. All ten command logs match. No `/media/`, `/home/`, user name, volume UUID or `/proc/<pid>` string appears. The candidate manifest has argv, roles, tools, exits, identities, per-run trace facts and throughput (+~31 % RunFor wall time, explicitly not a performance claim).
- **No M0/A-001 regression observed** (beyond the test-order issue R5-04): the ordered four-file run gives 56 passed with 0 skipped. Roster and regression lists are unchanged except the six added regression names (23).

## Counts

- Blocker: 0
- Major: 4 (R5-01, R5-02, R5-03, R5-04)
- Nit: 8 (R5-05 … R5-12)
