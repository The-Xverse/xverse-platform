# Comprehension Goldfish — A-001 round 4 (successor 4)

Mode: REVIEW. Scope read: `egm/amendments/A-001.md` (full); `egm/amendments/A-001-evidence.json`; `contracts/runtime-and-evidence.md` subsection "Closed child environment (amendment A-001)" (lines 71–102) and the tool-closure sentence (line 33). Nothing else was read.

## What this proposes

A-001 replaces the inherited host environment of the direct Renode apphost child (the process started by the M0 native harness `run_direct_case` in `examples/rtl-cosim/m55-apb3/run.py`, and the process the Studio `renode.verilator` provider starts through `FixedProcessInstallation`) with a closed, enumerated environment: four names in mode `none` (`DOTNET_EnableDiagnostics=0`, private `HOME`, private `TMPDIR`, `XVERSE_TRACE_MODE`) and six in mode `vcd` (adds nonce and run ID). Private `HOME`/`TMPDIR` live in a run-specific mode-0700 `<child-env>` directory that is created fresh, never retained, and removed after release. The harness validates the dict before launch (refusing with `RTL_INSTALLATION_CHANGED` or `RTL_ARTIFACT_UNAVAILABLE`), reads `/proc/<pid>/environ` once after launch as a witness, and records a placeholder-only `childEnvironment` observation replacing `environmentAdditions`. Contract text is already edited; code changes in `xverse-platform` (RV-T004: `run.py`, `test_direct_capture.py`, seven new regression tests, two strengthened roster tests) and `xverse-studio` (STV-T004: pure builder, `cpu-start` directory check, three tests) start only after two clean review rounds, followed by a two-commit sequence (code, then regenerated `reference-provenance.json` = "final successor") and re-qualification whose evidence supersedes `rv-t004-m0-native-qualification`.

## How the existing system works, per this document

The harness launched Renode with `{**os.environ, ...}` plus `DIRECT_ENVIRONMENT` (`DOTNET_EnableDiagnostics=0`), and the contract described only trace "additions" on an unspecified base, so no identity recorded the actual environment even though the no-listener proof depended on it (finding M0-R1-01). Measurement E1 shows a .NET diagnostics listener without the switch; E2/E3 (a self-quitting probe, not the normative recipe) show Renode needs a writable `HOME` and, without a private `TMPDIR`, extracts and loads a native library under shared `/tmp`. Studio already launches through `FixedProcessInstallation`, whose `installation_digest` (launchDigest) hashes the environment tuple; Studio already has a per-run CPU staging directory created in `cpu-prepare` with reverse cleanup and unknown-release fencing. Receipts, manifests, schemas, reason codes, roster and the 84-path allowlist are unchanged.

Overall: the change, the reason, the unchanged set, the repository split and the platform re-verification are paraphrasable without guessing. Two places still require guessing: who creates Studio's `<child-env>` and where, and the exact `package` command to retain.

## Findings

### R4-C-01 — Major — Studio `<child-env>` creation has no owner, phase or file in the implementation list
- **Location:** A-001.md line 40 (STV-T004); contract line 88 ("The harness or provider creates all three with `mkdir` mode `0700`, failing if the path exists"), line 90 (Studio bullet), line 96 (Studio paragraph).
- **Evidence:** STV-T004 lists only a pure builder, a `cpu-start` *check* of the directory rules, and three tests. The contract says the provider creates `<child-env>`, `home` and `tmp`, places them at `<CPU staging directory>/child-env`, and says the staging directory is "created in `cpu-prepare` together with the generated scripts", and that `<child-env>` "follows the CPU staging directory's existing creation". The existing staging creation cannot already create a directory that this amendment introduces, so new creation code is needed. Neither document says whether the provider creates `<child-env>` in `cpu-prepare` or in `cpu-start`, or in which file. The test `test_child_env_precondition_failure_launches_nothing` (a non-empty or mode-0755 `<child-env>` fails in `cpu-start`) implies creation happens before `cpu-start`, but the reader has to infer that.
- **Recommendation:** Add an STV-T004 item that says, for example, "in `cpu-prepare` (file `…/execution.py`), create `<CPU staging>/child-env`, `home`, `tmp` with `mkdir` 0700, failing if present; failure → `RTL_ARTIFACT_UNAVAILABLE`". Alternatively, state that `cpu-start` creates them immediately before the check. Add a test for the creation step, or state that the existing tests cover it.

### R4-C-02 — Major — `package` re-verification command is not given
- **Location:** A-001.md line 44 ("… `--trace-mode none` and the corresponding `package`").
- **Evidence:** The `qualify` argv, cwd and environment are given in full. `package` is described only as "the corresponding `package`", but its argv must be retained as evidence ("Retain argv, exit status …"). The reader does not know which flags `package` takes (`--build-dir` only? `--renode-root`/`--rvi-root`? an output path?). The round-3 disposition (R3-C-02 → "full paths, cwd and environment") implies that every command is spelled out, but this one is not.
- **Recommendation:** Write the literal `python3 examples/rtl-cosim/m55-apb3/run.py package …` command with all of its arguments.

### R4-C-03 — Nit — "empty when the child starts" contradicts the directory layout
- **Location:** contract line 88.
- **Evidence:** "they [all three] are … empty when the child starts", yet `<child-env>` must contain `home` and `tmp`. STV-T004's test refers to "a non-empty … `<child-env>`" without saying which non-emptiness counts: an extra entry in `<child-env>`, or a file in `home`/`tmp`.
- **Recommendation:** "`<child-env>` contains exactly `home` and `tmp`; `home` and `tmp` are empty when the child starts." Then name the fixture the Studio test uses.

### R4-C-04 — Nit — Regression-test precondition "leaving `<build-dir>/child-env` as a mode-0700 directory" reads either as setup or as a post-assertion
- **Location:** A-001.md line 34; contract line 89 and line 92 ("the directories this call created are removed").
- **Evidence:** If the test lets the call create the parent `<build-dir>/child-env`, the refusal rule removes it, which conflicts with "leaving" it. If the test pre-creates it, both statements agree.
- **Recommendation:** "Each test first ensures `<build-dir>/child-env` exists as a mode-0700 directory owned by the current user (pre-existing, so never removed by the call)."

### R4-C-05 — Nit — Environment script and Studio verification location are placeholders
- **Location:** A-001.md line 44 (`. <env.sh>`), line 45 ("in its task evidence").
- **Evidence:** `<env.sh>` has no path and no statement that it is host-specific and intentionally unpublished. STV-T004 verification gives no command, cwd, repository commit or evidence path.
- **Recommendation:** Say that `<env.sh>` is the operator's host-local script (not in the repository), or point to the place where it is defined. Give the Studio pytest command and the evidence directory, as is done for RV-T004.

### R4-C-06 — Nit — Commit placement of the already-applied contract/amendment text is unstated
- **Location:** A-001.md line 3 ("contract text is already edited"), line 38 (commit sequence).
- **Evidence:** The commit sequence covers only `run.py` and the test file, followed by provenance. It does not say whether the edited `runtime-and-evidence.md`, `verification-receipt.md` and A-001 files are already committed, go into the code commit, or go into a separate commit. `qualify` requires a "clean tree", so all of them must be committed somewhere before the final successor.
- **Recommendation:** Add one sentence that says where the spec, contract and amendment edits are committed relative to the code commit.

### R4-C-07 — Nit — Project-specific terms used without definition or link
- **Location:** A-001.md lines 12, 46, 50; contract lines 77, 94, 96.
- **Evidence:** "operator-selected trust record", "enrollment", "frozen profile trace format", "existing provenance rule", "sanitized logs", milestone labels M0/M1/M2, and task IDs RV-T004/STV-T004/STV-T010/RV-T006 are used without a pointer to the documents that define them (for example `tasks.md` or the relevant contract section).
- **Recommendation:** Add one line to Terms that points to the defining documents.

### R4-C-08 — Nit — "Allowlist: unchanged" vs. "A-002 … allowlist entries were removed"
- **Location:** A-001.md lines 3 and 5.
- **Evidence:** A first-time reader sees both "unchanged (84 paths)" and "entries were removed".
- **Recommendation:** "unchanged relative to the reviewed 84-path baseline; temporary A-002 entries added during round 3 were removed."

## Counts

Blocker: 0. Major: 2 (R4-C-01, R4-C-02). Nit: 6.
