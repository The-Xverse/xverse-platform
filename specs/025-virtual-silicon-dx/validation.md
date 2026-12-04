# Virtual Silicon DX acceptance and platform delivery

On 2026-12-02 the user replied “I accept” to the [exact-pair acceptance request](acceptance-request.md). This records acceptance of platform `49f946904041075025a83aa6bf2370173ba5eb0a` and Studio `26e7b033a6daea98fdf62f3ea5fb478c2cff548e`, with the residuals and limits in that request. The [machine-readable decision](evidence/dx-t011-assembled-main/acceptance-decision.json) identifies the request hash, counted revisions and individual dispositions.

- E-1 through E-36b are ratified, including the E-32 (10) deviation where the timeout change preceded the allowlist amendment.
- DX-AC09 remains UNSUPPORTED for `stepWithPendingIrq` on the reference profile. The user accepted this measured limitation.
- A2-K5 remains the measured Studio failure for DX-AC16a. The user accepted the explicit exception to DX-AC16f's all-pass criterion for this exact pair. The counted result remains 1,237 Studio passes and one failure.
- Windows remains NOT_RUN under ADR-0069. The accepted limits include the historical verification issues, qualified host gate and operating limits recorded in the request.

## Platform main

The canonical local `xverse-platform/main` advanced from `f6313b42639766540e73a7ed113c77ed52203ec1` through merge `3d16e4e61299ab43c6b855af9cfe0b3cbc1cea97` on its first-parent history. The merge was assembled in an isolated worktree, and its tree is identical to the accepted platform tree. The 167 paths added by the merge are within platform 025 and its Virtual HDK. The first-parent child of the merge contains delivery records and evidence. Resolve that commit with `git log -1 --diff-filter=A --format=%H -- specs/025-virtual-silicon-dx/validation.md`.

The assembled platform passed the same 207-case Linux platform selection as the counted DX run, including the native exchange and HDK tests. HDK 1.1.0 was rebuilt from the accepted 024 M2 reference bundle using the assembled merge as its source revision. The rebuilt HDK matched the earlier HDK's payload digests, with the new source revision in its manifest. The trust output is retained as a candidate. The [assembled-platform evidence](evidence/dx-t011-assembled-main/README.md) records the exact verification, toolchain, host verdict, identities and hashes.

## Studio main

On 2026-12-02 the user replied “I authorize” to the separate request for Studio `main` to adopt the already accepted Studio 002 lineage through `2ff1bbaab28df523eb2ef686c3ec1318f0fe23a6`. The isolated Studio merge `e43895e6563a1fd1fe637efccb7bf8e2acd87d2b` has the exact tree of the accepted Studio candidate `26e7b033a6daea98fdf62f3ea5fb478c2cff548e`. It was tested with canonical platform main `ba1f2e845008b8f4449e6baad88b4fc96a074393`.

All eight paired attempt windows were valid. Studio recorded 1,236 passes and two failures. Platform recorded 206 passes and one failure. All 30 browser cases, the six live procedures and all three dedicated eight-case pause attempts passed. A2-K5 reproduced its accepted signature. The two additional failures are the Studio owner fixture's unknown cleanup on the second run and the Maestro fixture's three-second launch-witness timeout. The [paired read-only review](review.md#dx-t011-paired-main-read-only-review) records the focused comparisons and the remaining uncertainty.

That paired verification left Studio `main` at `9b1d5fe0772feb8bf6110eae5eddb2c1d393588d` pending disposition of DX11-AM-01 and DX11-AM-02. Studio evidence commit `3a18a7f62c7816eaa140369f4913b467d08c902b` contains all 275 manifest entries at `evidence/studio/003-virtual-silicon-dx/dx-t011-paired-main/`. The isolated Studio worktree's records commit `0988bf1429661139c1b11084683d0f37a1fc90ae` binds the evidence to companion 003. Earlier exact-pair approval and platform-only verification retain their recorded scope.

## Repaired paired successor

The completed E-38 qualification and separate read-only review support
the [new exact-pair acceptance request](evidence/dx-t011-e38/acceptance-request.md).
Studio recorded 1,238 passes and the same A2-K5 failure. Platform recorded
207 passes, browser 30, and all live procedures and dedicated pause attempts
passed. [Exact evidence and identities](evidence/dx-t011-e38/verification.json).
On 2026-12-04 the user replied “I accept” to the reviewed E-38 pair. The accepted A2-K5 exception, unsupported pending-interrupt step, Windows hold and formal re-enrollment boundary follow the [recorded decision](evidence/dx-t011-e38-delivery/acceptance-decision.json). The isolated platform assembly passed all 207 cases and rebuilt HDK 1.1.0 from the admitted 024 M2 reference bundle. The Studio assembly passed six targeted runtime and contract checks against that HDK. The [assembled evidence](evidence/dx-t011-e38-delivery/assembled-main.json) identifies the tested trees beneath the evidence-only commits delivered to the two local main branches.
