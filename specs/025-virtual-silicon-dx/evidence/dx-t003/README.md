# DX-T003 evidence — platform rebase, HDK builder, sample workspace

**Status:** task-local evidence for the exact candidate below. No acceptance case is closed and no
user acceptance is implied; DX-T003 awaits the independent post-implementation review. Product
maturity: prototype. Source inspection is not runtime evidence; the commands below are.

Authority: user instruction of 2026-11-28 ("implement everything autonomously, make your own
decisions, don't ask me"). Decisions and deviations are recorded here and in the commit message of
`49ea21868`. Model: Claude Opus 5.5 (the task recommendation was Sol/high; no model switch occurred).

## 1. Identity

| Item | Value |
| --- | --- |
| Platform DX branch before step 0 | `3f6fe014d10edb87d89cd1caaf8531aeb8c2c749` |
| Platform base (`feature/024` head at the start of DX-T003) | `67ae3c52b3e986f7171371558a5de54330bb1a1f` |
| Platform DX branch after rebase | `d4a97f97695bcb5f89ac0baab2f79224b3c6652d` (11 commits, no conflicts) |
| DX-T003 code commit (final for every `HDK:`/`HDKT:` file) | `49ea21868d21a26cfe34498df588156be952ceb4` |
| Studio DX branch before step 0 | `42778e4e3f8e378929b862ed543b6de9621fadb1` |
| Studio base | `ed193be7bfc261cb9b9dd70bedd66e8786f447ed` (records M1 code `d2f11311…`) |
| Studio DX branch after rebase | `b0549f38b9eb3f97797cf1f7ae6fab2ffbde82c7` (6 commits, no conflicts); step-0 regression ran on this revision; records commit `edc92ca0` (traceability only) follows |
| Dirty-diff digest | none: every recorded command ran on a clean tracked tree (`git status --porcelain` empty before and after) |
| Built HDK | `build/virtual-hdk/m55-apb3-reference-hdk-1.0.0/` (git-ignored, not committed); `hdkManifestDigest` `sha256:48289c8459bfe6137e3d2ea7e20dca6e665288f6a36248992ddd1b37a5f1502e`; manifest `platformRevision` = `49ea21868…` |
| Trust candidate | `build/virtual-hdk/m55-apb3-reference-hdk-1.0.0.trust-candidate.json`, SHA-256 `aab865721ac4fe3d22ffe3d3767c17730694ccf5d6ebd1746f592a047546788a` |
| Copies retained here | `hdk/hdk-manifest.json`, `hdk/m55-apb3-reference-hdk-1.0.0.trust-candidate.json` (byte copies) |

Base movement observed during DX-T003 (not adopted): `feature/024` advanced at 16:54 UTC to
`7b8234674ff04325be0e7ac14a2e2393cac2b241` (proposed amendment A-002 successor 2), changing only
`specs/024-rtl-verification-studio/egm/amendments/**`; the task fixes the base as the head at the
start of DX-T003, and `design.md` §3.1–§3.2 are unaffected (no `src/`, `xdl/`, `examples/` or Studio
change). `feature/002` is at `0a00ba6614c1f945921229f518c95dfb7e07c31a` (unaccepted STV-T007 M2
commits); per the task and `design.md` §3.1 M2 is adopted only at DX-T010 step 0.

## 2. Results

| ID | What | Result |
| --- | --- | --- |
| `p0` | step 0: 024 SDK selection (78 node IDs) + `examples/rtl-cosim/m55-apb3/tests` | 184 passed, 0 failed, 0 skipped (136 subtests) |
| `s0` | step 0: 024 Studio selection (81 node IDs; Windows exclusions not selected) + the five 024 M1 Studio test files | 402 passed, 1 failed, 0 skipped; the failure is the known base failure recorded by 024 amendment A-002 as signature A2-K5 (`tests/integration/test_preflight.py::test_ready_preflight_advertises_independent_facts_and_exact_frozen_plan`, extra key `observations`); DX changes no Studio code |
| `b0` | step 0: browser part of R-1, `tests/e2e/hardware-verification.spec.ts` (after `npm ci`, `npm run build`) | 13 passed, 0 skipped (`commands/b0.browser-report.json`) |
| `t3sw` | T3-1…T3-12, SW-1…SW-4 on clean `49ea21868` | 16 passed, 0 failed, 0 skipped |
| `hdk-build` | builder on clean `49ea21868` | exit 0, digest above |
| `boundary-diff` | `git diff --exit-code 67ae3c52b… -- examples/rtl-cosim/m55-apb3 xdl src` | exit 0, empty output |
| `info-profile-test` | informational, outside R-1: `tests/test_rtl_verification_profile.py` | 71 passed, 1 failed (pre-existing at the base, see §5) |

Per-command argv, working-directory role, environment additions, timestamps, timeout/cancel
status, exit status and bounded sanitized stdout/stderr (original and retained sizes/SHA-256) are in
`evidence-manifest.json` and `commands/`. Superseded attempts are retained and labelled; they do not
support any claim. Before the recorded `t3sw` run the same 16 cases were also run once, unrecorded,
directly after the commit (16 passed).

## 3. Environment and tools

Linux 6.8.0-149-generic x86_64; `${VSDX_ROOT}/env.sh` sourced (pinned PATH, `PYTHONPATH` unset,
`TMPDIR` on the build disk, `PYTEST_DISABLE_PLUGIN_AUTOLOAD=1`, `RENODE_ROOT`, `RVI_ROOT`,
`RTL_BUNDLE` = `${PLATFORM_WT}/build/rtl-verification/bundles/m0-final`, `RTL_TRUST_CANDIDATE`).
Added for DX-T003 tests: `VERILATOR_SRC=${VSDX_ROOT}/src/verilator-5.032` (`env.sh` does not export it).

`tool-identity.json` lists versions and executable SHA-256 values: Python 3.13.13, pytest 9.0.2,
jsonschema 4.26.0, Arm GNU Toolchain 14.2.Rel1 (gcc 14.2.1, nm 2.43.1), CMake 3.31.6, git 2.34.1,
uv 0.12.17, ninja 1.10.1, Renode apphost `822209a2…` (1.17.0). Input pins: bundle manifest
`bd16d028…`, `libVtop.so` `d0849549…`, formal trust candidate `fa831827…` (`sources.md` §3).

## 4. Decisions and deviations

Deviations (minimal, intent-preserving; listed for a later 025 amendment):

- **DX-T003-D1** — `firmware-probe-delay` does not contain `dx_probe_irq_pending`. SW-4 requires
  that hook only in `firmware-probe`, while `debug-session.md` PA-05 describes probe-delay as
  "identical to the probe build plus a delay loop". SW-4 is the executable assertion; PA-05 uses
  only the first-phase `P_delay`, which is unchanged (same masked IRQ phase, same outputs).
- **DX-T003-D2** — T3-6/T3-10 create the temporary worktree with `git worktree add --no-checkout
  --detach <tmp> HEAD`, then `read-tree HEAD` and `checkout -- examples/rtl-cosim/virtual-hdk`,
  instead of a full checkout. A full checkout is 3.5 GB / 205 142 files and did not fit the build disk
  (≤ 1 GB free at the time). The builder's clean-tree check covers exactly the HDK directory, which is
  fully present; T3-10 commits with `git commit -- <file>` so the commit keeps the complete HEAD tree.
- **DX-T003-D3** — the step-0 SDK selection needs the native helper
  `xverse_maestro_public_native_exchange`; configuring the platform requires
  `XVERSE_XCOM_T025_TEST_TOOLCHAIN`, for which no admitted prefix exists on this host, so the host
  GTest (`/usr/lib/x86_64-linux-gnu/cmake/GTest`, prefix `/`) was used. The helper is a test artifact
  only. The native m55-apb3 tests used the 024 worktree's existing build
  (`XVERSE_RTL_BUILD_DIR=${PLATFORM_WT}/build/rtl-verification`, read-only; the 024 worktree stayed
  clean) because `examples/rtl-cosim/m55-apb3` is byte-identical to the base.

Decisions inside the specification's freedom:

- ELF outputs are `build/firmware-<v1|v2|probe|probe-live-irq|probe-delay>.elf` (the names DX-T009
  L-07/L-12 use).
- `LICENSE-NOTICES.md` has no preamble; each section is `## <component>`, `License: <expr>`, then the
  source text byte for byte. The Verilator text is `LICENSE` + `----\n` + `Artistic` = 16 730 bytes
  (`hdk.md` §6.4 says "16 726 B incl. separator"; the byte-exact rule decides). Total 30 805 bytes.
  All four sources state the expected licenses (no discrepancy to stop on).
- `ip_wait_done` counts every `STATUS` read including the one that observes `DONE` (`P ≥ 1`).
- Header macro names taken literally (`REG_ID`, `IP_START`, …); `xverse_ref_ip.h` includes
  `<stdint.h>` for the mailbox typedef.
- `.vscode/tasks.json` is the specified JSON followed by one LF.
- Builder: also refuses (`HDK_USAGE`) an `hdkId`/version whose `trustId` would violate the trust
  schema; runtime-closure rule violations map to `HDK_RUNTIME_MISMATCH`, OS errors to `HDK_IO`; the
  trust candidate is pretty-printed sorted JSON (the manifest is canonical as required).
- Step 0 used the head of `feature/024` at the start of DX-T003 (`67ae3c52b`), and Studio
  `ed193be7` (M2 work excluded until DX-T010).

## 5. Review observations and open issues (recorded, not repaired in this pass)

Self-review of the builder (read-only, before the independent review):

- RV-1: the final `rename` cannot use `RENAME_NOREPLACE` from the standard library; a concurrently
  created empty output directory between the re-check and the rename would be replaced. Single-user
  host; residual.
- RV-2: HDK sources are read after the `git status` check (TOCTOU on the operator's own tree).
- RV-3: step 2 verifies listed members only; it does not check the bundle manifest's
  `schemaVersion`/`contractRef` (not required by `hdk.md` §6.2; Studio enrollment re-binds provenance).

Specification issues for amendment (outside DX-T003's files):

- OI-A: R-1 (`tasks.md` DX-T009) names `examples/rtl-cosim/virtual-hdk/m55-apb3/tests`, but the HDK
  tests live in `examples/rtl-cosim/virtual-hdk/tests/` (`HDKT:`).
- OI-B: PA-03 and PA-08 break at `dx_probe_irq_armed`, which by SW-4 exists only in
  `firmware-probe-live-irq`; DX-T006 must use that ELF for them (PA-08 says "probe ELF").
- OI-C: `tests/test_rtl_verification_profile.py::test_reset_sequence_matches_pinned_integration_library_and_fixture`
  fails at the 024 base (its inputs are identical to `67ae3c52b`; the assertion
  `bus->prst = &top.rst;` no longer matches `sim/renode_adapter.cpp`). Outside R-1; reported to 024.
- OI-D: superseded attempts were disturbed by build-disk exhaustion caused by concurrent workloads;
  the raw logs of platform attempt 1 were not retained.
- OI-E: `env.sh` does not export `VERILATOR_SRC`, `DX_HDK`, `DX_HDK_TRUST`, `DX_BWRAP`,
  `DX_PLATFORM_CONTRACTS`, `DX_SAMPLE_WORKSPACE`; DX-T004 needs a test environment file that does.

## 6. Files

`SHA256SUMS` covers every other file in this directory.
