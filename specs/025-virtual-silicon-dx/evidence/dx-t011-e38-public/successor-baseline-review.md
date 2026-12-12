# E-38 public release baseline review

This read-only review covers the public platform E-38 head `0d14a8aab78930da0b122478818d1d73848bd536` and the public Studio E-38 head `b4ce1fbb74ebbe003ecba1f61d271d69caea0121`. Both pull requests are drafts. The user authorized preparation of scoped successor branches and verification changes. Exact successor acceptance and public merges remain pending.

## Findings to resolve before acceptance

| ID | Finding | Evidence and correction required |
| --- | --- | --- |
| PUB-01 | Studio prerequisite branch drift | PR #23 contains Studio 002 at `f9c9950b40dc48f780d9de7386f8aa311fc49251`. Studio 002 descends from the pre-AEB Studio 001 publication base `00569aaef5bf5a52de5199cd6ffa947656af7989`, which descends from the PR #1 head. Studio #24 advanced #21 to `63de58840c809e8edac12e06134b548ce2542bac` with 40 additional AEB files. Merging either #22 or #23 with that head in isolation produced the same six conflicts. Use the clean pre-AEB lineage for the release and verify the prerequisite delta against public `main`. |
| PUB-02 | Hosted checkout lacks the formal preservation witness | E-38 case `test_bd01_formal_inventory_unchanged_and_sdk_pin_equals_the_base` calls `git merge-base --is-ancestor` for `12da4e9d2b0d07720a7459201f4e606edc991b73`. The hosted checkout could not resolve the commit and returned 128. Supply the ancestry for the exact check and retain the formal inventory comparison. |
| PUB-03 | Hosted Linux job lacks the DX test environment | E-38 ran with missing `DX_TEST_RUNTIME_BASE`, `DX_HDK` and `DX_PLATFORM_CONTRACTS`. The same job also needs the admitted 024 M2 reference bundle and the pinned Renode, Verilator integration, toolchain and sandbox inputs for live cases. Provision the Linux fixtures and pin their identities before running the DX and formal cohorts. |
| PUB-04 | Studio baseline regression remains unresolved | Studio #22 and #23 share nine failed node IDs across API capabilities, diagnostics, preflight, communication projection, ownership handoff, live target and pause tests. Diagnose these on the exact Studio 001 and 002 prerequisites and give each failure an evidence-backed disposition. The E-38 acceptance names one exception, A2-K5, at its measured signature. |
| PUB-05 | Platform hosted coverage is limited to the documentation build | The platform head passed the Documentation website workflow. Re-run the accepted platform regression and HDK rebuild on the assembled platform candidate, then verify the paired Studio Linux release against that assembly. |

The six conflicts in PUB-01 are `config/platform-compatibility.json`, `services/studio-api/src/xverse_studio/host/launcher.py`, `services/studio-api/src/xverse_studio/xdl/examples.py`, `specs/001-industry-agnostic-studio/tasks.md`, `specs/001-industry-agnostic-studio/traceability.json`, and `tests/integration/test_project_import.py`. A no-commit merge of the pre-AEB base with #22 had zero conflicts. The isolated comparisons used Git 2.34.1.

Hosted references and identities:

- [Studio 002 native job](https://github.com/The-Xverse/xverse-studio/actions/runs/47307167683/job/144953009864), log SHA-256 `91a75a41c3e5c1443ae595da566e1848f6042b8723488937ec95f7d730f4e234`.
- [Studio E-38 native job](https://github.com/The-Xverse/xverse-studio/actions/runs/47307169651/job/144953017045), log SHA-256 `c8aeb7d20444863704a1715c0a4b17596f3a79f04d80f40c2f52874965b5bfdd`. The run reported 17 failures, 432 setup errors, 1,898 passes, and 431 skips.
- [Platform documentation job](https://github.com/The-Xverse/xverse-platform/actions/runs/47306176148/job/144949636182).

The public Studio SDK pin is platform 024 `e1d5e77e00614b332c0e488be00c1c697233c968`. The recorded public formal implementation digest is `sha256:1f9903ad095cb38ab70db3e400ee61a1e9fcdf6b481e3efe8a7d56537f4f069a`. Its transition calls for normal formal re-enrollment and a fresh preflight. Qualify and present the exact successor for acceptance. Retain the A2-K5 exception, unsupported `stepWithPendingIrq`, Windows verification hold, and DX5–DX7 deferral.
