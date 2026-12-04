# Cycle 2, Round 2 — Design Critic Report

**Review status: COMPLETE**  
**Scope: complete M0–M2 design implementability and mandatory Studio task allocation; M3 remains separately gated.**

| Severity | Count |
|---|---:|
| Blocker | 0 |
| Major | 0 |
| Nit | 0 |

**No actionable design findings identified. No finding IDs issued.** The reviewed design is sufficiently specified to proceed to its planned implementation and qualification gates. This is a design assessment; it does not certify native execution, Studio integration, or product acceptance.

## Reviewed target and integrity

Reviewed frozen target:

`specs/024-rtl-verification-studio/egm/cycles/cycle-2/round-2/design_draft.md`

| Identity | Verified SHA-256 |
|---|---|
| Canonical design | `e048f36264d77eb60eb5da9db0a39d62d3749189c66107da8043bd51bcb3797e` |
| Frozen content set | `3753280b93e2b418990819232742b689ccc74abab199f4e6ae9381c01fa018be` |
| Original target manifest bytes | `e18ee284920bfdb7429d74704bd8db45a074909692030ed3fccb95844199720c` |

All **63 manifested files** matched their original-byte SHA-256 and size before review and again after review. The final verification found **zero mismatches**. The canonical target and content-set hashes matched the assigned identities.

## Architectural assessment

### 1. The feature standard is addressed

The design explains the functional lane, its motivation, the selected architecture, alternatives and their tradeoffs, explicit non-goals, implementation boundaries, failure behavior, security assumptions, capacity limits, and acceptance stages. It distinguishes the bounded M55/APB3 reference from future public IP qualification and the user’s private target. The concrete exclusions prevent the reference result from becoming an unsupported claim of broad SoC or Palladium equivalence.

The standard’s requirement that a fresh implementer understand the proposal is met by the canonical design and its frozen supporting contracts. The contracts contain implementation decisions where prose alone would have been insufficient: exact XDL resources, admitted substitutions, finite lifecycle phases, identity preimages, original-byte artifact requirements, result precedence, endpoint envelopes, and task-local completion conditions.

Relevant scope: `design_draft.md` §§1–6, §§11–15; `contracts/reference-xdl.md`; the frozen Studio companion.

### 2. Public runtime integration has a coherent ownership and control model

The proposed lifecycle fits the selected public SDK boundaries. Process acquisition occurs in one designated phase, and the provider retains the original public child handle before subsequent work can fail. The design does not require an unavailable process exit-code accessor, private PID recovery, signal-by-PID fallback, or a new service instance to regain ownership.

The startup budget is shared across callbacks rather than renewed for each phase. Control delivery, owner intent selection, and cleanup have explicit ordering rules. The stop supervisor can operate while synchronous startup is in progress, and the design accounts for public state-version conflicts without replacing the original service or renewing the cleanup deadline.

The distinction between HTTP command acceptance and verified provider receipt is material and clearly stated. The proposal promises the cleanup budget from the observable provider boundary, preserves late-command reconciliation, and does not rely on a nonexistent acceptance-time callback.

Capture completion also has an explicit race policy: a verified capture does not establish successful delivery when the original process has already been observed to exit unexpectedly. Valid observed data can survive lifecycle or cleanup failure without converting that failure to success.

Read-only inspection of the pinned public process and runtime implementation supported these integration assumptions.

Relevant scope: `contracts/runtime-and-evidence.md`, especially the lifecycle, control, readiness, completion, and cleanup sections; pinned platform `src/xverse/maestro/execution/process.py` and `runtime.py`.

### 3. Identity and enrollment decisions are sufficiently concrete

The identity chain separates source provenance, build qualification, stable host installation, prepared launch, generated scripts, and retained evidence. The explicit preimages make those distinctions implementable and avoid circular dependencies:

- Native qualification identities are constructed before launch and do not claim Studio execution authority.
- Stable installation identity binds the selected trust record, actual implementation bytes, anchored host bindings, admitted runtime closure, and selected build.
- Generated-script identity is measured from both rendered originals before acquisition, and those scripts do not contain their own digest or a future provenance digest.
- Original receipt and provenance bytes remain authoritative; readers may not regenerate historical evidence from current templates or installation state.

The independently selected trust record prevents a package from authorizing itself. Mutation handling also has a defined lifecycle: an observed enrollment change latches admission unavailable until explicit restart or re-enrollment, so restored bytes do not silently revive old preflight authority.

The large Renode closure is handled separately from the public process helper’s smaller fixed-file limits. The design does not assume that all runtime files can be inserted into that helper’s bounded installation list.

Relevant scope: `contracts/trust-record.md`, `contracts/installation-identity.md`, `contracts/qualification-identities.md`, `contracts/build-receipt.md`, `contracts/verification-receipt.md`, `contracts/rtl-source-identity.md`, and their complete examples.

### 4. Mandatory Studio work is allocated into M1

The Studio allocation includes the first usable application path. Enrollment inventory and receipt inspection precede run evidence, so first-project authoring does not depend on a run that has not yet occurred. The typed panel has an explicit way to apply the real enrolled tuple to the two affected source documents.

The design acknowledges the existing per-document save boundary and specifies revision handling, readback, partial-save recovery, stale-response rejection, and mixed-tuple refusal. It does not assume a multi-document transaction that the selected project service does not provide.

The task dependency order is coherent. Provider preparation and lifecycle work precede verified result interpretation; the complete browser workflow depends on the actual runtime and result path. **STV-T005 is a mandatory M1 exit**, including positive and expected-negative browser flows, enrollment application, partial-save recovery, reconnect, and retained readback. M0 native qualification does not stand in for that obligation.

The implementation allowlist contains **84 unique repository/path pairs: 31 platform paths and 53 Studio paths**. Every path has task ownership. Shared-file serialization and amendment requirements are explicit, and no M3 production expansion is silently included.

Relevant scope: `design_draft.md` §§10–12; `implementation-files.json`; `contracts/enrollment-authoring.md`; all four frozen Studio companion documents; pinned Studio project and descriptor seams.

### 5. Evidence, trace, import, and comparison semantics preserve uncertainty

Hardware observations and public lifecycle evidence have separate ownership and meaning. The fixed Argus annotation recipe avoids treating a run ID as an event-reference correlation ID. The retained protocol probe is explicitly limited to public writer/finalize/read compatibility; it is not presented as real hardware or Studio proof.

M2 tracing has a bounded native sink, explicit cycle origin and reset inclusion, a fixed signal set, a deterministic close mechanism, and distinct complete/partial/unavailable outcomes. Exhausting trace limits does not stop HAL observation or fabricate samples. The design explicitly avoids inferring RTL cycles from requested Renode duration.

External evidence admission preserves original bytes and labels normalization as a supplied assertion. Integrity verification does not become a claim of vendor authenticity. Comparison precedence is defined for missing observations, incompatible identities, differing selected values, and equality limited to selected functional fields. Original comparison records remain immutable while current source integrity is rechecked; later availability cannot fill previously null original pins.

Retention and capacity are finite: cumulative execution claims, imports, comparisons, response sizes, event counts, metadata artifacts, and VCD bytes have explicit limits. The refusal behavior preserves old evidence rather than deleting or rotating ownership state to regain capacity.

Relevant scope: `contracts/runtime-and-evidence.md`; `contracts/argus-protocol-probe.md`; `contracts/import-result.md`; `contracts/comparison-result.md`; their schemas; `design_draft.md` §§9–11.

## Remaining gates are implementation evidence requirements

The following remain consequential, but they are explicitly planned qualification or acceptance gates rather than missing design decisions:

- M0 must demonstrate the exact direct-process, no-listener capture/wait/stop recipe on the selected native host.
- M1 must demonstrate real public lifecycle dispatch, capture retention, cleanup behavior, authoritative result interpretation, and the complete Studio browser workflow.
- M2 must demonstrate bounded native tracing, artifact integrity and download behavior, retained reads, import/comparison semantics, rerun admission, and affected regressions.
- M3 public IP and private-target work remain outside this implementation authorization until their separate inputs and review gates are satisfied.

No pending `NOT_RUN` native or product acceptance item was counted as a design defect. The frozen plan does not claim those gates have already passed.

## Full-read and isolation attestations

I completely read:

- The assigned Design Critic persona.
- The complete feature-spec standard.
- `target-manifest.json`.
- **Every one of the 41 `requiredFullReads` members, totaling 837,632 original bytes.**

The required reads covered the canonical design, source and baseline inventories, the complete implementation allowlist, all required runtime/identity/enrollment/import/comparison/qualification contracts and schemas, all required JSON examples, all four Studio companion documents, and all six canonical XDL templates. JSON compact serialization retained every field and value. An initially truncated combined output was re-read in smaller consecutive chunks; no required material remained unread.

Additional inspection was limited to frozen supporting material and read-only source inspection at the assigned pinned revisions:

- Platform: `7e6f91e385f836f0f0e944b8c830aee930f5c771`
- Studio: `00569aaef5bf5a52de5199cd6ffa947656af7989`

I did not read the current unfrozen plan, review status, prior review reports, other agents’ reports, personal context, or unrelated instructions. I used no collaboration calls. I made no edits and executed no builds, product tests, native applications, browser sessions, or app workflows. Arithmetic checks were confined to hashes, sizes, schema consistency, and allowlist structure.

**Final disposition: COMPLETE design review; 0 Blockers, 0 Majors, 0 Nits.**
