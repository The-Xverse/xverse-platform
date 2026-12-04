# Comprehension Goldfish report: amendment A-001 (successor 9, confirmation round)

Mode: REVIEW. Document reviewed: `target/specs/024-rtl-verification-studio/egm/amendments/A-001.md` (frozen). I also read the parts it points to, and nothing else: `A-001-evidence.json`; finding M0-R1-01 of `evidence/reviews/m0-review-round1.md`; in `contracts/runtime-and-evidence.md`, the subsection "Closed child environment (amendment A-001)" and the tool-closure sentence that contains "Limit (amendment A-001)"; and in `design_draft.md`, §11 (the STV-T004 and STV-T006 rows) and §12.

## What this proposes

Two programs launch the Renode "apphost" child: the platform's native M0 harness (`run_direct_case` in `run.py`) and Studio's `renode.verilator` provider. A-001 replaces the environment both of them pass to that child. Today the child inherits the host environment plus `DOTNET_EnableDiagnostics=0`. Under A-001 it gets a closed, exact environment: 4 entries in trace mode `none` and 6 in `vcd`, with a private, run-specific `HOME` and `TMPDIR` under a mode-0700 `<child-env>` directory. The harness gains these mechanisms:
- a builder and a validator for the environment
- a refusal path before launch
- a one-shot `/proc/<pid>/environ` witness after launch, which stops the run as `result-invalid` on a mismatch
- cleanup that depends on whether the child was reaped
- a `TMPDIR` observation that is recorded but does not gate
- a check that fails the run if the child escaped into `/tmp/renode-<pid>`
- a retained `childEnvironment` record that replaces `environmentAdditions`

The work is split as follows:
- **Platform (RV-T004):** two existing files change, and nine regression tests are added. The work lands in three commits: code, then provenance, then evidence. The platform re-qualifies with three commands.
- **Studio (STV-T004):** Studio implements the same table with anchored I/O, removes its interim "pending A-001" gate, adds table and precondition tests plus a live `/proc` inspection in its native test, moves the stand-in child's settings into `fake-child.json`, and reruns four test files against the new platform bundle.

The design draft, the schemas, the reason codes and the allowlist do not change.

## How the existing system works, per this document

The M0 harness launches Renode with `{**os.environ, "DOTNET_EnableDiagnostics": "0"}`. Finding M0-R1-01 calls this a contract violation because the reviewed contract named only the trace "additions" and never said what they were added to. The measurements behave as follows:
- **E1:** with the inherited environment, the child opens a .NET diagnostics listener unless the switch is set.
- **E2/E3:** with a closed environment, Renode needs a writable `HOME`. Without a private `TMPDIR` it extracts a native library into the shared `/tmp`, and that file persists after the child exits.

Studio's provider has committed code (STV-T001 to STV-T006). That code currently refuses every native launch with `CHILD_ENVIRONMENT_PENDING_A001`, and several of its tests either assert that refusal or are skipped. Earlier M0 qualification evidence (source `d05ef0fc2`) exists, and A-001 supersedes it.

The paraphrase above was possible for every section. What changes, why, and what stays unchanged are clear, and so is the platform side of who does what, where, and what to re-verify. The gaps below concern the Studio side.

## Findings

### CF-C-01: Major: Studio file and task ownership, and the commit that the Studio re-verification runs on, contradict each other

- **Location:** "STV-T004 — `xverse-studio`" (opening list of files, item 4); "Re-verification and retained evidence" (Studio sentence and the sentence about the evidence fixture).
- **Evidence:**
  - The obligations list exactly three files as "all allowlisted for STV-T004": `execution.py`, `test_renode_verilator_owner.py` and `test_renode_verilator_execution.py`.
  - Item 4 also edits two more files, `test_renode_verilator_admission.py` and `test_hardware_verification_evidence.py`. The second one ties its assertions to STV-T006's done conditions.
  - The re-verification section then calls the change to the evidence test's real-capture fixture "an STV-T006 fixture update". Yet the Studio command must run "on the Studio commit implementing STV-T004 items 1–5" and must finish with "all pass, none skipped" across all four files, the evidence test included.
  - §11 says `[P]` parallel authoring requires disjoint file ownership. Task-level ownership is therefore load-bearing.
- **Effect on a reader:** a reader cannot tell any of the following:
  - whether the admission and evidence test edits belong to STV-T004 or to STV-T006
  - whether they land in the same Studio commit as items 1–5, or in a separate STV-T006 commit before or after it
  - whether those two files are allowlisted for the task that edits them

  If they land in a separate STV-T006 commit, the stated commit cannot pass the stated command, because the evidence test would still be skipped. The platform side has an explicit commit sequence (code, then provenance, then re-verify, then evidence); the Studio side has none, so it is also unclear which commit adds the Studio §12 manifest under `xverse-studio:evidence/studio/002-hardware-verification/`. Finally, "pin their digests" can be read two ways: the test pins them at runtime from `RTL_QUALIFICATION_DIR`, or the digests are literals written into the test source after the platform qualification runs. The second reading forces the Studio commit to come after the platform evidence exists.
- **Recommendation:**
  - Name the owning task for each of the five Studio files.
  - State the Studio commit sequence, including where the STV-T006 fixture update falls relative to the commit that the Studio command runs on, and the commit that retains the Studio §12 manifest.
  - Say whether the pinned digests are source literals or values read at runtime.

### CF-C-02: Nit: what the admission tests assert after the gate is removed must be inferred, and one test name will become false

- **Location:** STV-T004 item 4; "Interim A-001 gate" term.
- **Evidence:** `test_enrolled_tuple_preflights_ready_and_dispatch_refuses_before_acquisition` encodes the gate's behaviour in its name. Item 4 says only that the test should "assert the native outcome under STV-T004's … reviewed done conditions". The §11 STV-T004 done condition does not mention admission at all; it says "startup/control/cleanup/unknown-owner and claim-capacity tests pass".
- **Recommendation:** Say in one clause that dispatch now proceeds to acquisition and launch. Then say whether the test is renamed, or whether its name and assertions are kept and only the gate branch is removed.

### CF-C-03: Nit: "successor" (and "successor 8/9", "cycle", "round") is not defined

- **Location:** title; Status; Scope.
- **Evidence:** "successor 9", "Successors 1–7" and "cycle 1 (rounds 1–4)" are used as project terms without any definition.
- **Recommendation:** Add a short gloss, for example: "successor N = the N-th revised candidate of this amendment after a review round".

### CF-C-04: Nit: two paths are not labelled with their repository or location, despite the document's own convention

- **Location:** Status line.
- **Evidence:**
  - `status.md` (for the status table and the acceptance basis): it is unclear whether this is `A-001-review/status.md` or the feature's `status.md`.
  - `implementation-files.json` (the 84-path allowlist) has no repository or path. The document states that every path carries a repository label.
- **Recommendation:** Give both files as repository-labelled full paths.

### CF-C-05: Nit: the condition for starting implementation is stated two ways

- **Location:** Status; heading "Implementation (after convergence)".
- **Evidence:** The Status line first says implementation starts "only after convergence: two consecutive complete review rounds…". It then records that the user accepts A-001 after one clean confirmation round, "not EGM convergence". The heading still says "after convergence".
- **Recommendation:** State the effective trigger once, for example: "implementation starts after user acceptance under the recorded basis".

### CF-C-06: Nit: it is not explicit which Studio commit belongs to which task

- **Location:** Terms, "Current task state" and "Interim A-001 gate".
- **Evidence:** Six Studio SHAs are listed against STV-T001–STV-T006 without stating which SHA belongs to which task. The gate commit `59fea081` can be placed only by assuming the list follows task order.
- **Recommendation:** Pair each task with its SHA.

### CF-C-07: Nit: the shared-temporary-escape test leaves some expected outcomes unstated

- **Location:** RV-T004 test list, `test_child_environment_shared_tmp_escape_detected`.
- **Evidence:** The two witness tests state `stop_reason`. This test does not state:
  - `result.stop_reason`, which would presumably be the normal stop, since the escape is detected only after reaping
  - whether `harness-observations.json` is written
  - whether `<build-dir>/child-env/<runId>` is absent afterwards, which the other post-launch tests assert
- **Recommendation:** Add the expected stop reason and the expected state of `child-env` afterwards.

### CF-C-08: Nit: Studio's native inspection compares the child's environment with "the table for the run", but does not say how the test obtains the per-run values

- **Location:** STV-T004 item 3.
- **Evidence:** In the Studio table, `HOME` and `TMPDIR` are absolute paths under `<CPU staging directory>/child-env`, and in `vcd` mode the run ID and nonce also vary per run. The test needs those values to build the expected dictionary, and the item does not say where they come from: a public API, the staging layout, or the provider's launch record.
- **Recommendation:** Name the source of the expected per-run values.

### CF-C-09: Nit: it is not explained how `fake-child.json` relates to the verified closure

- **Location:** STV-T004 item 5.
- **Evidence:** The file is written "next to the stand-in executable" and is rewritten whenever a test changes a setting. The contract's tool closure and launchDigest ("expected file contents") hash files belonging to the installation. The item does not say whether `fake-child.json` lies inside or outside what those identities cover. A reader therefore cannot tell whether rewriting it between preflight and start would itself trigger a change refusal.
- **Recommendation:** Add one sentence stating that the file is outside, or inside, the hashed closure and launch contents.

### CF-C-10: Nit: the attribution of the final re-pin and the prerequisite environment are left implicit

- **Location:** "Studio platform pin"; re-verification step 3.
- **Evidence:**
  - The final re-pin is attributed to "RV-T001/STV-T010 as the plan already states". In §11, RV-T001 is the inventory task, so the role RV-T001 plays in a re-pin is unclear.
  - Step 3 and the Studio command use `.venv/bin/python` in each worktree. The environment file is described as exporting only four variables and unsetting `PYTHONPATH`, so the existence and provenance of these virtual environments is assumed.
- **Recommendation:** Clarify RV-T001's role in the re-pin, or drop it. State that each worktree's `.venv` is a precondition, and say how it is created.

## Counts

- Blocker: 0
- Major: 1 (CF-C-01)
- Nit: 9 (CF-C-02 … CF-C-10)
