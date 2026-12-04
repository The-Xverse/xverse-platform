# A-001 implementation review, round 1 (independent, read-only)

- **Date:** 2026-11-28
- **Reviewer role:** independent implementation reviewer with no prior context. No repository file was modified.
- **Worktree:** `${VSDX_ROOT}/worktrees/platform-024`, branch `feature/024-rtl-verification-studio`, HEAD `545044f28`.
- **Change under review:** code `db3dd8486` (run.py, tests/test_direct_capture.py), provenance `0f7a50b3b` (reference-provenance.json only), evidence `7a1491339` (evidence files only), errata `545044f28` (A-001.md E-1/E-2, review status.md). Note: `545044f28` is a child of `7a1491339`, so the requested range `git diff 545044f28 7a1491339 -- examples/ specs/.../evidence/` is empty. The review therefore used the three commits directly, and checked `git diff db3dd8486 HEAD -- examples/` (only reference-provenance.json differs).
- **Normative text read:** `specs/024-rtl-verification-studio/egm/amendments/A-001.md` (successor 10 plus errata E-1/E-2); `contracts/runtime-and-evidence.md` l.33 (tool-closure "Limit (amendment A-001)") and l.71–102 ("Closed child environment (amendment A-001)"), l.208; `contracts/verification-receipt.md` (l.69, 77, 83, 103); `contracts/rtl-source-identity.md` §2; `design_draft.md` §7 and §12; `AGENTS.md`; and the confirmation-round reports (`egm/amendments/A-001-review/confirmation-round/*.md`) for the Nits that the post-implementation review must check.
- **Code read:** `examples/rtl-cosim/m55-apb3/run.py` (l.399–450 constants, l.1182–1325 inspection/owner/result, l.1326–1472 A-001 helpers, l.1474–1767 `run_direct_case`, l.1839–1850 `check_unittest_result`, l.2355–2400 qualify checks); `examples/rtl-cosim/m55-apb3/tests/test_direct_capture.py` (whole file).
- **Evidence read:** `specs/024-rtl-verification-studio/evidence/rv-t004-m0-final-qualification/` (candidate-evidence-manifest.json, retention-manifest.json, both top-level harness observations, receipts, command logs, and `qualification/direct/env-*` outputs); `rv-t004-m0-native-qualification/SUPERSEDED.md` and that directory's verification receipt.
- **Executed (read-only for the tracked tree):** after sourcing `env.sh`, `PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m pytest -q -rs -p no:cacheprovider` on test_runner.py, test_package.py and test_direct_capture.py → **42 passed, 0 skipped, exit 0** (75.4 s). The log was written outside the worktree. `git status --porcelain --untracked-files=all` was empty afterwards, and `build/rtl-verification/child-env/` was empty. Two small probes also ran: `/proc/self/stat` fields 50/51 (indices 47/48) span exactly `len(/proc/self/environ)` = 5644 bytes, and Linux clock id 5 has 1 ms resolution and agrees with `time_ns()` to within 20 ms.

## Findings

### A1I-01 — Major — The errata E-1/E-2 change the behaviour, but the contract that is the "single authority" was not updated, and only the author accepted them

- **Location:** `specs/024-rtl-verification-studio/contracts/runtime-and-evidence.md:94` and `:96`. `egm/amendments/A-001.md:115–118`. `evidence/rv-t004-m0-final-qualification/candidate-evidence-manifest.json:36`.
- **Evidence:**
  - Contract l.72: "This subsection is the single authority for the environment of the direct Renode apphost child".
  - Contract l.94: "immediately after a successful `Popen`, the harness reads `/proc/<pid>/environ` once".
  - Contract l.96: "`launch_coarse_ns = time.clock_gettime_ns(time.CLOCK_REALTIME_COARSE)`". That attribute does not exist on CPython 3.13, which is the erratum's own premise.
  - Code `run.py:1628` calls `wait_for_exec_environment(process.pid, process)` (a wait of up to 1 s) before the read. `run.py:420` has `CLOCK_REALTIME_COARSE = getattr(time, "CLOCK_REALTIME_COARSE", 5)`.
  - The errata live only in A-001.md, which says: "accepted by the author under the user's 2026-11-28 instruction to proceed autonomously, and subject to the post-implementation review".
  - The retained evidence manifest still says "Needs an A-001 erratum".
  - A reader of the authoritative contract therefore finds the qualified code non-conforming. The contract, A-001 and evidence no longer agree, which breaks the bidirectional traceability that AGENTS.md requires. E-2 also changes normative witness timing that the user accepted in successor 10, yet the user has not accepted that change.
- **Technical assessment of E-1/E-2 (sound):**
  - `Popen` returns when the CLOEXEC error pipe closes in `begin_new_exec`. That happens after `exec_mmap` and before `create_elf_tables` sets `env_start`/`env_end`, so a zero read of a live child in that window is real.
  - The wait never decides the witness. It ends on exit (`poll()`), on any `/proc/<pid>/stat` read error, or after 1 s. The single read and the `poll()` classification follow it unchanged.
  - The field indices are correct (verified by the probe above).
  - Clock id 5 is `CLOCK_REALTIME_COARSE` on Linux.
- **Recommended repair:**
  - Carry E-1 and E-2 into `runtime-and-evidence.md` "Harness witness" and "Harness cleanup" in a docs-only successor. Name the bounded wait, its 1 s bound, its exit conditions and the clock id fallback.
  - Present the errata to the user explicitly together with the candidate at acceptance.
  - In the next evidence addendum, note that the manifest's "Needs an A-001 erratum" is resolved by `545044f28`. Do not edit the retained manifest.

### A1I-02 — Nit — A `<child-env>` directory that this call created is not removed if the check right after `mkdir` fails

- **Location:** `run.py:1525–1526`, with `_make_private_directory` at `run.py:~1368`.
- **Evidence:**
  - Contract: "`<child-env>` is removed if this call created it".
  - Code: `_make_private_directory(child_env)` runs `os.mkdir`, then `os.chmod`, then `need(_private_directory_ok(...))`. Only after that does `created_child_env = True` run.
  - If `chmod` raises or the post-check fails, the directory was created by this call but `created_child_env` stays False, so the refusal path leaves it behind. A later run with the same runId then hits the pre-existing refusal.
- **Recommended repair:** Set `created_child_env = True` immediately after a successful `os.mkdir(child_env, 0o700)`. For example, split `_make_private_directory` into create and check, or set the flag in a `try` around the check.

### A1I-03 — Nit — The witness wait sits outside the startup budget, and owner intents are not checked during it

- **Location:** `run.py:1628` (wait and read) and `run.py:1644` (`launch = time.monotonic()`).
- **Evidence:**
  - Design §7: "The shared10 second startup budget includes preparation and child acquisition".
  - The startup deadline `launch + startup_seconds` is now taken after the E-2 wait and the witness read, so the effective startup deadline can be up to about 1 s later than before A-001.
  - `wait_for_exec_environment` does not look at `owner.reason`, so a user stop selected in that window is acted on only after the wait.
  - In practice the wait ends within milliseconds. The bound is 1 s, which still fits the 5 s cleanup budget, so this is not a correctness failure.
- **Recommended repair:** Take `launch = time.monotonic()` before the witness, or document the exclusion in the E-2 contract text. Optionally return from the wait when `owner.reason is not None`.

### A1I-04 — Nit — The witness read-error path also writes a per-run `/proc/<pid>/environ` string to `inspectionErrors`, and that string is now in committed evidence

- **Location:** `run.py:1635`. `evidence/rv-t004-m0-final-qualification/qualification/direct/env-witness-unreadable/harness-observations.json`.
- **Evidence:**
  - Contract: a read error "records failure `RTL_INSPECTION_UNAVAILABLE` ... with witness `unread`".
  - Code also appends `f"Cannot read the child environment: {read_error}"`. The retained file contains `"Cannot read the child environment: [Errno 13] Permission denied: '/proc/1477997/environ'"`.
  - This is consistent with the existing `inspection_errors` convention, which already embeds pids. It is also outside the `childEnvironment` record, whose rule is "No absolute path, file name or per-run value is retained". It is still an unspecified side effect: it also sets `clean=False`, and it carries a per-run value next to the record.
- **Recommended repair:** Use a fixed, pid-free message such as `"child environment unreadable: <errno name>"`, or state in the contract that the existing `inspectionErrors` convention applies.

### A1I-05 — Nit — Only `FileNotFoundError` is caught in the shared-`/tmp` escape check; any other `OSError` skips removal and the observations file

- **Location:** `run.py:1755–1759`.
- **Evidence:**
  - Code: `try: escaped = os.lstat(escape).st_ctime_ns >= launch_coarse_ns` / `except FileNotFoundError: escaped = False`.
  - Any other `OSError` (for example `EACCES` on an unusual `/tmp`) propagates out of the `finally`. Then `<child-env>` is not removed and `harness-observations.json` is not written, and the exception replaces the returned result.
  - The contract text keeps `<child-env>` in place only when "the existing `finally` raises before reaping". Here the failure comes after reaping, where the contract expects removal and the record.
- **Recommended repair:** Catch `OSError` and record `sharedTmpEscape: null` with failure `RTL_INSPECTION_UNAVAILABLE` (or `RTL_INSTALLATION_CHANGED`). Then continue to removal and the observations write. Record the choice in the contract.

### A1I-06 — Nit — The walk's limit semantics and the size of each directory listing are not bounded as the text implies

- **Location:** `run.py:1394–1405` (`observe_child_tmp`).
- **Evidence:**
  - Contract: "Every visited entry counts toward a limit of 64 entries, and file bytes count toward 32 MiB ... Reaching either limit or any read error stops the walk and sets `tmpTruncated` to true."
  - Code: `if visited >= TMP_WALK_ENTRY_LIMIT: truncated` is evaluated only when a 65th entry is met, and `if total + info.st_size > TMP_WALK_BYTE_LIMIT` triggers only when the limit would be exceeded. So exactly 64 entries, or exactly 32 MiB, gives `tmpTruncated: false`. That is a defensible reading of "limit", but not of "reaching".
  - `sorted(os.scandir(directory), ...)` reads every entry of a directory into memory before the entry limit applies, so the work per directory is unbounded.
  - Impact is low because the directory is private, mode 0700, and only read after reaping. The confirmation-round CF-I-10 already flagged the entry-count ambiguity.
- **Recommended repair:** Clarify in the contract that the limit is "at most 64 entries / at most 32 MiB; exceeding sets truncated". Iterate `os.scandir` lazily, stopping after `limit - visited + 1` entries per directory. Sorting is not needed, because the output is sorted afterwards.

### A1I-07 — Nit — In some cases the builder inside the validator can raise before the tuple comparison; the `vcd` builder accepts `None`

- **Location:** `run.py:1331–1338` and `run.py:1359`.
- **Evidence:**
  - Contract: the validator "first requires valid run ID/nonce grammar in `vcd` and then `environment == expected` ... only after that does it check" the directory rules.
  - `closed_child_environment` raises `RTL_ARTIFACT_UNAVAILABLE` for a non-absolute `child_env` (l.1332). The validator calls it at l.1359, so that directory-type failure comes before the equality check.
  - Called directly in `vcd` with `run_id=None`, the builder returns `None` values, which breaks its `dict[str, str]` contract.
  - Neither case is reachable in M0: `child_env` is resolved and the mode is `none`. RV-T005 will inherit the code.
- **Recommended repair:** In the validator, do the absolute-path check after equality, or code it as a tuple mismatch. In the builder, require `str` run ID and nonce for `vcd`.

### A1I-08 — Nit — Three statements in the evidence manifest are inaccurate

- **Location:** `evidence/rv-t004-m0-final-qualification/candidate-evidence-manifest.json:199`, `:230`, `:348`.
- **Evidence:**
  - `reviewFindings.source` says `"evidence/reviews/m0-review-round1.md (outside this repository's committed tree)"`. But A-001 retains it at `xverse-platform:specs/024-rtl-verification-studio/evidence/reviews/m0-review-round1.md`, and that file is committed (`c3ff187c1`).
  - The pytest argv is `"${REPO}/.venv/bin/python"`, while the note says the recorded argv "is exactly the A-001 text", and A-001 step 3 reads `.venv/bin/python`. Either the run used an absolute interpreter path, so the argv differs from the text, or the transformation was applied to a relative token.
  - `amendment.implementationNotes[1]` says the erratum is still needed. See A1I-01.
  - None of these affects pass/fail.
- **Recommended repair:** Correct these three statements in an evidence addendum and leave the retained files unedited. State which argv[0] was actually executed.

### A1I-09 — Nit — Two refusal tests do not show which rule produced the refusal

- **Location:** `tests/test_direct_capture.py:493–514` and `:536–550`.
- **Evidence:**
  - The five tuple tests assert `RTL_INSTALLATION_CHANGED`. In M0 only the validator can produce that before launch, so they are not vacuous: if the override were ignored, the run would launch and `failure` would be None.
  - `test_child_environment_refuses_preexisting_child_env` asserts only `RTL_ARTIFACT_UNAVAILABLE`. That code is shared by the parent rule, the `mkdir` `FileExistsError`, the directory checks and a `Popen` `OSError`. The test's `child_env_paths` call does run `ensure_child_env_parent` first, which resolves CF-I-12's parent-mode ambiguity. But the test still does not show that the refusal was the exclusive-create rule.
  - It also does not assert that `harness-observations.json` is absent. The tuple tests do assert this.
- **Recommended repair:**
  - Assert `"FileExistsError" in result.refusal_detail` in the pre-existing test.
  - Assert `"differs from the A-001 table" in result.refusal_detail` in `refuse_with`.
  - Add the `harness-observations.json` absence check to the pre-existing test.

### A1I-10 — Nit — The escape check's E-1 comparison is tested only in the positive direction

- **Location:** `tests/test_direct_capture.py:575–596`; `run.py:1755–1762`.
- **Evidence:**
  - `test_child_environment_shared_tmp_escape_detected` plants a fresh directory, which proves only the `true` branch.
  - Nothing shows that an older `/tmp/renode-<pid>` (ctime before `launch_coarse_ns`) is not flagged. This case is realistic. The host currently has a stale `/tmp/renode-1431785` (ctime 08:46Z, before the code commit), consistent with the standalone Robot recipe's shared-`/tmp` extraction (E3 persistence). A pid collision with such a directory must not fail qualification.
  - The native test cannot set ctime into the past.
- **Recommended repair:** Add a software-boundary unit test, outside both rosters or as a documented supplementary case, that factors the comparison into a helper and checks equality, older and newer ctime. Alternatively, record that this branch is unverified.

## Verified (no finding)

- **Builder:**
  - `DIRECT_ENVIRONMENT`, its comment and the `{**os.environ, ...}` merge are removed. The only remaining `os.environ` uses are unrelated (git l.676, test plumbing).
  - `closed_child_environment` returns exactly 4 entries (`none`) or 6 (`vcd`) in ASCII name order.
  - `CHILD_ENVIRONMENT_NAMES`/`PER_RUN` match the contract lists.
- **Validator:**
  - `verify_closed_child_environment` checks `vcd` grammar first. The run ID regex is equivalent to the existing capture runId grammar (`[A-Za-z0-9][A-Za-z0-9._-]*`, ≤128), and the nonce uses `NONCE`.
  - Then it requires dict equality, then the directory rules, including `<child-env>` membership `["home","tmp"]`, `lstat`, owner, mode 0700 and emptiness. This addresses CF-D-06.
  - The coded prefixes are correct.
- **Directory creation:** `<child-env>` and its parent use `os.mkdir(p, 0o700)` and `os.chmod`, are exclusive, and the parent is checked when present and never removed.
- **Seams:** both are keyword-only. `environment_override` receives `dict(environment)`, and its return value is what gets validated and launched. `environ_reader(pid) -> bytes` defaults to reading the file. `qualify` does not pass either.
- **Pre-launch refusal path:**
  - A catch-all covers parent creation through `Popen`. A coded `RunFailure` keeps its code; anything else records `RTL_ARTIFACT_UNAVAILABLE`.
  - The witness is `unread`, only what this call created is removed (subject to A1I-02), no `harness-observations.json` is written, and `log` is closed by the inner `finally`. This addresses CF-D-12 and CF-I-11.
  - `launch_coarse_ns` is sampled immediately before `Popen`.
- **Witness:**
  - It runs inside the existing `try`/`finally`: one read, then `poll()`.
  - An exit or a zero-byte read gives `unread` with no failure. A read error while the child is alive gives `RTL_INSPECTION_UNAVAILABLE` and `unread`.
  - Parsing splits on NUL with the trailing empty element dropped, splits each entry at the first `=`, treats a missing `=` or a duplicate as a mismatch, and decodes with surrogateescape, so decoding cannot raise (CF-D-05).
  - The result is `matched` or `mismatched` plus `RTL_INSTALLATION_CHANGED`.
  - Termination goes through `terminate_for("result-invalid")`, which selects only when no owner intent exists and keeps an earlier intent and its reason.
  - `DirectCaseResult.fail` keeps the first code, so `RTL_RESULT_INVALID` from `INTENT_FAILURES` never overwrites the witness code.
- **E-2 wait:** bounded to 1 s, ends on exit or on a `/proc/<pid>/stat` error, uses field indices 47/48 after the last `)`, and never decides the witness.
- **Cleanup order:** it runs after the unconditional `process.wait()` and the orphan inspection, then the TMPDIR record, then the escape check against `launch_coarse_ns`, then `shutil.rmtree` (fd-based and symlink-safe; failure records `RTL_CLEANUP_FAILED`), then the observations write. A raise before reaping leaves `<child-env>` (existing behaviour).
- **Record:**
  - Key `childEnvironment` replaces `environmentAdditions`, which no longer appears in code, tests or other readers.
  - The record has exactly the contract keys. `tmpFiles` holds `{sizeBytes, sha256}` with unprefixed hex, sorted by sha256 then size, and contains no names, paths or per-run values.
  - `extractedLibraryMatchesMeasured` follows the true/false/null rules, and a refused launch gets the default record.
  - Both native cases record `extractedLibraryMatchesMeasured: true`, `sharedTmpEscape: false` and `witness: matched`, which disposes of CF-D-08.
- **Limitation text:** matches A-001 item 4 verbatim.
- **Rosters:** `DIRECT_REGRESSION_CASES` has 17 names, set-equal to the 17 `test_*` methods of `DirectRecipeRegressionTests`, checked order-insensitively by `check_unittest_result`. `REQUIRED_CASE_IDS["direct-capture"]` is unchanged (7). The receipt `caseIds` are identical to the superseded receipt's (build 2, rtl 6, runner 10, robot 2, direct-capture 7, package-validator 8).
- **Roster tests:** the positive and negative tests both go through `assert_normal_case`, which asserts `witness == "matched"`, the four names, and that `<build-dir>/child-env/<runId>` is absent (via `lexists`).
- **The nine regression tests are not vacuous:**
  - Each tuple refusal would fail if the override were ignored (the child would launch).
  - The witness tests fail unless the child was alive at the read.
  - The escape test fails unless the planted directory is detected after a normal completion.
  - All the required assertions from A-001 are present. In the retained evidence, mismatch and unreadable runs end with `result-invalid`/`released`, and the shared-`/tmp` run ends with `completed`/`released`/`sharedTmpEscape: true`.
- **Provenance and commit discipline:**
  - `0f7a50b3b` changes only reference-provenance.json. `successorRevision` and every `sourceRevision` equal `db3dd8486`.
  - The inventory equals the git-tracked fixture subtree at `db3dd8486`, excluding the provenance file (26 entries), and all sizes and SHA-256 values match the bytes at `db3dd8486`. The root shape is unchanged.
  - `db3dd8486` touches only the two allowlisted files, and `7a1491339` touches only files under `specs/024-rtl-verification-studio/evidence/`.
- **§12 manifest:**
  - Present: repository SHAs, `dirtyDiffDigest` null, requirement/task/acceptance IDs, argv, working-directory role, the environment-file identity, tool versions and executable hashes, timestamps, timeout/cancel flags, exit codes, original and retained stdout/stderr digests (all six command logs re-hashed and matching), artifact and bundle-member hashes, native run IDs, review-finding dispositions, and the documented host-prefix transformation.
  - All 160 entries in `retention-manifest.json` exist, and their retained size/SHA-256 match on disk. Unsanitized entries have original equal to retained, and sanitized entries differ. Only the two manifests and the six command logs (recorded in the candidate manifest) are unlisted.
  - No host-private absolute path (`/media/…`, `/home/…`, volume UUID, user name) is present. The only remaining absolute paths are standard system tool paths (`/usr/bin/...`) in the CMake configure log and the `/proc/<pid>` string noted in A1I-04.
- **SUPERSEDED.md:** names qualification `20261127T094002Z-41428dfa` of `d05ef0fc2`, committed in `a372ae839`. All three were verified against the retained receipt and the commit.
- **No regression of earlier M0 behaviour seen:** the existing 8 regression tests and 7 roster tests pass, and the standalone Robot recipe is unchanged. Independent run: 42/42 passed, none skipped.

## Counts

- Blocker: 0
- Major: 1 (A1I-01)
- Nit: 9 (A1I-02 … A1I-10)
