# Public fixture provenance for the Linux replay

## Read-only finding

The public 024 release `e1d5e77e00614b332c0e488be00c1c697233c968` preserves the qualified fixture bytes in a public commit. Its provenance statement still points to source origin `f9a3f9565c2422e4e9005e5310d725e028d51d3e`. That origin is outside the public release ancestry. A clean checkout of the public revision refused native qualification under the existing `rtl-source-identity.md` ancestry check. The failing result JSON is retained with SHA-256 `34c24568bb727282de47ae8b765937ec8ee7fa15fd443b2d1905f4a977c82d3a`.

A read-only Git comparison found byte equality for all files in `examples/rtl-cosim/m55-apb3/` between the historical origin and the public release, apart from the provenance statement itself. The public commit can therefore serve as an earlier verifiable origin under the same provenance contract.

## Scope and validation

Platform capability 024 owns the provenance statement. This amendment allocates one owning-capability change for Linux public E-38 verification. Replace the successor origin in `examples/rtl-cosim/m55-apb3/reference-provenance.json` with the earlier public 024 commit and bind the existing per-file bytes to that anchor. Product files, runtime contracts, the Studio source and the pinned Studio SDK stay at their recorded revisions. The REF-002 dispositions in the existing capability specification retain their current scope.

The successor must pass the existing strict ancestry and complete source-inventory checks for RV-FR-001 and RV-AC01, native qualification in trace-off and VCD modes, trace-off packaging, and HDK 1.1.0 generation. The evidence must name the exact successor and the qualification inputs. The fresh fixture has new receipt and artifact identities and goes through the normal test enrollment and preflight checks. Historical local qualifications retain their original identities and acceptance scope.

## Studio rerun fixture layout

The read-only replay found 112 skips in the hardware artifacts and rerun modules. The accepted E-38 roster had zero skips. The Studio modules require the qualified M2 trace-off and VCD bundles with their trust candidates. The rerun module also requires a distinct qualified M0 trace-off bundle for the existing M0-to-M2 enrollment change. The earlier preparation generated both M2 fixtures but omitted their required Studio layout and the M0 fixture.

The accepted RV-T004 M0 source has a qualification commit `0f7a50b3bfb5eb90713f409c93348029b27a46a8`. The scoped source projection `7d54bd32e4fd36478bd85a7917e6a4379e9b6b27` preserves its complete 27-file M0 fixture byte-for-byte. The M0 projection contains only changes under `examples/rtl-cosim/m55-apb3` from the public 024 base. Commit `78faada87a4df251097c844b19cac122a3cc83bb` changes the provenance statement to name the earlier projection. All other fixture files retain the historical bytes. The projection is reachable from the E-38 history as a separate merge parent. The shipped platform tree retains the current M2 fixture.

The Studio verification mode builds and packages the M0 projection with the admitted tools in an isolated checkout. It writes the resulting bundle and trust candidate into the rerun roster's `m0-final` location and stages the already qualified M2 bundles as `m2r1-none` and `m2r1-vcd`. The existing test checkout paths and test assertions are retained. The candidate must complete both hardware modules without skips, retain the M0 qualification and package evidence alongside the two M2 identities, and reproduce the full 1,239-case Studio roster under the recorded exception policy.
