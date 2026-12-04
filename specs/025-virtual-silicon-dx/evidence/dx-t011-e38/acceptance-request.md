# Virtual Silicon DX E-38 acceptance request

Please accept the exact Linux E-38 pair with the dispositions below. This
decision covers the Studio 001 ownership repair, the 024 installation
identity transition, the platform 022 fixture changes and the Studio
pending Start recovery. The prior 002 lineage authorization remains
recorded in the earlier platform decision.

| Repository | Exact tested revision |
| --- | --- |
| xverse-platform | `9b471a35d855413649aee0b05f3d98491e9bcdd2` |
| xverse-studio | `a55f73fb0e1322e20213c4573b227aef0cdf5475` |

## Qualification

Studio passed 1,238 of 1,239 cases, with only the recorded A2-K5 failure
and zero skips. Platform passed 207 of 207 and browser passed 30 of 30.
All six live procedures and three consecutive eight-case pause attempts
passed. Eight valid host windows and zero busy samples were recorded.
The run released the host reservation and reported zero survivors.

The [separate read-only review](review.md) verifies the exact pair and
matches the independent terminal audit and comparison to the committed
evidence. Studio evidence commit `910f17061682d9c0e5350e079c4f324c22cfedaf`
contains all 257 listed files at `evidence/studio/003-virtual-silicon-dx/dx-t011-paired-e38/`.
The manifest SHA-256 is `f3968e90dc0d8901f03c1369db25e6a20e826dec6bc38e58f6629b051b84ced8`.
[Machine-readable verification](verification.json).

## Requested dispositions

1. **E-37 through E-38 scope.** Accept the scoped repair sequence and
   the preserved adverse attempts for their stated evidence. E-38
   keeps a pending Start while the current launcher reports the run
   unknown and adopts the same original run after it becomes observable.
   The Maestro fixtures exercise Stop and retirement using actual
   owned-child readiness.
2. **DX-AC16 and A2-K5.** Extend the explicit DX4 exception for the
   extra `observations` readiness fact to this exact pair. Keep the corresponding Studio case classified
   as a measured failure.
3. **DX-AC09 and Windows.** Carry forward the measured unsupported
   `stepWithPendingIrq` mode and Windows NOT_RUN under ADR-0069.
4. **Formal enrollment transition.** Accept the 024 formal implementation
   digest `sha256:a1310b2bc55d01b22c160b32e16366fa048c0815d584dd3c4ed8f5052cb2c658`.
   It matches the independently repaired Studio 002 inventory, with two
   Studio 001 files changed from the earlier accepted package. Upgrade
   requires ordinary explicit re-enrollment and a fresh preflight.

The exact accepted artifacts will advance canonical local
`xverse-platform/main` and `xverse-studio/main`. Delivery includes
verification of the assembled local revisions and preservation of the
unrelated local checkout changes.
