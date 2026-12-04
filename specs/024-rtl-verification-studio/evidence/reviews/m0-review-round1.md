# M0 independent read-only review — round 1

- Feature: platform 024 `rtl-verification-studio`, milestone M0 (RV-T002, RV-T003, RV-T004)
- Worktree: `worktrees/platform-024`, branch `feature/024-rtl-verification-studio`
- Reviewed range: `abb80e583..a372ae839` (HEAD `a372ae839ed5880ecbb2444450641f2f8dbdc248`)
- Commits: 395792dee, 02d2eb8aa (RV-T002); ba3439a7f (RV-T003); 108d0d39e, 8d9ba3273, c851655b9, d05ef0fc2, a372ae839 (RV-T004)
- Qualified candidate named by the retained evidence: `d05ef0fc2e517c77d503fe9d5300c0285ef83679`, source origin `c851655b94b1c6220e91d27a84c50c7e44a5f6da`, qualificationId `20261127T094002Z-41428dfa`
- Reviewer mode: read-only. The only file written is this report. Commands that ran: git inspection; JSON-schema and canonical-byte checks; my own scripts applying the contract example and refusal fixtures to `run.py` functions (imported with bytecode writing disabled); and `pytest -p no:cacheprovider` on the four new or ported test files. Results: 93 passed and 4 native cases skipped with `RENODE_ROOT` set; 71 passed and 1 skipped without it. `git status` was clean before and after. I did not run Renode or any native case.

## Files read

Normative: `AGENTS.md`; `specs/024-rtl-verification-studio/design_draft.md` §2, §5–§8, §11, §12; `implementation-files.json`; `tasks.md` (status lines); `contracts/verification-receipt.md` and `.schema.json` and `-examples.json`; `contracts/build-receipt.md` and `.schema.json` and `-examples.json`; `contracts/qualification-identities.md` and `qualification-identity-examples.json`; `contracts/rtl-source-identity.md`; `contracts/runtime-and-evidence.md` (§Package receipt, §Ready/capture protocol, §Generated script identity, §M2 trace configuration); `contracts/capture.schema.json`; `contracts/trust-record.md`; `contracts/reference-xdl.md` and `reference-xdl/*.template.json`; `contracts/rtl-profile.schema.json`; `contracts/installation-identity.md` (environment rows).

Implementation: `examples/rtl-cosim/m55-apb3/run.py` (all of it), `capture/capture.py.in`, `capture/run.resc.in`, `capture/platform-no-irq.repl`, `reference-provenance.json`, `README.md`, `CMakeLists.txt` (test and flag lines), `tests/test_package.py`, `tests/test_direct_capture.py`, `tests/test_runner.py` (diff), `xdl/*.xdl.yaml`; `xdl/profiles/rtl-verification-v1.schema.json` and its README (scan only); `tests/test_rtl_verification_profile.py`; `specs/024-rtl-verification-studio/evidence/rv-t004-m0-native-qualification/*` (all six files).

Out-of-repo context, read-only and cited only where it matters: `worktrees/platform-rvt004/build/rtl-verification/evidence/20261127T094002Z-41428dfa/` (the original qualification directory); `worktrees/platform-024/build/rtl-verification/` (a separate later qualification, `20261127T094550Z-d28b30ac`); `artifacts/m0-reference-20261127T094550Z-d28b30ac/`; `env.sh`.

## Findings

### M0-R1-01 — Major — `run.py`:402-407 and :1226-1227: the direct-harness environment does not conform to the contract, and the claim made for it is not supported

Evidence:
- Code: `DIRECT_ENVIRONMENT = {"DOTNET_EnableDiagnostics": "0"}`, then `subprocess.Popen(argv, ..., env={**os.environ, **DIRECT_ENVIRONMENT}, ...)`.
- runtime-and-evidence.md:175 is the clause the author relies on. It sits in the **M2 trace** section and says: "No trace settings are taken from arbitrary environment inheritance. The enrolled fixed command environment contains exactly these provider-owned additions: `XVERSE_TRACE_MODE`, `XVERSE_TRACE_RUN_ID`, `XVERSE_TRACE_NONCE` … other process environment entries come only from the enrolled fixed installation."
- design_draft.md:205 ("Fixed command shape") fixes argv only. installation-identity.md:82/91 explicitly exclude "generated environment" from the stable identity.
- verification-receipt.md:27 says: "The native direct test harness supplies the fixed `XVERSE_TRACE_MODE`". `grep` finds no `XVERSE_TRACE_*` anywhere in `run.py`, `sim/*.cpp` or the tests.

Assessment:
- The claim holds only partly. Line 175 lets the *enrolled installation* contribute environment entries. It does not let the native harness inherit the whole ambient `os.environ`, and it adds no fourth provider-owned entry.
- No reviewed contract names `DOTNET_EnableDiagnostics`. No identity (receipt, trust, installation, launch) binds it.
- The proven no-listener property (`socketCount: 0` in the retained harness observations) depends on that entry plus an unrecorded inherited environment. M1's `FixedProcessInstallation` therefore has no reviewed basis for reproducing the qualified behaviour.
- The only disclosure is a prose limitation (`BUILD_LIMITATIONS`, line 427).

Repair:
- Record a design/contract amendment that adds a fixed, closed child environment to the fixed command shape: the exact `DOTNET_EnableDiagnostics=0` entry, plus `XVERSE_TRACE_MODE=none` as verification-receipt.md:27 requires. Bind it in the native recipe and in the later installation/launch identity.
- Launch the direct child with that minimal explicit environment rather than `{**os.environ, ...}`, and record it in the harness observations.
- Re-qualify.

### M0-R1-02 — Major — `tests/test_direct_capture.py` (whole file) against runtime-and-evidence.md:118: required M0 recipe exercises are missing, and the gap is not disclosed

Evidence:
- runtime-and-evidence.md:118: "M0 must verify the complete capture/wait/stop recipe on the selected native host before M1 … Required exercises include one process/no runtime child/listener, capture followed by cooperative quit only after owned stop, stop before ready, stop during RunFor, timeout, stale markers, delayed readiness, an injected exit immediately after capture, capture/observation/control races, and final marker freshness."
- What is implemented natively: two normal cases, the injected exit after capture (`test_unexpected_child_exit`) and the watchdog (`test_owner_wait_watchdog`).
- What is only a validator check on synthetic bytes, never a native run: stale markers (`test_capture_rejects_stale_identity`).
- What is absent: stop before ready, stop during RunFor, delayed readiness, races, final marker freshness. A native stale `stop.json` or `ready.json` pre-seeded in the work directory is also never tried.
- `summary.json` does not list these exercises as NOT_RUN or deferred.

Note: the verification-receipt §4 roster is intentionally minimal ("Additional regression tests may be run and retained separately"), so this does not contradict the receipt schema. It is an unmet M0→M1 gate in the runtime contract.

Repair: either add retained native regression exercises for the missing items (outside the receipted roster), or record an explicit, reviewed deferral of each item to STV-T004/RV-AC10, with an updated runtime-and-evidence.md:118. Disclose the disposition in the M0 evidence.

### M0-R1-03 — Major — `tests/test_package.py`: source-identity and provenance refusal paths are never exercised

Evidence:
- rtl-source-identity.md:87 says the example file "specifies refusal of raw substitution, path aliases, missing/extra/duplicate members, byte and line-ending changes, malformed inner hashes and changed provenance facts … Existing planned package/enrollment/evidence/import/comparison tests implement these checks in their already allocated files." verification-receipt.md:99 lists "dirty source" and "wrong-build inputs".
- Checking `grep` over `tests/` against `run.py`:733-771 and :727-730: no test calls `validate_provenance` with a Git context. So none of these refusals is covered: origin not an ancestor, origin tree differs, inventory mismatch, successor equal to the containing commit, wrong `sourceRevision` per entry. No test exercises the `rtl_source_digest` member-set refusals (missing, extra or renamed RTL member). No test exercises `renode_closure` refusals (unexpected link, hard link, cache), `compatibility_bytes` refusal, `check_ctest_junit`, `render_template` grammar refusal, or `resolve_receipt_path` with a relative or aliased path.
- Only `verify_bundle` reaches `validate_provenance`, and it passes `git=None`.
- Some of these were shown once by hand in `summary.json.refusalDemonstrations` (dirty untracked file, runtime cache, mutated integration file). Those are prose lines with no retained argv or logs.

Repair: add synthetic refusal cases to the existing `test_package.py` tests (no new paths are needed) that cover the provenance and Git-origin rules, the RTL member set, runtime-closure aliases and compatibility-transform refusal. A temporary Git repo is already used in `test_dirty_source_refused`.

### M0-R1-04 — Major — evidence retention and traceability: logs are outside the repo, and RV-T002/RV-T003 evidence is missing

Evidence:
- AGENTS.md:96 requires retaining "commands, tool versions, environment identity, exit status, bounded logs, and hashes in a repository-owned or explicitly referenced evidence bundle."
- The receipt binds command logs by hash only. The original logs, Robot XML, CTest JUnit and per-test result JSON for `20261127T094002Z-41428dfa` exist only in a different, gitignored worktree (`worktrees/platform-rvt004/build/...`). The in-repo `summary.json` refers to them only as `${REPO}/build/...`, and nothing at that path exists in the reviewed worktree. The 19 `refusalDemonstrations` and 4 `regressions` are prose strings with no argv, environment, logs or hashes.
- RV-T003: commit ba3439a7f claims "72 passed; static probe stdout sha256 d055760b… equals recorded", but nothing is retained. That count requires `RENODE_ROOT`. Without it, `test_reset_sequence_matches_pinned_integration_library_and_fixture` skips the pinned `apb3.cpp` check (`tests/test_rtl_verification_profile.py`:723-726): I reproduced 71 passed and 1 skipped.
- RV-T002: tasks.md:19 says it "captures original/successor hashes", and design_draft.md:161 says "Keep their byte hashes". `reference-provenance.json` lists only successor (`c851655b9`) hashes. No in-range record carries the original 70ca421 manifest. The README says "its original and successor hashes are retained under feature 024", which no file in the range supports.

Repair:
- Retain, or reference explicitly by a stable path and hash, a sanitized evidence bundle containing the qualification command logs, Robot XML, JUnit and results.
- Add RV-T003 evidence: argv, `RENODE_ROOT` role, exit status, pytest log hash, and the static-probe comparison.
- Add an original-70ca421 hash manifest under feature 024 evidence. A fixed-root manifest is enough, since `git ls-tree` at 70ca421 is available.

### M0-R1-05 — Major — two distinct qualified M0 builds exist; the repo retains one, but downstream is set up to use the other

Evidence:
- The repo evidence binds `d05ef0fc2`: firmware `sha256:d92ea718…` (31412 B), model `sha256:eba298a3…`, build receipt `sha256:de527126…`.
- The reviewed worktree's build root holds a second successful qualification, `20261127T094550Z-d28b30ac`, at `sourceRevision a372ae839`, and a package with a different firmware (31400 B, `0945be9e…`), model (`d0849549…`), `rtl_test` and build receipt (`ca8db050…`).
- `env.sh` exports `RTL_BUNDLE`/`RTL_TRUST_CANDIDATE` pointing at that second bundle (`artifacts/m0-reference-20261127T094550Z-d28b30ac`).
- Because of the disclosed `-g3` path dependence, the two cannot be reconciled by rebuilding.
- If STV-T002 enrolls the staged bundle, the committed M0 evidence does not describe the enrolled bytes.

Repair: choose one M0 candidate explicitly, either the retained `d05ef0fc2` bundle or a re-retained `a372ae839` qualification. Record that choice in the evidence and traceability, and make `env.sh`/STV-T002 select exactly that trust candidate.

### M0-R1-06 — Major — `run.py`:423-431 (line 426): receipt limitations hard-code a host-specific measured fact

Evidence:
- `BUILD_LIMITATIONS` contains the constant "Host gcc/g++ are the measured Ubuntu 11.4.0 executables recorded in tools; the earlier standalone reference proof used 14.2.0." It is embedded in every `build-receipt.json` (`build_outer_receipt`, line 1667) whatever `tools` actually measured.
- build-receipt.md:32 says: "limitations … State measured limits accurately."
- A qualification on a host with GCC 14.2.0, or any other version, would publish a false measured claim inside trusted bytes. The "Trace capability is none" and "DOTNET…" lines are recipe constants, which is acceptable. The gcc line is not.

Repair: derive the host-compiler limitation from `measurement.tools` versions at package time, or state it without a version.

### M0-R1-07 — Nit — `run.py`:1124-1155: the no-child/no-listener inspection fails open on read errors and samples periodically

Evidence:
- Unreadable `/proc/<pid>/task/*/children` (no `CONFIG_PROC_CHILDREN`), unreadable `/proc/<pid>/net/<table>`, or unreadable fd links each `continue` silently, giving an empty `childPids`/`listeners`.
- Children are only sampled about every 100 ms. A short-lived or double-forked (reparented) descendant is invisible.
- The test does assert at least 3 inspections (test_direct_capture.py:119), and the retained run shows 22–24 inspections with `socketCount: 0`. The property did hold on this host, so this is robustness, not a demonstrated miss.

Repair: treat an `OSError` on `children`/`net` as an inspection failure, which recording `None` would make fail-closed. Assert `socketCount == 0` for the reference. Optionally set `PR_SET_CHILD_SUBREAPER` on the harness and check for reparented descendants after release.

### M0-R1-08 — Nit — `run.py`:1255 and :1270-1274: ready/capture ordering is stricter than the contract

Evidence:
- If `capture.json` already exists when `ready.json` is first seen, the harness records `RTL_READY_INVALID`.
- runtime-and-evidence.md:106 says: "A quickly completed computation may already have ready and capture markers, but its script must still be waiting for owned stop."
- This can only cause a false failure, not a false pass. Ordering is better established by mtime alone, which is already computed.

Repair: drop the `not capture_present` term, or limit it to the mtime comparison.

### M0-R1-09 — Nit — `run.py`:1673-1724 and :1736-1772: the outer-receipt and bundle reader is less complete than build-receipt.md §2/§6

Evidence:
- I applied `build-receipt-examples.json` refusal case `compatibility-generated-size-mismatch` (`/artifacts/compatibilitySource/sizeBytes` = 8879) to `check_outer_receipt` + `validate_direct_witnesses`. It was **accepted**; the other 11 mutation cases were refused.
- `check_outer_receipt` also does not validate the closed shape, path grammar or bounds of individual `sourceFiles`/`tools` entries, or the version and length of `tools` entries.
- `integration_manifest` enforces only the 1–1024 count. It does not enforce the 16 MiB per-file and 64 MiB aggregate bounds, the 262,144-byte canonical bound, or the sparse-file rejection.
- Package itself is safe because it builds these from measured bytes. The gap is in the inert re-reader (`verify_bundle`) that gates publication.

Repair: in `check_outer_receipt`, recompute the expected compatibility size from the transformation length, or compare it against the measured artifact. Validate the entry shapes. Add the integration-subtree bounds.

### M0-R1-10 — Nit — `run.py`:762-770: the null-successor provenance form can never pass

Evidence:
- With `successorRevision: null`, the origin is 70ca421, and the code requires `merge-base --is-ancestor 70ca421 <containing>`.
- 70ca421 is not an ancestor of this branch (verified: exit 1). Yet rtl-source-identity.md:47/56 prescribe the null form whenever bytes equal the reference.
- This is latent, because the current provenance uses a non-null successor.

Repair: for the null form, check tree and byte equality against 70ca421 without requiring ancestry, or record that the null form is unsupported on this branch.

### M0-R1-11 — Nit — `run.py`:722-723: the clean-tree rule exempts `__pycache__`, but those caches are real test inputs

Evidence:
- `require_clean_source` ignores fixture `__pycache__`/`*.pyc`.
- The three test modules load `run.py` through `importlib` `SourceFileLoader`, which will execute a matching cached `run.cpython-*.pyc` (validated by mtime and size only). `PYTHONDONTWRITEBYTECODE` prevents writing caches, not reading them. The reviewed worktree does contain `examples/rtl-cosim/m55-apb3/__pycache__/`.
- Practical risk is low: it needs a stale pyc whose mtime and size match.

Repair: run qualifying commands with `PYTHONPYCACHEPREFIX` set to a fresh owned directory (or `-B` plus `sys.pycache_prefix`), or refuse fixture `__pycache__`.

### M0-R1-12 — Nit — `run.py`:1844-1850: "fresh configure/build" is only a fresh configure

Evidence: `cmake --fresh` discards the cache but keeps existing objects and outputs in `build/rtl-verification`. verification-receipt.md:25 says "a fresh configure/build". Because make relies on timestamps, a stale artifact with an older source mtime is not provably rebuilt.

Repair: use `cmake --build … --clean-first`, or refuse a build root that holds prior artifacts. The evidence directory can stay.

### M0-R1-13 — Nit — `run.py`:2042-2062 and :1933-1934: publication and lock ordering

Evidence:
- The evidence directory, which becomes the qualificationId, is created before the build-root lock is taken. verification-receipt.md:25 and qualification-identities.md:19 say it is created "under the selected locked build root".
- `verification-receipt.json` is published before the post-publication `validate_verification_receipt`. If that re-check fails, qualify reports FAIL but leaves a success-shaped receipt on disk.

Repair: take the lock before `mkdir`. Validate the receipt in full, including the command-log re-reads against a temporary path, before the final rename. Alternatively, rename the receipt aside on failure.

### M0-R1-14 — Nit — `tests/test_package.py`:293-326: `test_receipt_digest_mismatch_refused` partly asserts a tautology

Evidence: its final block asserts that `object_digest(changed) != original` and that the trust candidate copies `object_digest(accepted)`. That restates the hashing implementation; it is not a refusal. The real "independent trust digest mismatch" refusal belongs to enrollment (STV-T002). The first three blocks are meaningful.

Repair: rename the test or narrow its docstring, and leave the trust-mismatch refusal to STV-T002 explicitly.

### M0-R1-15 — Nit — records and docs

Evidence:
- `README.md`:10 links to `specs/024-rtl-verification-studio/validation.md`, which does not exist, although commit 02d2eb8aa says it repointed "previously broken links".
- The README does not document `qualify`/`package` (maintenance guidance) and still says evidence goes under `build/m55-apb3`. `--build-dir` defaults to `build/m55-apb3` (`run.py`:2002), while design §6 requires `build/rtl-verification` for all build, test and package commands; that is not enforced for `qualify`/`package`.
- `tasks.md`/`acceptance.md`/`traceability.json` still show RV-T002–T004 as PLANNED/NOT_RUN, with no task-local status.

Repair: create `validation.md` (or retarget the link), document the two operations, update the task-local status records, and either default or enforce `build/rtl-verification` for `qualify`/`package`.

### M0-R1-16 — Nit — Renode closure provenance

Evidence:
- The qualified runtime root was a "private cache-free copy" with 8 `tests/__pycache__/*.pyc` files removed. The trust candidate shows 1898 files and 187,205,608 B.
- trust-record.md:44 records 1906 files and 187,362,784 B for "the already downloaded official archive". The difference is exactly those 8 files and 157,176 B.
- The archive bytes were not measured (disclosed). Nothing therefore establishes whether the 1906 count came from a cache-polluted extraction or whether the copy omits archive members.

Repair: measure the archive and compare its member list with `renode.files` once, and record the result. Or amend trust-record.md:44 to say the 1906 figure included local caches.

## Verified (risky items checked and found correct)

- **Allowlist:** all 36 changed paths are in `implementation-files.json` files, or under `generatedOutputGlobs` (`specs/024…/evidence/**`). Nothing is outside it. No Studio, Maestro, X-COM or other SDK file changed.
- **Port:** the 19 files at 395792dee are byte-identical to 70ca421 (empty `git diff`). No `specs/022` was imported. CMakeLists, adapter, `rtl_test.cpp`, firmware and RTL are unchanged through HEAD.
- **Native identity preimages:** `derive_identities` reproduces `qualification-identity-examples.json` exactly (installation digest; both cases' run, snapshot, plan and input values). `RECIPE` and `CASES` equal the contract's R and K. The ID format is `nq-run-`/`nq-snapshot-` plus the full 64-hex digest.
- **Contract verification example:** `verification-receipt-examples.json.verification` is accepted by `validate_receipt_structure` + `validate_direct_witnesses`. Its digest matches, and `REQUIRED_CASE_IDS` equals `requiredCaseIds`.
- **Retained receipts:**
  - `verification-receipt.json` and `build-receipt.json` validate against their JSON Schemas with 0 errors.
  - All three retained JSON files are exactly canonical bytes.
  - H(embedded verification) = `sha256:b623f1d2…` = the receipt file hash = the trust candidate's `verificationReceiptDigest`.
  - `build-receipt.verification` equals the original receipt.
- **Canonical digest:** `canonical()` matches the contract's C (sorted keys, compact form, `ensure_ascii=False`, `allow_nan=False`). The strict parser rejects duplicate keys, floats, NaN and BOM.
- **rtlSourceDigest:** the composite is `sha256:caf0a80b…`, the contract witness. The trust candidate uses the composite, not the raw `top.sv` hash.
- **Provenance:** `successorRevision c851655b9` is an ancestor of HEAD. Its fixture tree, excluding provenance, equals HEAD's. Only `reference-provenance.json` changed after it. No containing-commit ID is written into the provenance file.
- **RV-T003:** the published schema equals `contracts/rtl-profile.schema.json` except for `title`/`description`. All six `xdl/*.xdl.yaml` parse to exactly the contract templates with `CASE_ID=poll-and-irq`, `IRQ_CONNECTED=true`, `TRACE={format:none}` and artifact tokens left unresolved.
- **Capture template protocol:**
  - `ready.json` is published after `LoadPlatformDescription`/`SimulationFilePathLinux`/`LoadELF` and before the first `RunFor`.
  - It reads seven words at the contract addresses through `monitor.Machine.SystemBus.ReadDoubleWord`, masked to 32 bits.
  - It takes two phases with the cumulative requested-time labels.
  - It publishes through tmp plus `File.Move`.
  - It matches `stop.json` exactly, with a 1 KiB bound.
  - The watchdog runs from script entry (as runtime-and-evidence.md:112 specifies), is checked around `RunFor` and on every wait, and polls every 10 ms. The script opens no socket and starts no process.
- **Template rendering:** the declared token set must match exactly. Paths are restricted to `[A-Za-z0-9_./-]`, absolute, with no `.`/`..`. Identifiers are grammar-checked.
- **Retained direct run:** both normal cases show `failure: null`, 22–24 inspections with `childPids=[]`, `listeners=[]`, `socketCount=0`, `aliveAfterCapture`, no escalation, exit 0, and `receiptToExitNs` ≈ 61 ms. The watchdog case self-exited at 31.9 s and was classified as a failure. The injected-exit case was refused despite a valid capture.
- **Package:** it takes the build-root lock and resolves the receipt to the fixed basename inside `<build>/evidence/<qualificationId>` with no-follow reads. It rechecks every command log size and hash, compares all 13 inputs with a fresh measurement, and re-derives both blob identities. It publishes through a staging directory, `verify_bundle` and `renameat2(RENAME_NOREPLACE)`. It never overwrites.
- **Portable artifacts:** no absolute host path, username or secret appears in any committed file. Absolute-looking strings exist only as deliberate rejection fixtures in `test_rtl_verification_profile.py`. Portable argv placeholders are applied longest-prefix-first and post-checked.

## Counts

- Blocker: 0
- Major: 6 (M0-R1-01 … M0-R1-06)
- Nit: 10 (M0-R1-07 … M0-R1-16)
