# RV-T005 successor r1 implementation review, round 2 (independent, read-only)

- **Date:** 2026-11-28
- **Reviewer role:** independent implementation reviewer with no prior context. I modified no repository file. This report is the only file I wrote.
- **Worktree / branch:** `${VSDX_ROOT}/worktrees/platform-024`, `feature/024-rtl-verification-studio`, HEAD `ba3a006c2`.
- **Under review:** code `f9a3f9565`, provenance `694a18dea`, evidence `ba3a006c2` (`evidence/rv-t005-m2-vcd-qualification-r1/` plus `rv-t005-m2-vcd-qualification/SUPERSEDED.md`). The diff `97bc52dd8..ba3a006c2` was read together with amendment commit `97bc52dd8` (A-004 and its contract edits) and with `fb5b95a3a..ba3a006c2 -- examples/` for context.
- **Normative text read:** `design_draft.md` §5, §9, §11 (RV-T005), §12; `contracts/runtime-and-evidence.md` (A-001 closed environment, M2 trace §206–220 with the A-003/A-004 text); `contracts/verification-receipt.md` l.79; `contracts/build-receipt.md` l.32; `egm/amendments/A-003.md`, `A-004.md`; `implementation-files.json`; AGENTS.md; the round-1 review `rv-t005-review-round1.md`.
- **Executed.** All writes went only under the gitignored `build/` and my scratchpad.
  1. `source env.sh; PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m pytest -q -p no:cacheprovider examples/rtl-cosim/m55-apb3/tests/` (directory order) → **56 passed in 90.87 s**, exit 0. In round 1 the same command gave 4 failed.
  2. Afterwards: `git status --porcelain --untracked-files=all` was empty, `build/rtl-verification/child-env/` was empty, `$RENODE_ROOT` had no `trace.vcd*`, `trace-status.json*` or `run.resc`, and no stray child process remained.
  3. I ran scripted checks of the retention manifest, the candidate manifest identities, the provenance inventory and the sanitization (results under Verified).

## Repair verdicts for the round-1 findings

| ID | Verdict | Basis |
|---|---|---|
| R5-01 (Major) | **Repaired** | `renode_adapter.cpp:94–101` derives the runtime root as `dirname(realpath("/proc/self/exe"))`. That is independent of the cwd and is the pinned apphost `$RENODE_ROOT/renode`, an ELF at the root of the runtime closure. `:136` refuses any directory whose `realpath` differs from itself, which covers a symlink in any component, `..`, `.` and `//`. `:138` refuses a directory equal to the root or inside it, using a component-boundary prefix on canonical paths. `:141–145` adds an inode inequality and keeps the owner, `run.resc` and `capture.py` checks. The cwd comparison is gone. Tests (`test_trace_bounds.py:349–373`) cover a nested directory, a directory equal to the root and a symlinked component, each against a copied-interpreter fake root, plus a positive control with the same interpreter. Each refusal returns code 5 and creates no `trace*` file. Residuals, not findings: the `realpath` check and the later `open` leave a same-uid TOCTOU window on intermediate components; the root identification is proven natively only in the positive direction, because a native negative case would have to write into `$RENODE_ROOT`; the contract does not state the two new rules (R5R2-03). |
| R5-02 (Major) | **Resolved by A-004** (author decision; still awaits user acceptance) | The cap is unchanged. The vcd build receipt (`run.py:2363–2370`, retained `vcd/bundle/build-receipt.json`) now discloses `partial`/`cycle-cap` and that the second snapshot's reads lie beyond the cap. The contract at l.208 says the same. The limitation strings are 7 entries, each ≤ 533 characters, within build-receipt.md l.32. |
| R5-03 (Major) | **Repaired** | `:645–646` returns 6 before any other action unless `getenv("XVERSE_TRACE_PROBE")` equals `"1"`. `XVERSE_TRACE_PROBE` appears nowhere in `run.py`, so the A-001 builder and validator keep exactly 4 and 6 names. The probe now locates its directory through `open_command_directory()` (`:654`), so it inherits every A-003/R5-01 check, and the test asserts that nothing is written to the probe's cwd (`test_trace_bounds.py:118`). The refusal is tested (`probe-not-enabled`, code 6, only the two command files present). The symbol is declared in contract l.208, A-004 and the vcd limitation text. Caps stay caller-selected, as A-004 allows. One side effect is recorded as R5R2-01. |
| R5-04 (Major) | **Repaired** | `run.py:1283–1298`, `:1713–1724`: `run_direct_case` saves the subreaper state with `PR_GET_CHILD_SUBREAPER` (37), sets it, and restores it in `finally`. `_run_direct_case` keeps the `own_children()` precondition. `test_runner.py:153–166` also reaps an orphan re-parented to the test process (`waitpid` only reaps the process's own children; `ChildProcessError` is handled). The directory-order run passes for me (56/56) and in the retained evidence (`commands/c5`, 56/56). The evidence-order run is also retained (`c6`). |
| R5-05 (Nit) | **Repaired** | `test_direct_capture.py:109–122` `assert_normal_reference_trace` requires exactly `partial`/`cycle-cap`, `lastCycle == "110000"`, `lastObservedCycle > 110000` and last timestamp 110 000 000. It is used at all four native sites: the direct-capture roster, `test_repeated_close`, `test_trace_disabled_equivalence` and `test_malformed_close_command`. |
| R5-06 (Nit) | **Repaired** | `~Session` (`:510–513`) clears the global only when it names itself. `start()` returns early once it has started (`:356–357`). A repeated `Init()` skips `open_command_directory()` while a session exists (`:608`), so no descriptor leaks. Residual: if the first `Init()` was refused and a later one succeeds, a session would start mid-run. Renode calls `Init()` once, so this is not a finding. |
| R5-07 / R5-10 / R5-11 (Nit) | **Resolved in the contract** (`97bc52dd8`, l.100 and l.208) | The text matches the code. A1I-05: `sharedTmpEscape` null with `RTL_INSPECTION_UNAVAILABLE` when the check errors. A1I-06: a 65th entry or more than 32 MiB counts as truncated, with lazy listing. The path grammar `^[A-Za-z0-9_./-]+$` disables only the trace. A sideband write without a session is an ordinary reserved write (`:537`). The grammar text omits the `//`, `/./` and `/../` rejections and the new symlink rule (R5R2-03). |
| R5-08 (Nit) | **Acceptable** | The new cross-task edit `tests/test_runner.py` is allowlisted (tasks RV-T002 and RV-T004). It is confined to R5-04 isolation and attributed in the `f9a3f9565` message and the manifest's `reviewFindings.R5-08`. No path outside `implementation-files.json` changed. The traceability record is still pending with the orchestrator. |
| R5-09 / R5-12 (Nit) | **Open (records/acceptance)** | These are orchestrator items, deliberately deferred. `SUPERSEDED.md` now notes that RV-T005-D1 is resolved by A-003, which addresses the evidence half of R5-09. A-003 and A-004 remain author decisions to present to the user. |

## New findings

### R5R2-01 — Nit — The probe's "status published before close" observation became vacuous after the R5-03 repair

- **Location:** `examples/rtl-cosim/m55-apb3/sim/renode_adapter.cpp:687`; `tests/test_trace_bounds.py:111`, `:384`.
- **Evidence:**
  - `out[3] = ::access(trace::kStatusFinal, F_OK)` resolves `trace-status.json` against the process cwd.
  - Since r1, the probe writes its trace through the command-directory descriptor `<work>/cwd`, while its process cwd is `<work>` (`cwd=work`, `:111`). The test also asserts that no `trace*` file ever appears in `<work>` (`:118`).
  - `out[3]` is therefore always 0, so `assertEqual(result["statusBeforeClose"], 0)` can no longer fail. The retained `malformed-close/` tree confirms the layout: the status is in `cwd/`, not in the probe's cwd.
  - The property is still covered indirectly. `assert_complete(result, total + PROBE_MALFORMED_CYCLES)` would fail if a malformed write had closed the trace, because dumps would stop and the idempotent final close would keep the early, lower `lastCycle`.
- **Repair:** use `::faccessat(directory, trace::kStatusFinal, F_OK, AT_SYMLINK_NOFOLLOW)` with the probe's directory descriptor. This changes the trust-bound model bytes, so it needs a successor and requalification. If the repair is deferred, record the redundancy as a known limitation of the trace group.

### R5R2-02 — Nit — A copied host interpreter binary was retained and text-sanitized into a corrupt ELF, contrary to the stated transformation

- **Location:** `evidence/rv-t005-m2-vcd-qualification-r1/vcd/qualification/direct/probe-directory-refusals/fake-runtime-root/python3`; its `retention-manifest.json` entry (`"sanitized": true`, original 17672 bytes `sha256:9907c621…`, retained 17664 bytes `sha256:a2c612d2…`).
- **Evidence:**
  - The file is the test's copy of the host Python launcher, an ELF of about 17 KB. The prefix sanitizer rewrote its embedded RPATH, so the retained file is 8 bytes shorter and `file` reports "missing section headers".
  - It still carries host build details: a pyenv version path and a `/tmp/python-build.<timestamp>.<pid>` directory. No user name or volume UUID remains.
  - The manifest's `portableTransformation` and the retention `transformation` both say "Binary copies … are omitted with their original size/hash". This is the only ELF in either RV-T005 evidence tree.
  - The hashes are self-consistent, so this is not an integrity failure. The retained file, however, is neither the original nor a valid executable, and a third-party binary (modified) is now committed.
- **Repair:** in the next evidence successor, move the entry to `omitted` with a reason such as "copied host interpreter (test fixture)" and its original size and hash, and delete the retained file. Optionally have the retention tool refuse to text-sanitize any file with an ELF or other binary magic.

### R5R2-03 — Nit — The r1 directory rules are stricter than the contract and A-003 text, and the runtime-root definition is unstated

- **Location:** `renode_adapter.cpp:94–101`, `:136–138` versus `contracts/runtime-and-evidence.md:208` and `egm/amendments/A-003.md`.
- **Evidence:**
  - The code now also disables tracing when any component of the command-directory path is a symlink, because `realpath` must equal the path. That is a common host situation, for example a data root under a symlinked home or `/tmp`.
  - The code defines "the Renode runtime root" as the directory of `realpath(/proc/self/exe)`. The contract states only the character grammar and "not inside the Renode runtime root". Studio therefore cannot predict the symlink refusal (the same class as R5-10).
  - The derivation is valid only for the pinned apphost layout. Under a `dotnet` or `mono` host, `/proc/self/exe` would name the host runtime instead.
  - The rules are recorded only in the evidence manifest's `amendments.A-003` note and the commit message.
- **Repair:** make a docs-only contract/A-003 note covering four points: the runtime root as defined above, valid for the pinned apphost; the symlink-free (canonical) path requirement; the `//`, `/./` and `/../` rejections; and the fact that each of these only disables tracing. Studio preflight (STV-T007) should canonicalize or refuse the staging path accordingly.

## Verified (no finding)

- **No M0/A-001 regression.**
  - none: six groups, 23 supplementary regression cases. vcd: seven groups ending in `trace` (8/8 tests; `trace.stderr.log` lists the eight roster tests "ok").
  - Directory-order pytest passes 56/56 with none skipped. The closed-environment names are unchanged.
  - The trace-off recipe still compiles no trace code. The none and vcd seven-word captures are asserted equal (`test_trace_disabled_equivalence`).
- **Trace cap and truncation are unchanged.** Constants are at `:42–43`. The sink, commit, cycle-cap and status code are untouched except the `m_started` guard. The byte-cap, below-header/dump, exact-boundary, write-failure (RLIMIT_FSIZE), cancel-before-close and repeated-close probes pass against the r1 model.
- **Probe gate:** the gate is checked before any state is touched or any file is created. The `model`/`session` refusal (code 3) and the mode/metadata refusals (code 2) still run before any directory is opened.
- **Provenance `694a18dea`:** only `reference-provenance.json` changed. `successorRevision` and all 27 `sourceRevision` entries name `f9a3f9565`. Every size and SHA-256 equals the blob at `f9a3f9565`, and every tracked fixture file except the provenance file itself is inventoried. `examples/` is unchanged from `694a18dea` to `ba3a006c2`.
- **Evidence completeness and hashes:**
  - Retained files: all 498 manifest entries exist with matching retained size and hash. Only the two manifests are unlisted.
  - Originals: 486 of 498 originals still exist under `build/` and all match their recorded hashes. All 252 omitted originals exist and match.
  - The retained `poll-and-irq/trace.vcd.xz` decompresses to its original digest.
  - Receipts: the verification receipts (`1f808055…` none, `f2f23bfb…` vcd), build receipts, bundle manifests and trust candidates equal the manifest identities. Both receipts carry `sourceRevision 694a18dea…` and the matching `traceCapability`.
  - Command records: six records (qualify/package for none and vcd, plus two pytest orders) with argv, exit 0, timing and retained log hashes. The clean-tree checks and the aborted attempt are disclosed.
  - `SUPERSEDED.md` leaves the first evidence unedited and marks the `m2-none`/`m2-vcd` bundles as not to be enrolled.
- **Sanitization:** no `/media/`, `/home/`, user name, volume UUID or `/proc/<pid>` string appears in the r1 tree. The one exception is the binary described in R5R2-02, which holds only pyenv and build-tmp details.
- **A-004 conformance:** item 1 (cap kept, limitation text, exact assertions), item 2 (the gate) and item 3 (contract notes) are all implemented as written.
- **A-003 conformance:** the directory comes only from the last argv element, never from the cwd. The adapter checks owner, `run.resc`/`capture.py` and "not inside the runtime root", and otherwise creates no file.
- **Allowlist:** the six changed non-spec paths are all in `implementation-files.json`. `run.py` and `renode_adapter.cpp` list RV-T005, and `test_trace_bounds.py` is RV-T005-owned. `test_direct_capture.py` and `test_runner.py` are RV-T004-owned. Those edits are confined to trace assertions and R5-04 isolation and are attributed, so they are acceptable.

## Counts

- Blocker: 0
- Major: 0
- Nit: 3 (R5R2-01, R5R2-02, R5R2-03)
- Round-1 dispositions:
  - Repaired: R5-01, R5-03, R5-04, R5-05, R5-06.
  - Resolved by amendment or contract text: R5-02, R5-07, R5-10, R5-11.
  - Acceptable: R5-08.
  - Open as orchestrator records/acceptance items: R5-09, R5-12.
