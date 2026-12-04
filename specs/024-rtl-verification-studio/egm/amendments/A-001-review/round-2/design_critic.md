# A-001 round 2 — Design Critic (Goldfish) report

Mode: REVIEW. Standard: feature-spec-standard.md (problem, goals, architecture, alternatives, risks/limits).
Target (frozen): `reviews/A-001/round-2/target/` — `egm/amendments/A-001.md` (cited as A-001:L), `A-001-evidence.json`,
`contracts/runtime-and-evidence.md` (cited as RE:L), `contracts/verification-receipt.md` (VR:L),
`implementation-files.json`, `design_draft.md` (DD:L), `src/xverse/maestro/execution/process.py` (PP:L).
Read-only context: `worktrees/studio-002` files named by the A-001 entries (unmodified pre-edit versions; HEAD 213616ca).

Overall: the closed per-mode environment is minimal, measured, and in the right place: one replacement environment, no inheritance, launched through the public `FixedProcessInstallation` with no SDK change. The alternatives section meets the standard. The Studio allowlist edits are narrow and justified. The gaps are at the boundaries: how a refusal is reported inside a run; how Studio cleanup handles the private child environment, especially when release is unknown; how that directory stays out of retention; how the environment relates to `HostExecutionPermit`; and how much the unchanged receipt actually binds.

## Findings

### A001-R2-D-01 — Major — Refusal code has no reporting channel at cpu-start and is outside the closed result vocabulary
- **Location:** RE:93 ("Studio reports `RTL_INSTALLATION_UNAVAILABLE` with diagnostic detail `child-environment`"); RE:173 (closed result `reasonCodes`); RE:237 (Problem codes); RE:97 and A-001:84 ("no reason code", "the reason-code vocabulary" unchanged).
- **Evidence:** `RTL_INSTALLATION_UNAVAILABLE` exists only in the HTTP `Problem` code list ("`RTL_INSTALLATION_UNAVAILABLE`409", RE:237). The result model says "The closed result `reasonCodes` vocabulary is `RTL_READY_MISSING`, … `RTL_INSTALLATION_CHANGED` and `RTL_RUN_ROOT_FULL`" (RE:173), and `RTL_INSTALLATION_UNAVAILABLE` is not in that list. The validator runs in `cpu-start` (RE:93), inside the backend task that starts at "backend-task entry" (RE:51). That is after HTTP start admission has returned, so no `Problem` response exists to carry the code. No schema anywhere defines a "diagnostic detail" field. Compare `RTL_SOURCE_CHANGED`, which is used in the same phase ("Immediately before `cpu-start` acquisition … refuses acquisition with `RTL_SOURCE_CHANGED`", RE:126) and appears in both lists.
- **Why it matters:** An implementer must either (a) put a code outside the closed vocabulary into `reasonCodes`, which breaks RE:173 and the result schema, (b) drop the code silently, or (c) invent a field for "detail". The amendment says none of these happens. The contract also leaves open whether this refusal latches installation admission (as `RTL_INSTALLATION_CHANGED` does, RE:27) or affects only the one run. The name "installation unavailable" suggests a latch.
- **Recommendation:** Say exactly where the refusal appears in a run outcome. Options: (1) record the lifecycle failure through the existing "upstream Maestro diagnostics in the separate lifecycle source" (RE:173) with a fixed diagnostic string `child-environment`, plus a stated `reasonCodes` mapping (possibly empty) and `stopReason`; or (2) add a closed code to the result vocabulary and schema, and stop claiming "no reason code". Also state whether the refusal fences or latches the installation, and pin the asserted fields in the four Studio refusal tests (A-001:42) to that channel.

### A001-R2-D-02 — Major — Studio child-env removal is not assigned to a cleanup callback, its conditions are incomplete, and the Studio side has no tests for it
- **Location:** RE:91; A-001:42 ("cleanup removes the directory after release as specified"); RE:49 and DD:199 (reverse cleanup order); PP:169–187 (`OwnedChild.stop`).
- **Evidence:**
  - The directory is created in `cpu-prepare` but removed "after the original child is released (… Studio: `OwnedChild.stop` reports released)". Release is a `cpu-start` cleanup result. Cleanup runs in reverse ("releases the CPU child before staging", RE:49). The contract does not say which callback removes the directory, or how a later `cpu-prepare` cleanup learns that `cpu-start` cleanup returned `unknown` and must leave the directory.
  - Three paths are unspecified. (i) `cpu-prepare` succeeded but `cpu-start` never launched: the validator refused, a cancellation was observed before acquisition, or the startup deadline passed. No child exists, so "after release" is vacuous. (ii) Removal failure after release is "`RTL_CLEANUP_FAILED`, not success". It is not stated whether `execution.cleanup` becomes `failed` even though the child was released, or whether `failed` fences the installation as `unknown` does (DD:225). (iii) Recursive removal of unbounded child output ("contents are unbounded child output", A-001:99) has to fit inside the shared 5-second stop/cleanup budget (RE:142). Nothing bounds it or says what happens when it overruns.
  - On the harness side, RE:91 says "If release is `unknown`, the directory is left in place with the fenced staging/claim". The harness has no fenced claim, and the native-qualification path for a stop timeout is not stated.
  - Section 3 assigns Studio tests only for the literal table and the four refusals (A-001:42), plus an inventory check "after a real run". No Studio test covers removal after release, retention on `unknown`, removal failure → `RTL_CLEANUP_FAILED`, or the never-launched path. Only the harness roster tests assert removal (A-001:37).
- **Recommendation:** Assign removal to one named cleanup callback, for example the `cpu-start` cleanup immediately after `stop()` returns `released`, so it does not depend on state shared across phases. Define behavior for never-launched, refused, released, failed-removal and unknown paths, including the resulting `cleanup`/`stopReason`/fence state and the budget overrun rule. Add matching cases to the allocated STV-T004 lifecycle tests (`tests/integration/test_renode_verilator_execution.py`), or say why they are not needed. State the harness behavior on a stop timeout.

### A001-R2-D-03 — Major — The exclusion promise does not hold on the unknown-release path: the leftover child-env is neither excluded from retention or backup inventories nor tested
- **Location:** RE:88 ("never inside … any retention, backup, recovery-proof or export inventory"); RE:91 ("If release is `unknown`, the directory is left in place with the fenced staging/claim and removed only by the same explicit host maintenance"); A-001:42 (STV-T007 test "after a real run"); DD:417 ("backup/restore/retention inventories … must include the new owned roots"); allowlist entries `retention/service.py` and `retention/files.py` ("preserving unresolved-run fences").
- **Evidence:** The exclusion currently holds only because the directory is deleted after release. On the unknown path the directory stays inside the provider staging tree, which is a new owned root that the canonical design requires backup/retention inventories to include. Its contents include monitor history with absolute host paths and a native library that Renode extracted (RE:91, E3). The only planned check runs "after a real run" (the released path). "The same explicit host maintenance" refers to nothing defined earlier in the subsection. `<provider staging root>` is not defined anywhere in the contracts, so whether it falls inside inventoried roots cannot be determined from the target.
- **Recommendation:** Pick one of two approaches. (a) Place `<child-env>` outside every inventoried root: define `<provider staging root>` and its relation to inventoried roots and to the command cwd. (b) Add an explicit path exclusion for `*/cpu/child-env/**` in the retention/backup proof code (`retention/files.py`, already allowlisted) and name that edit. Either way, add an STV-T007 case with a fenced unknown-release run that asserts the directory exists on disk but is absent from every inventory, backup and recovery proof. Name the maintenance procedure that eventually removes it.

### A001-R2-D-04 — Major — The amendment does not say how the closed environment relates to `HostExecutionPermit`, which the design says binds "environment"
- **Location:** DD:203 ("The host-bound `HostExecutionPermit` contains the exact preparation/lifecycle/runtime binding, environment and approval reference. It is created by trusted backend admission …"); RE:73 ("It is the single authority for that child's environment"); A-001:84 (permit and schemas unchanged).
- **Evidence:** The permit is created at admission, before `cpu-prepare` creates the per-run `<child-env>`. The closed tuple contains per-run absolute paths and, in `vcd`, the run ID and nonce (RE:77–86). The amendment does not mention the permit. Three readings are possible: (a) the permit carries the exact closed tuple, so the validator should also compare against it and admission must compute the paths before creating them; (b) the permit carries only the fixed names and value; (c) the permit's "environment" means something unrelated. Each implies different validator inputs and refusal points. If the permit still encodes the pre-A-001 environment, the "single authority" claim does not hold.
- **Recommendation:** Add one sentence fixing the relation, for example: "The permit binds the fixed names/value and trace mode. The validator additionally requires per-run paths equal to the prepared `<child-env>` and requires the tuple's fixed part to equal the permit's." Also confirm that no permit schema change is needed, or record the change.

### A001-R2-D-05 — Major — "The receipt's direct-capture group binds" the witness only for receipts built from final-successor source; nothing rejects earlier schema-valid qualifications, yet Studio relies on them
- **Location:** RE:95 ("so the receipt's direct-capture group binds it … Studio … relies on the validator plus the native qualification of the identical table"); A-001:12 ("Final successor … replaces every earlier M0 qualification for downstream use"); A-001:37 ("The receipt's direct-capture roster (seven tests) and schema are unchanged"); VR:52, VR:97.
- **Evidence:** The receipt binds test names and counts plus `sourceFilesDigest` over runner and test sources (VR:52). So a final-successor receipt does imply the witness. A receipt from an interim commit, run with the inherited environment plus `DOTNET_EnableDiagnostics=0` (trigger M0-R1-01), has the same schema, the same roster names and the same counts. Package and enrollment validation (VR:93, VR:97) can find no difference, because nothing in the receipt, the trust record or enrollment encodes the A-001 environment. The statement that the final successor replaces earlier qualifications is procedural only. Studio's only runtime justification for not reading `/proc` is "native qualification of the identical table". For a package admitted from an earlier receipt, that qualification never happened.
- **Recommendation:** Pick one, keeping the cost minimal. (a) State in Basis and limits that the binding comes only from the operator's trust-record selection of a final-successor `sourceRevision`, and add an RV-T001/STV-T002 check that the selected trust entry's `sourceRevision` equals the recorded final successor. (b) Add a fixed receipt-visible marker, which is a schema change and must then be declared. Either way, reword "binds it" to state exactly what is bound.

### A001-R2-D-06 — Nit — Runtime witness comparison and coverage are not precise
- **Location:** RE:95.
- **Evidence and recommendation:**
  - "equals the validated tuple exactly" does not say whether order counts. `/proc/<pid>/environ` is NUL-separated `NAME=value` in execve order, and `dict(environment)` keeps the tuple order. Say "the NUL-separated sequence equals the sorted tuple, in order" or "as a set".
  - Note that `/proc/<pid>/environ` reflects only the environment at exec time, not later in-process changes. The witness therefore proves closure at launch only.
  - A reaped or zombie child yields empty content. Define that this is a witness failure, distinct from an early-exit classification.

### A001-R2-D-07 — Nit — Studio validation leaves `<child-env>` itself unchecked, ignores umask, and has a window before launch
- **Location:** RE:88, RE:93; PP:107–113.
- **Evidence and recommendation:**
  - The validator checks `home` and `tmp` but not `<child-env>` itself: its mode, owner, that it is not a symlink, and that it contains exactly `{home,tmp}`.
  - `mkdir(mode=0o700)` is subject to umask. Specify an explicit `chmod`, or state that a refusal on a nonstandard umask is intended.
  - `FixedProcessInstallation.launch()` calls `verify()` again, which hashes up to 128 pinned files of up to 256 MiB each, before `Popen`. That leaves a same-user window after validation. Record this as an accepted same-user limitation, or revalidate the directories inside the same bounded step. Also state that the tuple passed to `FixedProcessInstallation` is the very object that was validated.

### A001-R2-D-08 — Nit — Harness parent directories, cleanup of empty parents, and the "pre-existing" refusal case
- **Location:** RE:88–89; A-001:32, A-001:38.
- **Evidence and recommendation:**
  - Only "final components" are checked with `lstat`. `<build-dir>/child-env/` and `<qualificationId>/` are created non-exclusively for the second case, so a symlinked parent could relocate the directory, for example into `evidence/`. Require no-follow checks on every component under `<build-dir>`.
  - State whether empty `<qualificationId>` parents are removed.
  - Creation is exclusive, so the "pre-existing non-empty" refusal test must inject content after creation. Say so, so the test does not end up exercising only the `mkdir` failure.

### A001-R2-D-09 — Nit — `<provider staging root>` is undefined, and the relation to the command cwd is unstated
- **Location:** RE:90, RE:105, RE:203.
- **Evidence and recommendation:** Scripts and trace temporaries live in "the fresh private command staging directory" or "newly created private command cwd". It is not stated whether `<runId>/cpu/` is that cwd, which would put `child-env/` inside the child's cwd. Define the term and the layout. This also settles part of D-03.

### A001-R2-D-10 — Nit — Allowlist entries whose scope A-001 widens carry no A-001 annotation, and the refusal tests sit in a file owned by another task
- **Location:** `implementation-files.json` entries for `run.py`, `tests/test_direct_capture.py`, `providers/renode_verilator/execution.py`, `tests/contract/test_renode_verilator_preparation.py` (tasks STV-T002/T003) and `tests/integration/test_hardware_retention.py`; A-001:42.
- **Evidence and recommendation:**
  - `config/platform-compatibility.json` received an `amendment: "A-001"` scope note, but these five files did not. Their `reason` text does not mention child-environment work.
  - The `cpu-start` validator lives in `execution.py` (STV-T004), but its refusal tests are placed in a STV-T002/T003 preparation test file.
  - Annotate each widened entry with its A-001 scope. Move the refusal tests that assert "no child" to the STV-T004 lifecycle test file, or justify the placement.

### A001-R2-D-11 — Nit — Wording and history problems in the `baseline.md` edit
- **Location:** A-001:61–64; studio-002 `docs/implementation/baseline.md` lines 6–11, 15, 20, 23–25.
- **Evidence and recommendation:**
  - After the table row changes to the 024 candidate, the kept sentence "ADR-0034 records this successor admission" (line 20) points to a candidate that ADR-0034 did not admit. Change it to "the 7e6f91e3 maintenance successor".
  - The new row claims "Library/API/native source bytes … are unchanged from 7e6f91e3". The only check required is on the selected-file hashes (A-001:56). Either verify the broader claim at RV-T001 (diff over library and native source) or narrow the claim.
  - The rule "same commit as any `PLATFORM_REVISION` change, interim or final" was already broken by Studio commit 613fed7c, which moved the pin to ba3439a7 without changing `baseline.md`. State how that interim state is repaired, for example by the next commit, and record the checker's current failure.

### A001-R2-D-12 — Nit — The `test_model_roundtrip.py` edit needs helper changes beyond the stated "exactly"
- **Location:** A-001:54; studio-002 `tests/integration/test_model_roundtrip.py` lines 29–57.
- **Evidence and recommendation:** `identities()` returns only `{valid, semanticDigest, planDigest, codes}`, and `cli()` does not return its `mkdtemp` root. As a result, `diagnostic_sites(report)` cannot get per-diagnostic `pointer`/`location` for both tools, or make the CLI `location.source` relative, without changing helpers that other tests share, or without a second compile and CLI call. Say which approach is permitted. Also say whether "exactly the multiset" covers all diagnostic severities.
- Otherwise the edit is narrow and does not weaken the test: `mine == tool` stays universal, and only the one blueprint that is unresolved by design flips to invalid.

### A001-R2-D-13 — Nit — Contradictory allowlist wording in VR §7
- **Location:** VR:103 ("The package member count and allowlist (84 reviewed paths plus recorded amendment paths …) remain unchanged"); RE:128 uses different wording from the "exact" replacement text in A-001:26.
- **Recommendation:** Reword to "the package member count is unchanged, and the allowlist is the 84 reviewed paths plus recorded amendment paths". Use the identical phrase in both contracts.

## Checks that found no defect (for traceability)
- **Per-mode table:** 4 entries in `none`, 6 in `vcd`, sorted. `FixedProcessInstallation.launch` uses `env=dict(self.environment)` (PP:111), and `installation_digest` hashes the environment tuple (PP:82–85). This is consistent with the "launchDigest only, never installationDigest" rule (RE:86, RE:101).
- **M2 trace section:** RE:203 now defers to the subsection and keeps `XVERSE_TRACE_RUN_ID/NONCE` limited to `vcd`. The default "Absent mode defaults to none" is harmless because the closed environment always supplies the mode.
- **Private `TMPDIR` and `HOME`:** justified by E2/E3. The limits correctly say the probe is not the normative recipe and that `vcd` is unmeasured.
- **`check_platform_compatibility.py`:** `XDLAdapter.profile_schema_paths` lists the RTL schema seventh (studio-002 `xdl/__init__.py:65`), so appending the seventh `profile_namespaces` element matches `zip(..., strict=True)`. Classifying by path identity reproduces record 1 (`xverse_xdl/profiles/experiment-lite-v0.1.schema.json`), and index-3 `presentation_only` is unaffected. The old `path.relative_to(ROOT)` would raise for an SDK-packaged path, so the change is necessary. The scope string matches the else branch.
- **`test_profiles.py`:** the three edits target exactly line 19 (`== 7`), the `sources` dict (lines 279–287, needed for `set(sources)` equality at line 290) and line 306 (maturity). This matches the registry change in 613fed7c (`kind: "rtl-verification"`, maturity `prototype`). No other assertion is weakened.
- **Allowlist count:** 89 = 84 + 5 new Studio paths. There are no duplicate or incomplete entries, and `amendmentPolicy` is respected.

## Counts
Blocker: 0 · Major: 5 · Nit: 8
