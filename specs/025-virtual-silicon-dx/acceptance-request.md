# Virtual Silicon DX acceptance request (platform 025 / Studio 003)

Please accept the exact local pair below with the stated residuals and ratify E-1 through E-36b, or identify the changes required before acceptance. The decision must explicitly cover the A2-K5 exception for DX4, the unsupported pause mode and the E-32 (10) process deviation. Studio main lineage is a separate decision.

## Exact revisions and evidence

| Repository | Tested on 2026-12-02 | Presented for acceptance |
| --- | --- | --- |
| Studio | `ac13e8d72f6d12d5362f4bf0ced1266468cc5f85` | `26e7b033a6daea98fdf62f3ea5fb478c2cff548e` |
| Platform | `677f0ce5ef39a485c4349b1d682f4b3a1d3a11e2` | The local platform commit that introduces this file. Resolve it with `git log -1 --diff-filter=A --format=%H -- specs/025-virtual-silicon-dx/acceptance-request.md`. |

Both presented heads descend from the exact clean revisions captured before and after the count. The later Studio changes are the committed evidence and companion task and trace records. The later platform changes are the review, task and trace records and this request. The Studio SDK resolves `xverse-xdl` 0.4.0 at `6b8c536715af8a978615fcfba9638855fc137e21`. The accepted 024 formal bundle and DX HDK 1.1.0 have distinct identities retained with the run.

- Studio evidence commit `21025302b3f8a92c87d861491346a750626ce1a9`, directory `evidence/studio/003-virtual-silicon-dx/dx-t011-r2/`. All 210 manifest entries match their committed Git blobs. The adjacent tracked check covers the earlier counted bundles as well.
- Platform review commit `1cf58dcf913dc463a4ea7929a9480862f3b1d85c`. [Final read-only review](review.md#dx-t011-final-read-only-review-of-r2).
- Studio release and rollback guide at `docs/implementation/VIRTUAL_SILICON_DX_GUIDE.md`. The final run and review cover the Linux x86_64 reference configuration.

| Final check | Observed result |
| --- | --- |
| Studio regression | 1,237 passed, one failed (A2-K5), zero errors and skips. The listener fixture, SIGTERM regression and embedded PA-08 passed. |
| Platform and browser | 207 platform cases and 30 browser cases passed. |
| Live | L-01, L-16b, L-12, L-17, L-07 and L-11h passed. JU-11 recorded two passing assessments, including the case that expected a firmware failure. |
| Pause and host | Three identical eight-case PA attempts. All eight attempt windows were valid. The replayed audit returned zero findings from 715 samples. Peak one-minute load was 4.76. NS-22 recorded a 3.896 s median over ten runs. The reservation was released with zero run survivors. |

DX-AC01–08, DX-AC10–15, DX-AC16b/c and DX-AC17 have passing witnesses. DX-AC16e's evidence, review and request are recorded. DX-AC16a remains FAIL. DX-AC16f has the guide, final count and request, and its all-pass criterion remains unmet. Windows is recorded as NOT_RUN for DX-AC16d under ADR-0069.

## Scope for ratification

The decisions and their affected requirements and contracts are recorded in [sources.md §8](sources.md#8-contract-errata-after-the-closing-rule). File actions and amendments are in [implementation-files.json](implementation-files.json).

| Errata | Decision scope |
| --- | --- |
| E-1–E-3 | HDK builder source binding, Verilator notices and runtime root naming. |
| E-4–E-8 | Plain Studio routes, sign-in test semantics, local credential persistence, record-store failures and signals. |
| E-9–E-15 | Shared test support, native probe selection and evidence boundaries, Renode packets, staging, sandbox constraints, launcher and retention repairs, provider lifecycle and runtime roots. |
| E-16–E-19 | Firmware pruning, one-use browser sign-in, frontend isolation, local-client identity and connection binding. |
| E-20–E-26 | IDE and retarget semantics, session panel and deep links, admission, credential cleanup, recoverable writes, tests and file actions. |
| E-27–E-29 | Live procedures and regression selection, tool admission, measured pause procedure, usable visual witnesses and acceptance evidence. |
| E-30–E-32 | Numeric host gate, process isolation, forwarder and debugger decisions, visual revisions and evidence corrections. |
| E-33–E-35 | Accepted 024 M2 baseline, HDK 1.1.0, formal JUnit, candidate regression, run windows and retry caps, cleanup, evidence and visual repairs. |
| E-36, E-36a and E-36b | Release and rollback guide, carried DX-T010 and visual findings, allowlist and abort ownership, deferred cancellation through restoration and the JUnit write, listener attribution and startup diagnostics. |

## Residuals for decision

1. **A2-K5 and the DX4 exception.** The extra `observations` readiness fact fails `test_ready_preflight_advertises_independent_facts_and_exact_frozen_plan`. The 024 M2 decision accepted that signature for its own candidate. Accepting DX4 requires an explicit exception to DX-AC16f's all-pass criterion for this exact DX pair. The measured result remains a failure.
2. **DX-AC09 unsupported mode.** `stepWithPendingIrq` recorded zero handler entries in 400 steps on the reference profile. Breakpoint halt, instruction step and pending-IRQ halt have qualifying witnesses. Give explicit disposition to the unsupported mode.
3. **E-32 (10) process deviation.** Studio `b15a5006` changed `cli/ide.py` and `test_dx_ide_templates.py` for the timeout before the corresponding DX-T009 allowlist amendment was recorded. Ratify the amendment and explicitly dispose of the order deviation.
4. **Historical verification limits.** The r1 Studio PA-08 session failed before readiness with its cause unestablished. It passed three diagnostic repeats and the final full Studio count. The origin of two homepage requests in the r1 listener test remains unconfirmed. The first DX-T011 bundle retains a 16-second host sample interval. The longest interval in r2 was 11 seconds. The earlier load-only PA-07 and platform-owner failures remain historical observations with undetermined cause. The retained evidence bytes also include the whitespace findings recorded in the review. The accepted 024 test `test_checkout_baseline_undetermined_is_explicit_never_invented` can leave its Git index byte unchanged when the last byte already equals zero, approximately 1 in 256 assuming a uniform hash byte. It passed in r2.
5. **Qualified operating limits.** The recorded host gate requires one- and five-minute load at most 6.0 at each part's start. A sampled one-minute load above 8.0, a foreign run or a conflicting reservation invalidates the attempt under the recorded gate. The startup budget is 10 s and GDB `remotetimeout` is 30 s. The guide and evidence record the Linux, VS Code and extension versions, reference Cortex-M55/APB3 scope, formal disposable-root fence, CLI-session residual after an unclean rollback, RAM execution admission, Renode diagnostics and notices.

## Integration after explicit acceptance

1. Record the decision on the presented heads, the errata and each residual. Platform `main` was observed at `f6313b42639766540e73a7ed113c77ed52203ec1`. Bring the exact accepted platform head into the canonical local repository and resolve and verify the assembled platform in an isolated worktree. Preserve existing local files and exclude unaccepted candidate tasks. Record the resulting main commit and verification.
2. Separately decide whether Studio `main` may adopt the already accepted Studio 002 lineage through `2ff1bbaab28df523eb2ef686c3ec1318f0fe23a6` as part of Studio 003 integration. The presented Studio feature descends from that accepted commit. Studio `main` at `9b1d5fe0772feb8bf6110eae5eddb2c1d393588d` precedes it. Verify the assembled Studio, platform, browser and live qualification under the recorded gates when their required main heads are assembled.
3. Keep integration local. Any push or publication needs its own user instruction.
