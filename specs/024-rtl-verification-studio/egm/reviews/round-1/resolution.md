# Round1 resolution proposal — successor candidate2

The round1 target remains immutable. These are author repairs, not independent closure. Later completed Goldfish reports determine whether the defects are actually resolved. All new product behavior remains PLANNED / NOT_RUN.

| Findings | Successor repair | Verification boundary |
| --- | --- | --- |
| G1-C-001 | Seven exact u32 memory addresses and two complete signatures, preserving mailboxResult1 versus ipResult0x23456789 for IRQ negative. | Canonical§7–8, capture contract; direct native M0 still required. |
| G1-C-002, G1-D-003, G1-I-006 | Exact seven field names, explicit phase, external firmwareVerdict, one canonical case/two phases per import; fixed oracle derives test assessment. | Runtime contract, negative/missing/unknown comparison cases. |
| G1-C-003 | Normative status precedence; configured clock mismatch incompatible, observed domain difference allowed for functional comparison with timing not evaluated. | Canonical§10 and comparison contract. |
| G1-C-004 | Bounded ready.json after actual load, before RunFor, exact nonce/artifact identities; unexpected exit does not qualify current readiness. | Canonical§7 and ready protocol, M0 native qualification. |
| G1-C-005 | Name/pin antmicro/renode-verilator-integration and distinguish Renode-shipped IntegrationLibrary. | Canonical§6 and source catalog. |
| G1-D-001, G1-I-001 | Narrow v1 to public facts: exit code unavailable. Capture publication does not exit child; public stop initiates cooperative marker then original-handle release. Premature exit remains lifecycle failure even with valid capture. No SDK API amendment. | Runtime completion/cleanup state machine and actual race/cancel cases. |
| G1-D-002, G1-I-002 | One aggregate startup deadline, short locks, independent provider cancellation event, concurrent public stop supervision, bounded version-conflict retry. Cooperative budgets distinguished from hard OS latency. | Runtime contract and delayed-readiness/cancel acceptance. |
| G1-D-004 | Separate cumulative128claim root capacity, preflight/start refusal of129th, no rotation/deletion workaround. | Readiness/owner boundary tests. |
| G1-D-005, G1-I-005 | Closed provenance schema, retained original receipt/source artifacts, result projection/capture wrapper, declared/observed clocks and exact event/reason-code contract. | Historical readback without tools and closed data model validation. |
| G1-D-006, G1-I-010 | Bounded hashed lc-/hw- IDs and lifecycle/hardware-verification roles throughout. | Canonical/detailed naming reconciliation. |
| G1-I-003 | Independent host-selected trust file with exact clean successor build identities and complete runtime closure; no self-authorizing bundle. | trust-record.md, forged self-consistent package test. |
| G1-I-004 | Concrete six-document graph with two ordinary Profile resources, exact typed substitutions, three compiled units/one target and nine phases. | reference-xdl.md; separately retained static compiler/planner probe, not native acceptance. |
| G1-I-007 | Fixed trace environment, relative owned files, wrapper close sideband, exact signal/cycle origin/status, bounded custom VCD sink and failure isolation. | Runtime trace protocol and M2 native boundary tests. |
| G1-I-008 | Exact pinned Linux Python node/browser file selection with explicit exclusion of two Windows-policy cases. | linux-regression-selection.md/.json; no tests executed by selection audit. |
| G1-I-009 | Explicit --build-dir build/rtl-verification in future recipes; output allowlist aligned. | Package/build/readme task and command receipt. |

Source-only public GPIO/UART roadmap was added after the user's steering. This new M3a annex does not enlarge M0–M2 runtime admission or turn research into a passed IP test. Future M3a scope needs its own contract/allowlist/review before activation.
