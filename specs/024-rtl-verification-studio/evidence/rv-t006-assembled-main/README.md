# RV-T006 assembled main verification (2026-11-30)

The user-accepted platform head `2b229f9f5` (records-only successor of the presented head `1eff30a17`, a specs-only descendant of F `6b8c53671`) was merged into `main` (`5c9523ca3`) in an isolated detached worktree: merge `a0a14557f`, no conflicts. The merged tree equals F on every code path the candidate touched and equals the accepted head under `specs/024-rtl-verification-studio/`; no unaccepted DX commit is included. Five paths outside the 024 allowlist come from the baseline maintenance successor `7e6f91e38` (ancestor of F, newly reaching `main` with it).

Verification ran in that worktree with its own `.venv` (repository `uv.lock`, offline, plus pytest 8.4.2), under the A-002 E1/E2/E2a gate with `HOST-RESERVED` held. Run 1 counts (load1 max 7.75, no other-worktree process).

| Check | Result |
| --- | --- |
| SDK Linux selection (78 node IDs, `linux-regression-selection.json`) | 128 passed |
| `tests/test_rtl_verification_profile.py` | 72 passed |
| Native `run.py qualify --trace-mode none` + `package` | PASS; checks 2/6/10/2/7/8 |
| Native `run.py qualify --trace-mode vcd` + `package` | PASS; checks 2/6/10/2/7/8 + trace 8 |
| `examples/rtl-cosim/m55-apb3/tests/` (vcd build) | 56 passed, 0 skipped |
| Allowlist consistency (`scripts/idxcheck.py`) | 0 errors; hash pointer equal |
| Studio accepted head `2ff1bbaa` | head rule holds; SDK pin, compatibility config, lock and installed SDK all = F; F is an ancestor of `main`; checker `valid: true` |

Studio is not merged into its `main`; the accepted head is the local branch `accepted/002-hardware-verification-workbench` (`2ff1bbaa`). Structured record: `assembled-main.json`. Hashes: `SHA256SUMS`.
