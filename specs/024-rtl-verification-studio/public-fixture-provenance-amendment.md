# Public fixture provenance for the Linux replay

## Read-only finding

The public 024 release `e1d5e77e00614b332c0e488be00c1c697233c968` preserves the qualified fixture bytes in a public commit. Its provenance statement still points to source origin `f9a3f9565c2422e4e9005e5310d725e028d51d3e`. That origin is outside the public release ancestry. A clean checkout of the public revision refused native qualification under the existing `rtl-source-identity.md` ancestry check. The failing result JSON is retained with SHA-256 `34c24568bb727282de47ae8b765937ec8ee7fa15fd443b2d1905f4a977c82d3a`.

A read-only Git comparison found byte equality for all files in `examples/rtl-cosim/m55-apb3/` between the historical origin and the public release, apart from the provenance statement itself. The public commit can therefore serve as an earlier verifiable origin under the same provenance contract.

## Scope and validation

Platform capability 024 owns the provenance statement. This amendment allocates one owning-capability change for Linux public E-38 verification. Replace the successor origin in `examples/rtl-cosim/m55-apb3/reference-provenance.json` with the earlier public 024 commit and bind the existing per-file bytes to that anchor. Product files, runtime contracts, the Studio source and the pinned Studio SDK stay at their recorded revisions. The REF-002 dispositions in the existing capability specification retain their current scope.

The successor must pass the existing strict ancestry and complete source-inventory checks for RV-FR-001 and RV-AC01, native qualification in trace-off and VCD modes, trace-off packaging, and HDK 1.1.0 generation. The evidence must name the exact successor and the qualification inputs. The fresh fixture has new receipt and artifact identities and goes through the normal test enrollment and preflight checks. Historical local qualifications retain their original identities and acceptance scope.
