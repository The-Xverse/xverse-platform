# Round-4 Goldfish Design Critic Report

**Disposition:** Complete review. **No Blocker or Major finding identified for M0–M2 design implementability. One Nit remains.** This is a design assessment, not implementation acceptance or evidence that the planned native/browser tests pass. M3a and M3b remain separately gated.

**Target:** `design_draft.md` in the frozen `egm/reviews/round-4` package.  
**Target SHA-256:** `7b7779d00debabb3634e819988e53e10b64be6505ec8b175574f6c7b44609407`

## Findings

### G4-D-001 — Nit — Reconcile the top-level provider-evidence budget with the detailed artifact budget

**Affected scope:** `design_draft.md:263`; `contracts/runtime-and-evidence.md:118,134`.

**Evidence:** The design states “provider evidence<=128events and1MiB excluding the optional8MiB VCD.” The detailed contract separately permits an event stream of up to1MiB and metadata artifacts of up to1.25MiB. Those artifacts include a build receipt of up to1MiB, provenance of up to64KiB, source provenance of up to64KiB, capture of up to16KiB, and optional trace status. Thus, the top-level statement does not accurately describe the detailed contract’s permitted retained footprint.

**Impact:** An implementer using the top-level sentence as an aggregate cap could reject artifacts otherwise admitted by the detailed contract. An implementer using the detailed contract could exceed the apparent top-level promise. This is a bounded documentation inconsistency, not an identified ownership or execution-authority defect.

**Concrete repair:** Change `design_draft.md:263` to distinguish the **event-stream cap of1MiB**, **aggregate metadata-artifact cap of1.25MiB**, and **separate optional VCD cap of8MiB**. Preserve the detailed manifest and individual-file limits. Do not describe1MiB as the aggregate provider-evidence allowance.

## Architectural assessment

The written plan addresses the feature-spec standard’s main questions: user problem, goals and exclusions, architecture, concrete alternatives and trade-offs, security boundaries, resource limits, failure handling, and implementation gates.

Source inspection found the proposed public seams consistent with the selected baselines:

- The SDK provides the preparation, lifecycle, original-child observation/stop, and persistent-service mechanisms the plan selects. The plan correctly accommodates the lack of a public exit-code accessor and process-tree authority.
- The existing Studio installed-provider and `BackendTask` paths support the proposed integration. The asynchronous signed-command contract matches `Runs.command` and terminal reconciliation; the document expressly limits its stop budget to verified provider receipt.
- The static blueprint followed by revision-checked document PUTs fits the current authoring APIs. Its partial-save and stale-input behavior is explicitly fail-closed.
- Separate hardware Argus ownership avoids private Maestro writer access. Import/comparison contracts distinguish immutable original records from current integrity and retain their user-normalization qualification.
- The inspected reference firmware, RTL, platform, and adapter support the stated register map, IRQ-negative signature, and proposed wrapper interception seam. Actual direct capture and bounded tracing remain qualification gates.

## Completion and isolation attestation

- **Required full reads:** **24/24 completed**, including every schema and all six XDL templates. No required-read truncation remains unresolved.
- **Manifest verification:** **40/40 listed files matched both SHA-256 and byte size**, checked at the beginning and again at completion.
- **Baseline identities verified:** platform `7e6f91e385f836f0f0e944b8c830aee930f5c771`; Studio `00569aaef5bf5a52de5199cd6ffa947656af7989`. Relevant reference source was read with `git show` at `70ca4217a417bd67c3a6d84a8010319c40812266`, rather than treating its documentation successor as executed source.
- Read the designated Design Critic persona and feature-spec standard.
- No production or review writes; no tests, builds, native execution, browser actions, or external research.
- No other review reports or rounds, later canonical drafts, parent history, personal context, memory, or private author answers were accessed. No collaboration, agent-status, or spawn tools were called.

**Counts:** Blocker **0** · Major **0** · Nit **1**.
