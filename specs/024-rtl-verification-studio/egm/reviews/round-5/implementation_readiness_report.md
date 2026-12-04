# Round 5 Implementation Readiness Review

**Review status: COMPLETE — NOT READY for implementation under the implementation-readiness standard.**

The frozen package provides an actionable M0–M2 architecture, exact code allocation, explicit acceptance cases, and a concrete Studio authoring flow. The inspected public execution and installed-provider seams support the proposed approach. Three remaining contract gaps require an implementer to define identities or receipt structure that the design treats as normative.

| Severity | Count |
|---|---:|
| Blocker | 0 |
| Major | 3 |
| Nit | 0 |
| **Total** | **3** |

**Reviewed design SHA-256:** `5abba26cc87af093fd0095cb6958478e2705ce3d1a74547a29e42a14467ab581`

**Frozen root:** `/workspace/scratch/07665dbffb15/xverse-platform-egm/specs/024-rtl-verification-studio/egm/reviews/round-5`

## G5-I-001 — Major — The stable provider installation identity has no exact preimage

**Affected scope:** STV-T002 and the new provider’s installation, enrollment, preparation, and evidence implementation.

**Primary locations:**

- [trust-record.md](sandbox:/workspace/scratch/07665dbffb15/xverse-platform-egm/specs/024-rtl-verification-studio/egm/reviews/round-5/contracts/trust-record.md), line 38.
- [runtime-and-evidence.md](sandbox:/workspace/scratch/07665dbffb15/xverse-platform-egm/specs/024-rtl-verification-studio/egm/reviews/round-5/contracts/runtime-and-evidence.md), lines 23 and 69.
- [enrollment-authoring.md](sandbox:/workspace/scratch/07665dbffb15/xverse-platform-egm/specs/024-rtl-verification-studio/egm/reviews/round-5/contracts/enrollment-authoring.md), line 37.
- [design_draft.md](sandbox:/workspace/scratch/07665dbffb15/xverse-platform-egm/specs/024-rtl-verification-studio/egm/reviews/round-5/design_draft.md), lines 168 and 196.

**Evidence**

The trust contract instructs the implementer to derive `installationDigest` from “enrolled templates/tool/artifact/runtime/trust identities.” The design additionally requires provider implementation and host identity. The runtime contract defines which per-run material must be excluded. None of these locations defines the exact preimage: its field names and types, whether it includes the selected build entry or the entire trust record, ordering of any collections, the representation of host identity, or the digest’s version/domain.

The enrollment contract defines the enclosing `enrollmentSetDigest` preimage precisely, but obtains its `installationDigest` input by referring back to the incomplete trust definition. The JSON schemas constrain digest syntax; they do not supply the missing derivation.

**Actual-source witness**

At the pinned platform baseline, [process.py](sandbox:/workspace/scratch/07665dbffb15/xverse-platform-egm/src/xverse/maestro/execution/process.py), lines 76–85, defines `FixedProcessInstallation.installation_digest` over executable path, arguments, working directory, environment, and file pins. That is the dynamic identity the design explicitly calls `launchDigest`; it cannot supply the required stable identity.

[Execution runtime.py](sandbox:/workspace/scratch/07665dbffb15/xverse-platform-egm/src/xverse/maestro/execution/runtime.py), lines 191–194, compares the provider’s supplied installation digest with the prepared binding. It does not derive a stable provider identity for the caller. Thus the selected public APIs leave this derivation to the new provider.

**Impact**

An unfamiliar implementer must design a new identity protocol at the boundary connecting enrollment inventory, preflight invalidation, prepared execution bindings, capture validation, and retained provenance. Different reasonable choices produce incompatible identities and different invalidation behavior while satisfying the current prose. The requirement to include “host identity” is particularly insufficient to determine whether an installation is stable across a launcher restart, root relocation, or other host-context change.

This is a missing normative design choice, not an objection to the intentional separation between stable installation identity and dynamic launch identity.

**Required repair**

Specify one versioned canonical preimage for the stable provider `installationDigest`, including:

- Exact keys, value types, collection order, and digest encoding/domain.
- Which trust/build identities are included, including the treatment of unbound trust entries.
- Exact provider implementation and host-binding inputs.
- Which changes must and must not alter the identity.

Provide a concrete derivation example and mutation expectations. Point enrollment, readiness, preparation, and provenance to that single definition. The repair fits the existing `installation.py`/`enrollment.py` allocation and does not require a generic SDK change.

## G5-I-002 — Major — Native qualification requires plan/input/installation digests whose meanings and derivations are undefined

**Affected scope:** RV-T004’s `qualify` implementation and `tests/test_direct_capture.py`; package and enrollment validation of the embedded direct evidence.

**Primary locations:**

- [verification-receipt.md](sandbox:/workspace/scratch/07665dbffb15/xverse-platform-egm/specs/024-rtl-verification-studio/egm/reviews/round-5/contracts/verification-receipt.md), lines 11, 47–63, 81, 87, and 93–97.
- [capture.schema.json](sandbox:/workspace/scratch/07665dbffb15/xverse-platform-egm/specs/024-rtl-verification-studio/egm/reviews/round-5/contracts/capture.schema.json), lines 24–30 and 49–51.
- [reference-xdl.md](sandbox:/workspace/scratch/07665dbffb15/xverse-platform-egm/specs/024-rtl-verification-studio/egm/reviews/round-5/contracts/reference-xdl.md), line 38.

**Evidence**

The new qualifier must retain actual ready and capture bytes containing common run, snapshot, nonce, plan, input, and installation identities. Line 87 says the harness independently generates these identities before launch and distinguishes them from Studio enrollment and runtime permits.

That distinction is useful, but it does not define what the native qualifier’s `planDigest`, `inputSemanticDigest`, or `installationDigest` hashes. The `inputs` table defines numerous other digest preimages precisely; it does not define these three. The capture schema only requires their SHA-256 grammar. The synthetic example explicitly cannot supply execution identities or substitute for the native derivation.

Reusing the later Studio identities does not resolve this omission. The Studio XDL templates bind `BUILD_RECEIPT_DIGEST`, while the completed outer build receipt contains the qualification object and its embedded ready/capture bytes. The stable Studio installation identity also binds the completed enrolled receipt/trust inputs. A native qualification identity therefore needs an explicitly acyclic definition using inputs available before qualification.

**Actual-source witness**

At reference commit `70ca4217a417bd67c3a6d84a8010319c40812266`, `examples/rtl-cosim/m55-apb3/run.py`:

- Lines 258–268 create a native invocation identifier and an operation-specific report.
- Lines 289–312 define a build identity from source, integration, helper, tools, roots, and four generated artifacts.
- It does not define a native qualification plan, input-semantic digest, or installation digest.

The original runner consequently offers no existing identity contract that an implementer could preserve for these new fields.

**Impact**

The first admissible M0 qualification receipt cannot be produced according to a fully specified identity contract. An implementer must choose between inventing a native qualification identity model, using opaque labels that do not have the stated semantic meaning, or attempting to reuse later Studio identities with unavailable receipt inputs.

Package/enrollment validation is also underspecified: it can check that ready and capture echo the same values, but cannot determine whether those values represent the intended qualification environment using a documented derivation.

This finding does **not** assert that an acyclic implementation is impossible. It identifies the missing design needed to make one unambiguous.

**Required repair**

Define the native qualification identity namespace and exact preimages separately from Studio execution identity. Specify:

- The finite native qualification configuration represented by each digest.
- Which prelaunch source, runtime, template, artifact, case, and invocation inputs it binds.
- How run/snapshot identifiers are generated and related to the qualification/case.
- Which identities package and enrollment recompute and which are retained correlation facts.
- Explicit exclusion of later receipt, bundle, trust-entry, and Studio enrollment identities.

Update the direct-evidence example and the stale/wrong-identity refusal expectations to exercise that recipe. Keep the qualification gate in M0; completing Studio M1 must remain unnecessary.

## G5-I-003 — Major — The mandatory outer-receipt check for `rtlTestDigest` has no defined destination field

**Affected scope:** RV-T004’s package writer/validator and STV-T002’s bundle admission reader.

**Primary locations:**

- [runtime-and-evidence.md](sandbox:/workspace/scratch/07665dbffb15/xverse-platform-egm/specs/024-rtl-verification-studio/egm/reviews/round-5/contracts/runtime-and-evidence.md), line 17.
- [verification-receipt.md](sandbox:/workspace/scratch/07665dbffb15/xverse-platform-egm/specs/024-rtl-verification-studio/egm/reviews/round-5/contracts/verification-receipt.md), lines 55–59, 63, 73, and 97.

**Evidence**

The outer `build-receipt.json` contract describes `artifacts` as ELF/model path-size-hash records. It does not specify an outer `rtl_test` artifact record or another field containing that binary’s digest.

The new verification contract nevertheless requires:

- `inputs.rtlTestDigest` to identify the actual CTest binary.
- Four build identity artifacts, including `rtl_test` and generated compatibility source.
- At enrollment, generated `rtl_test` and compatibility facts to be checked against their “exact outer receipt fields.”

The `rtl_test` outer field needed by that last requirement is absent from the documented representation. The complete closed verification schema defines the embedded field, but does not define the enclosing build receipt.

The same outer-receipt description also leaves `compatibilityPatch` at “original/generated hash plus reason,” without exact member names, and refers to an IntegrationLibrary source-closure digest without specifying its canonical preimage. These make the surrounding writer/reader contract less definite, but the missing `rtl_test` destination alone is sufficient for this finding.

**Actual-source witness**

At reference commit `70ca4217a417bd67c3a6d84a8010319c40812266`, `run.py`, lines 309–325, stores and rechecks four artifacts in the local `build-identity.json`: `firmware.elf`, `libVtop.so`, `rtl_test`, and `compat/renode_bus.cpp`.

The design does not package that local file. It defines a new portable build receipt instead. The existence of the old local map therefore does not tell the new portable writer and enrollment reader where the required outer `rtl_test` fact lives.

**Impact**

The package writer and Studio enrollment reader cannot implement the prescribed cross-check from the specified format alone. They must invent an outer artifact record/field or omit a required check. This is a persistent interchange-format decision shared by independently located native and Studio code, rather than an internal implementation detail.

**Required repair**

Close the outer `xverse.rtl-build/1.0` representation with an exact schema or equivalent complete field table. Define the four build facts and their cross-field relationships, including the precise destination for `verification.inputs.rtlTestDigest`, even though `rtl_test` remains outside the eight-member bundle.

Also fix the exact `compatibilityPatch` keys and IntegrationLibrary digest preimage in that representation. Add an example demonstrating all embedded-to-outer equalities and specify rejection of a mismatched outer `rtl_test` digest. Alternatively, explicitly revise the enrollment requirement if no outer duplication is intended; the present contract requires it.

## Source-grounded assessment of the remaining architecture

I did not find a demonstrated need to edit the forbidden generic Maestro process/runtime implementation or Studio’s generic run-control service to implement the reviewed lifecycle design.

The relevant inspected sources support the proposed boundaries:

- `FixedProcessInstallation` and `OwnedChild` provide the stated direct-child acquisition, observation, and bounded owned-stop behavior. The design correctly avoids relying on a public child exit-code accessor.
- `PublicExecutionService` provides prepared-binding validation, persistent claims, versioned control, and cancellation during startup. Its exact installation comparison reinforces the need to resolve G5-I-001.
- Studio’s installed-provider validation admits the planned provider callbacks and bounded descriptor extension.
- Studio’s current command publication uses the stated HMAC envelope, and reconciliation supports terminal-before-command settlement. The design’s distinction between HTTP acceptance and owner-selected intent is consistent with those source seams.
- The XDL/profile registry and blueprint allocation provide places for the new profile and first-project flow. The Deployment-then-Scenario save procedure states its non-atomic behavior and recovery requirements.
- The original firmware and RTL test source support the documented reference vectors and existing test roster. They do not substitute for the new direct-capture qualification.

The unexecuted direct-capture/cooperative-stop work remains a future M0 test gate. **No finding is based solely on its `NOT_RUN` status.** M3a public feasibility and M3b private target intake were treated as separately gated scope, not missing M0–M2 implementation requirements.

## Completion, integrity, and isolation attestations

### Full-read coverage: 27/27

I fully read every `requiredFullReads` entry in the frozen manifest, including all schema content and the normative test roster embedded in the verification-receipt examples. Required-read portions affected by truncated tool output were subsequently read in complete ranges.

| Group | Fully read |
|---|---|
| Core and inventories — 4 | `design_draft.md`; `implementation-files.json`; `sources.md`; `baseline-inventory.json` |
| Contract prose — 9 | `runtime-and-evidence.md`; `trust-record.md`; `reference-xdl.md`; `linux-regression-selection.md`; `comparison-result.md`; `import-result.md`; `enrollment-authoring.md`; `argus-protocol-probe.md`; `verification-receipt.md` |
| Schemas — 7 | `rtl-profile.schema.json`; `capture.schema.json`; `provenance.schema.json`; `comparison-result.schema.json`; `import-result.schema.json`; `enrollment.schema.json`; `verification-receipt.schema.json` |
| Normative receipt example/roster — 1 | `verification-receipt-examples.json` |
| XDL templates — 6 | Scenario; experiment-lite profile; RTL verification profile; Deployment; Component; System |

I also fully read `target-manifest.json`, the implementation-readiness persona, and the implementation-readiness standard.

### Manifest integrity: 43/43

All **43 manifest entries** were checked against actual file bytes for both declared SHA-256 and byte size. **All matched.** No manifest file was missing.

### Allowed source identity

| Source | Verified identity |
|---|---|
| Platform implementation checkout HEAD | `7e6f91e385f836f0f0e944b8c830aee930f5c771` |
| Studio implementation checkout HEAD | `00569aaef5bf5a52de5199cd6ffa947656af7989` |
| Original reference source inspected through `git show` | `70ca4217a417bd67c3a6d84a8010319c40812266` |

### Isolation and execution limits

This was a read-only review. I made no file changes and ran no tests, builds, native simulations, browser sessions, or commits. I used no external research, personal context, memory retrieval, private author answers, or collaboration/status/spawn tools. I did not inspect other review reports, other review rounds, or later canonical design revisions.

**Final disposition:** The review is complete. Resolve **G5-I-001 through G5-I-003** before treating this frozen design as satisfying the zero-design-decision implementation-readiness standard.
