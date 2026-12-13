# Separate review of amendment A-01 (C ABI v0.2) — findings before repair

- **Date:** 2026-12-13
- **Reviewer:** separate read-only review pass. This was a Claude subagent, not the implementer. It modified no file. Its builds and probes ran in a scratch directory outside the worktree.
- **Candidate reviewed:** `00c191e8d` (branch `feat/xcom-secoc-accepted-freshness`, base `e20015f11`). The evidence directory `evidence/a01` was uncommitted.
- **Status of this record:** the findings were recorded **before** repair (ADR-0020). All are `open` here. Repairs are recorded in `amendment-a01-capi-rx-freshness.md`.
- **Overall:** no BLOCKER, and no MAJOR code defect. The getter is correct. The symbol versioning works with GNU ld 2.38 (bfd) and gold, and v0.1 consumers keep working.

| ID | Severity | Where | Finding |
| --- | --- | --- | --- |
| RA-01 | MAJOR (process) | `contracts/capi.md`, `xcv_capi.h`, `xcv_capi.cpp`, `review/acceptance-manifest.sha256` | The contract, header and source cite amendment A-01, but spec 026 does not record it (`spec.md`, `tasks.md`, `traceability.json`, review). Seven files covered by the accepted manifest (`a91ebdabd`) no longer match it, and the manifest's status is not stated. |
| RA-02 | MINOR | `capi.md:42-45`, `xcv_capi.h:34-35` | "A restart resumes without resynchronization" overclaims: if the sender kept sending while the receiver was down, resynchronization is needed and large gaps still fail. The text also omits that the persisted value must be the latest accepted value; restarting from an older value re-opens acceptance of PDUs that were already accepted. A probe showed a replay of FV 3 accepted after a restart from 2, and rejected after a restart from 5. |
| RA-03 | MINOR/NIT | `check_capi_exports.cmake:25` | `@@?` also accepts a non-default `sym@VER`. With nm output rewritten to `@XCV_CAPI_0.2`, the check still passed. Requiring `@@` would match the comment. |
| RA-04 | NIT | `check_capi_exports.cmake:25-38` | The check needs an nm that prints version suffixes (GNU binutils 2.35 or later); otherwise it fails safely but falsely. The `^XCV_CAPI_` filter is dead code, because the version-definition lines are type `A`, which the type class already excludes. |
| RA-05 | NIT | `xcv_capi.h:14-15` | The getter bullet sits under "Interpretations of contract v0.1 points", although it is v0.2 and specified in the contract. |
| RA-06 | NIT | `capi_test.c:1`, `capi_smoke.py:1`, `capi_test.c:247`, `docs/xcom/vehicle-network-profile.md:21` | Several references are stale: the test headers still say v0.1, no test asserts `capi 0.2` in `xcv_version()`, and the profile documentation's function list omits the getter. |
| RA-07 | NIT | `capi_test.c:176-197`, `capi_smoke.py:157-158` | The comment "accepts the next PDU without resynchronizing" cannot be checked through the ABI; the exact check `fv == 700` is the real guard. The wrong-kind check does not assert that `*fv` is unchanged. The Python loop ignores the return codes of protect. |
| RA-08 | NIT | contract | UINT64_MAX can be reached by the receive direction, but `create` rejects it as `initial_freshness`, so that restart value is not supported; the text could say so. The transmit side has no getter; the caller derives the count from successful protects, because a failed protect consumes no value, but the contract does not state this. |

**Checked and found OK** (as reported by the reviewer):
- The getter's semantics against the codec: initial value; update only on success, including through resynchronization; failures leave the value unchanged.
- Handle and pointer checks happen before any write.
- The expected value 3 in the C test holds, because a protect that fails on capacity consumes no value. The expected values 602 and 700 are correct.
- The version-script precedence and the `XCV_CAPI_0.2` → `XCV_CAPI_0.1` dependency are correct.
- Backward compatibility holds in both directions: a v0.1 consumer ran 114 checks with 0 failures, and a v0.2 consumer fails to load on a v0.1 library. The SONAME is unchanged.
- The export check works with GNU nm and llvm-nm.
- Header, contract and code agree.

**Not checked:** lld and non-Linux targets; the reviewer's own ASan run; consumers outside the worktree; concurrency.
