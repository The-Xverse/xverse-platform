# Acceptance package (T052): capability 026, X-COM vehicle network protocols

**State: ACCEPTED by the author on 2026-12-12** ("I accept, merge the PR"), as proposed: maturity
*partial*, ADR-0022 *Accepted*, delegated decisions D-01 to D-13 confirmed, merge of draft PR #6
requested. The implementer prepared this package and did not accept their own work.

Open after acceptance: SC-001 still counts 6 E2E vectors where the PRS has 7 (all 7 are tested;
`evidence/e2e-vectors/README.md`); the spec text is unchanged.

- **Candidate:** worktree `platform-026`, branch `feat/026-xcom-vehicle-network-protocols`, base
  `01f265e3b`, uncommitted. File hashes of the whole change set: `acceptance-manifest.sha256`
  (`sha256sum -c` from the repository root).
- **Code freeze:** the codec, stack, providers, C ABI, compiler and tool are unchanged since
  `evidence/t051/10-hashes.txt`. After that freeze, only documentation, task and evidence files were
  added or edited.
- **Proposed maturity:** *partial*. The spec allows *partial* "only with SC-001–SC-004 evidence"; all
  four are present (below). It is still not production: there are no timing guarantees and the
  cryptography is simulation-grade.

## What to decide

1. Accept or reject the capability as a *partial* X-COM extension outside the core (ADR-0022).
2. Confirm or change the delegated engineering decisions D-01 to D-13 below.
3. Accept or reopen the declared limitations: RF-001 one-sided restart, RF-006 gPTP monitor-only,
   RF-008 payload-only runtime scope, RF-013 MACsec without replay protection.

## Evidence by success criterion

| Criterion | Evidence | Result |
|---|---|---|
| SC-001 official vectors | `evidence/slice-a/vectors.md`, `reference/` | AUTOSAR R24-11 P05/P11 examples (all 7; SC-001 miscounts 6, see `vectors.md` obs. 2; recomputed independently in `evidence/e2e-vectors/`), FIPS-197, RFC 4493/SP 800-38B pass; independent Python/OpenSSL confirmation |
| SC-002 vsomeip interop | `evidence/consumer/README.md` §T040 | vsomeip 3.6.1 (S-CORE `someipd`) subscribes to native services and a native client consumes a vsomeip service; acknowledged, no Nack |
| SC-003 fault classes | `evidence/consumer/README.md` §T041 | 7 injected classes detected (E2E error, replay, sequence gap, SecOC rejects, PRP masking); no corrupted value applied in a recorded run |
| SC-004 Zephyr | `evidence/rf005/20-zephyr-build.log`, `21-zephyr-run.log` | `native_sim/native/64`: 10 suites, 0 failures |
| SC-005 consumer | `evidence/consumer/README.md` §T042 | AEB twin: 6/6 nominal stops, 3/3 stops with the ADAS/AD HPC stopped mid-approach |
| Tests | `evidence/rf005/`, `evidence/t051/` | subtree CTest 16/16 (+ vcan container); root CTest 557/557 with the dependency prefix; ASan+UBSan; Python 111; provider gtests in the vcan container |
| Separate review | `review/findings.md` (14 findings: 3 MAJOR, 7 MINOR, 4 NIT; recorded before repair) | repaired or dispositioned: `review/repairs.md` |
| Integration findings | `review/integration-findings.md` (IF-001..IF-006) | repaired with regression tests |
| Governance | spec (Spec Kit), ADR-0022 written before code (`evidence/e2e-vectors/README.md`), SADS dispositions (spec §SADS), maturity, `traceability.json` | X-COM core untouched; `provider.hpp`/`provider.cpp` hashes equal HEAD |

## Delegated engineering decisions (made under the standing delegation; flagged for review)

| ID | Decision | Where recorded | Alternative left open |
|---|---|---|---|
| D-01 | Capability lives outside the X-COM core as `src/xverse/xcom_vehicle` with its own providers | ADR-0022 | core extension |
| D-02 | E2E Profiles 5 (SOME/IP) and 11 (CAN FD) only | ADR-0022, spec | other profiles |
| D-03 | SOME/IP runtimes protect the payload only (`dataScope: payload`); header-inclusive scope is table-level | RF-008, contract | implement PRS header-inclusive scope |
| D-04 | SecOC Profile 1 with 8-bit truncated freshness, 24-bit MAC; resynchronization bounded to 16 windows | RF-001, ADR-0022 §5 | longer freshness or MAC; key management |
| D-05 | SOME/IP-SD session handling per node, shared between the entities of one node | IF-001 | per-entity sessions |
| D-06 | SD client returns every message of a bundled datagram (vsomeip behaviour) | IF-006 | — |
| D-07 | Shared-mode SD server ignores entries for sibling instances (no Nack) | IF-003, RF-002 | — |
| D-08 | MACsec static keys without replay protection; keys redacted from tool output | RF-013 | replay window, MKA |
| D-09 | gPTP via `ptp4l` with software timestamps, monitor-only without `CAP_SYS_TIME` | RF-006, T022 partial | clock adjustment in a dedicated namespace |
| D-10 | PRP realized with Linux `hsr` (PRP mode); redirect attachment adopts the ECU MAC | IF-005 | — |
| D-11 | `taprio` software mode, functional only (no timing guarantee) | ADR-0022 | — |
| D-12 | `no_subscribers` transmit status: accepted, but not counted as transmitted | RF-012 | — |
| D-13 | Constitution VII sequencing deviation, per the author's instruction of 2026-12-12 | ADR-0022 §8 | — |

## Not part of this package

The consumer twin, the S-CORE gateway configuration and the Studio provider live in other
repositories and are reviewed separately. Their decisions are registered in the consumer's final
report.
