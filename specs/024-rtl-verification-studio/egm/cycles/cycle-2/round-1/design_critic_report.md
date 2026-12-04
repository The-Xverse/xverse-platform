# EGM Design Critic — Cycle 2, Round 1

**Mode:** REVIEW  
**Review status:** **COMPLETE**  
**Disposition:** **Changes required before design sign-off**  
**Findings:** **0 Blockers, 1 Major, 0 Nits**

The review covers the planned M0–M2 reference implementation. Public and private M3 targets remain separately gated. No finding is based merely on future qualification or acceptance work not having run.

## Finding

### C2R1-D-001 — Major — `rtlSourceDigest` has incompatible mandatory definitions

**Affected scope:** RTL source identity across package validation, independent trust, enrollment, retained provenance and functional comparison.

**Concrete locations:**

- [contracts/runtime-and-evidence.md](sandbox:/workspace/scratch/07665dbffb15/xverse-platform-egm/specs/024-rtl-verification-studio/egm/cycles/cycle-2/round-1/contracts/runtime-and-evidence.md), line 116.
- [contracts/build-receipt.md](sandbox:/workspace/scratch/07665dbffb15/xverse-platform-egm/specs/024-rtl-verification-studio/egm/cycles/cycle-2/round-1/contracts/build-receipt.md), lines 22, 34 and 100.
- [contracts/trust-record.md](sandbox:/workspace/scratch/07665dbffb15/xverse-platform-egm/specs/024-rtl-verification-studio/egm/cycles/cycle-2/round-1/contracts/trust-record.md), line 24.
- [contracts/enrollment-authoring.md](sandbox:/workspace/scratch/07665dbffb15/xverse-platform-egm/specs/024-rtl-verification-studio/egm/cycles/cycle-2/round-1/contracts/enrollment-authoring.md), line 31.
- [contracts/installation-identity.md](sandbox:/workspace/scratch/07665dbffb15/xverse-platform-egm/specs/024-rtl-verification-studio/egm/cycles/cycle-2/round-1/contracts/installation-identity.md), line 74.

**Evidence and conflict**

`runtime-and-evidence.md:116` defines `rtlSourceDigest` as the hash of sorted `[relative-path, byte-sha256]` pairs for the exact RTL closure, excluding generated C++ and wrapper code.

`build-receipt.md:22,34` defines each `sourceFiles` entry as `{path,sizeBytes,sha256}`, identifying the original bytes of a tracked file. Its mandatory cross-check at line 100 then requires the unique entry for `examples/rtl-cosim/m55-apb3/rtl/top.sv` to have the selected trust entry’s `rtlSourceDigest`. In that entry, the digest field is the original file’s byte hash.

These are different preimages:

- Raw file identity: `SHA256(top.sv bytes)`.
- Closure identity: `SHA256(canonical sorted path/hash pairs)`.

The distinction persists even when the RTL closure contains only `top.sv`. Read-only arithmetic on the specified standalone source revision, `70ca4217a417bd67c3a6d84a8010319c40812266`, illustrates the disagreement:

| Calculation | Result |
| --- | --- |
| SHA-256 of the original 2,724-byte `examples/rtl-cosim/m55-apb3/rtl/top.sv` | `sha256:553d9c27d8bd4b9c3d82727391cab37c05bd82ea9259c14f49bf4ed17dd55f0c` |
| SHA-256 of compact canonical JSON containing the single pair `[repository-relative path, sha256-prefixed original-byte hash]` | `sha256:caf0a80bb9980e7f3f6efe8b6bdab6764e33d2f43d8cb6f3e454fc9c43d329ec` |

The second calculation is an illustration using the repository-relative path already prescribed for `sourceFiles`; it is not a proposed trust record or qualification result. The closure definition also needs to fix the relative-path root and inner digest spelling explicitly.

**Implementation consequence**

A package validator implementing the mandatory build-receipt equality will place the raw `top.sv` hash in the selected trust entry. A runtime or comparison implementation following the closure definition will derive a different value. The enrollment contract copies the trust value, and the stable installation contract describes it as a source-closure identity, so the conflict crosses the admission and retained-evidence boundaries.

A competent implementer cannot satisfy both mandatory definitions by following the frozen contracts literally. Likely outcomes are rejection of an otherwise correctly qualified bundle or inconsistent source identities between trusted enrollment, retained results and external comparison.

**Required repair**

Choose one canonical meaning and apply it throughout the frozen contracts. The existing source-closure meaning is suitable:

1. Specify the exact RTL membership, relative-path root, pair shape, ordering, inner hash spelling and canonical-byte encoding.
2. Change the build-receipt cross-check to calculate the closure digest from the specified `sourceFiles` subset, then compare that calculated value to `selectedTrust.rtlSourceDigest`.
3. Preserve each file’s raw byte hash in its existing `sourceFiles[].sha256` field.
4. Reconcile trust, enrollment, source provenance, runtime provenance, result and comparison examples with that same calculated value.
5. Extend the already planned validator/example cases to show that the correct closure digest propagates unchanged, while substitution of the raw file hash or mutation of a closure member/path is rejected.

This is a contract repair within the existing work allocation; it does not require expanding the product scope or adding a new SDK capability.

## Architecture assessment

The feature-standard requirements are substantially addressed: the frozen target states the user problem, goals and non-goals, proposed architecture, alternatives with technical trade-offs, risks, finite limits and milestone gates. The finding above prevents an unqualified design approval because it affects an identity used to admit and interpret executable builds.

Several major architectural boundaries are sufficiently explicit for implementation:

- **Finite scope and allocation:** The six-resource reference graph, three logical units, nine lifecycle phases and single native acquisition are defined. The Studio companion allocates authoring, enrollment, preparation, ownership, evidence, UI, trace, import/comparison and rerun work. M3 extensions require separate contracts and review.
- **Public API feasibility:** The inspected platform baseline provides the necessary public service, original-child ownership, bounded cleanup and separate public Argus writer/reader seams. The design correctly avoids relying on a public child exit-code accessor, a private Maestro evidence writer or a fabricated native X-COM projection.
- **Lifecycle and control:** The design accounts for synchronous startup, the SDK’s early cancellation path, provider polling, short owner locks, asynchronous command receipt, terminal-intent ordering, repeated cleanup callbacks and unresolved ownership. The proposed cooperative timing limits are not presented as hard real-time guarantees.
- **Trust and identity separation:** Independently selected host trust, historical native qualification, stable provider installation identity and per-run launch identity are separated. The qualification preimages avoid requiring a later receipt, bundle, Studio snapshot or permit to exist before the native test can start.
- **Evidence and comparison:** Original capture and receipt bytes remain distinct from derived assessments and current integrity. Firmware failure in the expected-negative case remains visible. Imported normalization is explicitly an assertion, and comparison does not infer timing alignment or authenticity from matching hashes.
- **Bounds:** Runtime claims, imports, comparisons, captures, metadata, event streams and traces have explicit limits. Capacity does not silently replenish through deletion or root rotation. The larger Renode closure is deliberately verified outside the public process installation’s 128-file pin limit.

These are design observations, not claims that the future implementation passes its gates. Direct native execution, cancellation races, browser integration, trace behavior and end-to-end acceptance remain subject to the specified future evidence.

## Frozen-target and hash attestation

**Frozen review root**

`/workspace/scratch/07665dbffb15/xverse-platform-egm/specs/024-rtl-verification-studio/egm/cycles/cycle-2/round-1`

I read `target-manifest.json` and verified every recorded file’s actual byte length and SHA-256:

- **60 of 60 manifested files matched.**
- **No recorded size or hash mismatch was found.**
- Required full-read set: **38 files, 752,040 bytes**.
- Canonical target: `design_draft.md`.
- Actual canonical target SHA-256:

  `17c18d8e9a3d0ca9534a0b71cbf6e4acbf63e8ed487b290de078c389baa0c1c7`

- Independently reproduced exact content-set SHA-256:

  `fb15eabc5fff040e51b14d5299781c975037052ab9174f5bd897005ca2f3d613`

The content-set calculation used compact JSON serialization of the complete manifest `files` array, with sorted object keys and no trailing newline. Both hashes match the supplied review identity.

## Actual full-read attestation

I fully read the Design Critic persona and feature-specification standard before reviewing the target. I also fully read **all 38 `requiredFullReads`**, including the large schemas and complete example objects. Bounded follow-up reads completed truncated output; the attestation is not based on filenames, searches or summaries alone.

| Group | Files fully read |
| --- | --- |
| Core target and inventory — 4 | `design_draft.md`; `sources.md`; `baseline-inventory.json`; `implementation-files.json` |
| Runtime, trust, reference and regression contracts — 4 | `contracts/runtime-and-evidence.md`; `contracts/trust-record.md`; `contracts/reference-xdl.md`; `contracts/linux-regression-selection.md` |
| Profile, capture and provenance schemas — 3 | `contracts/rtl-profile.schema.json`; `contracts/capture.schema.json`; `contracts/provenance.schema.json` |
| Comparison and import contracts — 4 | `contracts/comparison-result.md`; `contracts/comparison-result.schema.json`; `contracts/import-result.md`; `contracts/import-result.schema.json` |
| Enrollment and protocol contracts — 3 | `contracts/enrollment-authoring.md`; `contracts/enrollment.schema.json`; `contracts/argus-protocol-probe.md` |
| Verification receipt — 3 | `contracts/verification-receipt.md`; `contracts/verification-receipt.schema.json`; `contracts/verification-receipt-examples.json` |
| Installation identity — 2 | `contracts/installation-identity.md`; `contracts/installation-identity-examples.json` |
| Native qualification identity — 2 | `contracts/qualification-identities.md`; `contracts/qualification-identity-examples.json` |
| Build receipt — 3 | `contracts/build-receipt.md`; `contracts/build-receipt.schema.json`; `contracts/build-receipt-examples.json` |
| Studio allocation — 4 | `studio-companion/spec.md`; `studio-companion/plan.md`; `studio-companion/tasks.md`; `studio-companion/acceptance.md` |
| Concrete reference templates — 6 | `contracts/reference-xdl/component.xdl.template.json`; `contracts/reference-xdl/deployment.xdl.template.json`; `contracts/reference-xdl/experiment-lite-profile.xdl.template.json`; `contracts/reference-xdl/rtl-verification-profile.xdl.template.json`; `contracts/reference-xdl/scenario.xdl.template.json`; `contracts/reference-xdl/system.xdl.template.json` |

The remaining manifested supporting files were hash-verified; I do not claim to have fully read every nonrequired supporting file.

## Baseline inspection and isolation limitations

Additional read-only source inspection used the specified Git objects:

- **Platform `7e6f91e385f836f0f0e944b8c830aee930f5c771`:** public process ownership implementation, relevant service initialization/start/observe/cleanup/stop sections, and Argus artifact/limit implementations.
- **Studio `00569aaef5bf5a52de5199cd6ffa947656af7989`:** relevant existing persistent-owner and descriptor implementation sections.
- **Standalone `70ca4217a417bd67c3a6d84a8010319c40812266`:** original RTL bytes for the reported hash-preimage arithmetic.

I did not edit files, execute tests or builds, launch native processes, exercise browser/backend flows, or treat schema/hash arithmetic as product acceptance. I did not consult prior review reports, current unfrozen plans, personal context, other agents or their status, and did not ask private author questions. References to earlier work contained inside the required frozen documents were read as part of those documents; their external review histories were not consulted.

**Final disposition:** The review is **COMPLETE**. Repair **C2R1-D-001** and review the resulting frozen successor before design sign-off.
