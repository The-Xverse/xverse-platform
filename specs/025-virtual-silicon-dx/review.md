# DX-T011 final read-only review, pass 1

Reviewed the counted Studio candidate `a986b7e8a96eddfd6502e667de8679a0ba883587`, platform candidate `c30ff1b29de9c6860d9abdfb8e20ad9408873ab4`, and Studio evidence commit `918cdbb2afae9f392623f4f0a7f747175f48db40`. This was a fresh read-only pass separate from implementation and assembly. It inspected the candidate changes, allowlist, release guide, contracts, prior dispositions and committed witnesses. A controlled signal probe ran with temporary fixtures in scratch. No candidate files or counted evidence changed during review.

## Findings

| ID | Severity | Observation and disposition |
| --- | --- | --- |
| DX11-R1-01 | Major | A real SIGTERM delivered after `cmd_test` leaves its execution handler and before it enters the restore/report section jumps to the outer CLI handler. It exits 5 with `DX_CANCELLED`, without restoring modified Scenario leaves or writing JUnit. A read-only probe on the exact candidate patched only the formal operations in memory, recorded two case mutations, and used a Python trace callback to deliver SIGTERM as the interpreter reached the `def settle` line (2318). Result: `restoreCalled=false`, `junitExists=false`. The current E-36 regression raises inside `restore_leaves` with the settle loop already guarding the call and does not cover this original transition. This leaves X10R2-01 (2) open and violates the E-36 post-reservation cancellation contract. Repair before issuing the acceptance request. |
| DX11-R1-02 | Minor | PA attempt 1 contains one 16-second host sample interval, from 12:34:13 to 12:34:29 UTC. The other intervals met the supplementary auditor's 12-second check. The endpoint one-minute loads were 2.17 and 2.98. A-002 E2 describes 10-second sampling. The applicable E-30/E-32/E-34 gate recomputes PA 1 as valid from the retained samples and specifies no duration-based invalidation. Retain the gap and auditor exit 1 with the run. Review the successor sampler independently. |

## Verified dispositions and limits

- All 243 evidence files listed in the manifest match their committed Git blobs. Listing coverage is exact. The structured XML, JSON and JSONL files parse, the launch kit matches its recorded hashes, and the text privacy scan has zero findings. The predecessor bundles remain hash-locked.
- Counted start and finish name the same clean Studio and platform commits. The wrapper and independent audit agree on the verdicts for all eight attempt windows. All three PA attempts passed eight cases, with identical observations. PA-08 measured zero interrupt handler entries in 400 steps for `stepWithPendingIrq`, which remains UNSUPPORTED.
- Studio recorded 1,237 passes and one failure, A2-K5. Its traceback shows the recorded `observations` readiness-fact mismatch. The user's 024 approval covered that residual on 024. The DX pair requires an explicit disposition. Platform recorded 207 passes and browser E2E 30 passes. L-01, L-16b, L-12, L-17, L-07 and L-11h passed. The live JU-11 reference suite produced two passes, including the expected firmware failure with a passing case assessment. Windows remains NOT_RUN under ADR-0069.
- The counted Studio JUnit includes 18 passing E-36 test instances, five passing X10R2 leak test instances and the live JU-11 pass. X10R2-02/03 bounds, status labels and outcome checks behave as witnessed. The inspected layout comparisons and retained screenshots support VR7-02/03.
- The failed preflight and predecessor trials record the earlier abort-ownership issue. The corrected trial and counted reservation check witnessed survival of the unrelated processes from the same Studio working directory. X10R2-05/06 records reconcile to 27 admitted Studio trace paths and retain the earlier evidence. X10R2-07 sample counts survived sanitization, and X10R2-08 runtime and temporary-process survivor counters were zero. Counted tests cover the extended X10R2-09 launch-site scan.
- The release guide covers setup, rollback, runtime roots, credentials, Docker-free Linux user namespaces, retargeting and the stated support limits. Its all-outcome JUnit claim is affected by DX11-R1-01 until a successor verifies the fix.

The acceptance request is held for a successor with a focused signal regression, a fresh counted run on the repaired pair, and an affected read-only re-review. The current evidence remains available as a historical result for the exact candidate above.

## DX-T011 successor r1 affected read-only review

Review scope is Studio `0d6a57ca29b4ff70a632da6badf57b9042c27308`, platform `98c113e8938bebd5dd7a1876440b7197f5fd143e`, and Studio evidence commit `be2a709cda8d4764156b41d015429cda5ddea122`. The predecessor and successor evidence remain distinct. This pass records findings before changing any candidate code. Candidate and counted evidence remained untouched during source inspection and targeted investigative trials.

| Finding | Severity | Observation |
| --- | --- | --- |
| DX11-R1-01 | Closed on r1 | E-36a guards from output path validation through Scenario restoration and the single report write. The work phase checks between cases and before requesting a client. The deterministic real-SIGTERM transition regression failed on the predecessor and passed both focused and in the valid r1 Studio attempt. Adjacent cancellation and write cases and live JU-11 also passed. |
| DX11-R1-02 | Closed as predecessor cadence finding | The r1 sampler has 705 samples with no recurring interval over the supplemental 12-second bound, no busy samples and no recorded one-minute load above 8.0. The predecessor's 16-second interval stays recorded. |
| DX11-R2-01 | Major verification defect | The unverified-listener test attributed every request on a shared localhost port to the CLI. Two homepage requests triggered its path assertion before it reached its final credential checks. An isolated control deliberately sending an anonymous homepage request reproduces that same assertion. Its bounded record shows one anonymous request and five CLI identity requests, with no cookie or CSRF header on any of them. Preserve the failing counted attempt and correct attribution without weakening the credential or execution checks. |
| DX11-R2-02 | Major verification gap | The PA-08 node within the eligible Studio attempt saw a failed debug session before readiness, with cleanup released. The archived assertion lacks a specific stop reason. The three dedicated PA attempts and the predecessor's Studio sweep completed PA-08. All three separate exact-pair diagnostics passed both targeted nodes. These trials did not reproduce the startup failure. The reason remains undetermined. Retain the failure, bounds and cause limitations. |

The independent read-only check verified all 223 hashes against their committed blobs, exact manifest coverage, parsed evidence formats and the retained kit hashes. The text privacy scan has zero findings.

The valid Studio attempt recorded 1,235 passes and three failures, including the known A2-K5 mismatch. PA, platform, browser and all live procedures completed with eligible verdicts. DX-AC16f's all-pass condition remains unmet. This pass holds the acceptance request for corrective verification.

## DX-T011 final read-only review of r2

The 2026-12-02 pass inspected Studio `ac13e8d72f6d12d5362f4bf0ced1266468cc5f85`, platform `677f0ce5ef39a485c4349b1d682f4b3a1d3a11e2` and Studio evidence commit `21025302b3f8a92c87d861491346a750626ce1a9`. This was a separate read-only pass after assembly. It inspected the exact Git ranges, the test changes and their negative controls, the guide, the attempt reports and the retained audit inputs.

| Finding | Disposition | Observation |
| --- | --- | --- |
| DX11-R1-01 | Verified on r2 | The real-SIGTERM transition regression passed in the counted Studio suite together with the other E-36 JUnit cases. The live JU-11 reference suite produced two passing case assessments, including the expected firmware failure. |
| DX11-R1-02 | Historical cadence gap | The first run retains the 16-second sample interval. The r2 run has 715 samples, a longest interval of 11 seconds, zero busy samples and a peak one-minute load of 4.76. All eight attempt verdicts recomputed as valid. |
| DX11-R2-01 | Closed on r2 | The amended fixture deliberately sends an anonymous homepage probe and requires exactly five correctly versioned identity requests for five CLI invocations. Cookie, CSRF header and literal credential checks still apply to every captured request, and the execution marker must remain absent. The focused run and the counted listener test passed. The deliberately injected probe reproduces the predecessor's assertion. The origin of the two historical homepage requests remains unconfirmed. |
| DX11-R2-02 | Startup failure did not recur on r2 | The embedded Studio PA-08 passed, as did eight cases in each of the three dedicated PA attempts. PA-08 observed zero interrupt handler entries in 400 steps in each attempt. The r1 startup failure remains in its original evidence, and its cause is unknown. The diagnostic hook records stop and readiness fields or request categories for the two named nodes if either fails. |
| DX11-R3-01 | Minor evidence formatting | Git's whitespace check flags whitespace in frozen run witnesses and the retained launch kit. The source change passes the whitespace check. Preserve the committed evidence bytes and their digests. |
| A2-K5 | User disposition required | The Studio JUnit contains 1,237 passes and one failure, with zero skips and errors. The sole failure is the existing 024 readiness-facts test, whose assertion shows the extra `observations` fact. DX-AC16a remains FAIL and the all-pass part of DX-AC16f remains unmet. Prior 024 acceptance covered its own tested candidate. |

- Committed-blob verification covered all 210 entries with exact manifest coverage. The six XML, 49 JSON and three JSONL files parsed. The launch kit hash check passed, and the independent replay of `audit-run.py` over the committed inputs produced the retained report byte for byte with exit 0. The evidence privacy scan recorded zero findings.
- The candidate captures show the same clean Git revisions before and after the count. Relative to r1, Studio changes one test source plus evidence records. The platform changes its review and erratum records. E-36b therefore changes the listener witness without changing the product runtime or host gate.
- The final Linux witnesses record 207 platform cases, 30 browser cases, L-01, L-16b, L-12, L-17, L-07 and L-11h passing. NS-22 recorded 3.896 s median over ten attempts. The relay recorded the one expected negative-control violation and zero foreign requests with credentials. The reservation check preserved the unrelated processes, and the run reported zero survivors and released its reservation.
- X10R2-01 through X10R2-03 are covered by the counted JUnit cases, E-36a and the DX-T010 correction note. The reservation witnesses address X10R2-04. The reconciled 27 Studio paths, retained older evidence and corrected sample counters address X10R2-05 through X10R2-07. The five counted leak tests, zero runtime residue counters and extended launch-site scan address X10R2-08 and X10R2-09. The counted browser assertions and earlier deliberate layout regressions cover VR7-02 and VR7-03. VR7-01 was withdrawn, and VR6-01 retains its earlier disposition.
- The guide covers the development and formal data roots, user namespaces, launch and credential options, logout and browser sign-in, runtime-root disk checks and pruning, stranded-run settlement, formal disposable-root fencing, retargeting, maintenance, rollback and the CLI-session residual. Its scope matches the recorded Linux reference configuration. Windows is recorded as NOT_RUN under ADR-0069.

The r2 review supports presenting the exact pair and the residuals for decision. The unsupported pause mode, A2-K5 exception, errata ratification and historical limits are listed in [the acceptance request](acceptance-request.md). Studio integration also depends on user disposition of the accepted 002 lineage. Studio `main` is `9b1d5fe0772feb8bf6110eae5eddb2c1d393588d`, and the reviewed candidate descends from the accepted 002 commit while that main revision predates it.

## DX-T011 paired main read-only review

The user separately authorized the Studio 002 lineage on 2026-12-02. This pass inspected the isolated Studio merge `e43895e6563a1fd1fe637efccb7bf8e2acd87d2b`, canonical platform main `ba1f2e845008b8f4449e6baad88b4fc96a074393` at the time of the run and committed Studio evidence `3a18a7f62c7816eaa140369f4913b467d08c902b`. The Studio merge tree equals the accepted Studio tree. The test selections, frontend build and VSIX hashes match the accepted run. The two new findings below are verification results on that assembled pair.

| Finding | Disposition | Observation |
| --- | --- | --- |
| DX11-AM-01 | Major, paired qualification blocked | `test_two_normal_stop_runs_keep_same_core_with_owned_children_only` expected exit 0 from its second owned fixture run and received 1. The first run released its child. The second recorded an unknown runtime observation and unknown router cleanup, `MPX-RUNTIME-UNKNOWN` and an incomplete Argus bundle with writer state failed. All three assembled and three accepted diagnostic repetitions of the exact node passed. A neighboring owner case reported cleanup unknown in one assembled diagnostic trial. DX-T010 also witnessed a failure of that neighbor in a void window. The cause of the counted failure is unestablished. |
| DX11-AM-02 | Major, paired qualification blocked | `test_stop_during_launch_never_advances_to_running_or_replays` timed out after three seconds waiting for the launch event before its Stop request. The counted attempt therefore leaves the Stop outcome unmeasured in that fixture. The test passed in the accepted DX count, the platform-only assembled verification and six focused diagnostic repetitions. The cause of the counted timeout is unestablished. |
| A2-K5 | Accepted exact-pair exception | The counted Studio JUnit repeats the extra `observations` readiness-fact signature. See [the acceptance decision](validation.md). |

This pass checked the exact 275-file manifest against the Git blobs and working bundle. All JSON, JSONL and XML parsed. The launch-kit hashes matched, and replaying the terminal audit on retained inputs produced the same two findings with exit 1. All eight attempt windows were valid, and the 721 host samples had zero busy samples with peak one-minute load 3.68 and longest interval 11 seconds. The paired run and the separately valid diagnostic window released their reservations. All browser, live and dedicated pause results match the accepted run. The earlier platform-only pass remains on record for its exact revision.

The two additional counted results require disposition before advancing Studio main. See [the lineage decision and delivery status](validation.md#studio-main).

## DX-T011 E-38 paired successor read-only review

The [E-38 review](evidence/dx-t011-e38/review.md) verifies the repaired
exact pair and tracks DX11-AM-01 through DX11-AM-05 to the retained
counted and diagnostic outcomes. Its sole measured Studio failure is
the A2-K5 signature.
