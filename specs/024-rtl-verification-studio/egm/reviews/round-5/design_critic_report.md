# Round 5 Design Critic Report

**Disposition: COMPLETE — clean for the reviewed M0–M2 design scope.**

I found **no unsettled Blocker or Major design finding**, and no Nit requiring a `G5-D-nnn` entry. This is a design-review result. It does not establish implementation completion, native qualification, Studio acceptance, or Palladium equivalence.

| Severity | Count |
|---|---:|
| Blocker | 0 |
| Major | 0 |
| Nit | 0 |
| **Total findings** | **0** |

## Target and integrity

Frozen review root:

`/workspace/scratch/07665dbffb15/xverse-platform-egm/specs/024-rtl-verification-studio/egm/reviews/round-5`

Reviewed target: `design_draft.md`, version `1.0-review-candidate-5`.

**Verified target SHA-256:**

`5abba26cc87af093fd0095cb6958478e2705ce3d1a74547a29e42a14467ab581`

I independently read and hashed all **43** files listed in `target-manifest.json`, compared both their byte sizes and SHA-256 values with the manifest, and repeated that verification at the end of the review. **43/43 matched; no mismatches or missing files.** The manifest’s target hash equals the requested hash.

The selected repository HEADs also matched:

| Repository | Observed HEAD |
|---|---|
| Platform candidate | `7e6f91e385f836f0f0e944b8c830aee930f5c771` |
| Studio candidate | `00569aaef5bf5a52de5199cd6ffa947656af7989` |
| Reference checkout documentation successor | `da919e73a9f5e87201cfa568461cbc78cfb9121e` |

Reference implementation inspection used `git show` at the specified executed source revision, **`70ca4217a417bd67c3a6d84a8010319c40812266`**, rather than assuming the documentation successor was a new execution.

## Findings

**None. No `G5-D-nnn` findings are assigned.**

The following assessment explains the clean result and its boundaries.

### Architecture and authority are sufficiently specified

The design answers the feature-spec standard’s applicable core questions: the user problem and success conditions, goals and non-goals, component ownership, integration boundaries, concrete alternatives, and principal risks and limitations. The alternatives table gives technical and scope reasons for the choices without treating the reference experiment as a general emulator replacement. The rollout and later-target gates retain the distinction between reference capability and the user’s actual IP/HAL. Relevant scope: `design_draft.md:8–16, 58–100, 396–428`.

The enrollment boundary does not let a self-consistent package authorize itself. The host selects an independent trust file; one complete trust entry binds the manifest, receipt, executable artifacts, source identities, tool identities, trace capability, and Renode closure. The launcher’s single actual bundle cannot turn all allowed trust entries into executable inventory. Current-byte checks and preflight invalidation remain backend responsibilities. Relevant scope: `contracts/trust-record.md:5–40`; `contracts/enrollment-authoring.md:20–71, 120–126`.

### The lifecycle uses the selected public API coherently

The specified nine-phase graph represents three logical units while assigning the sole native acquisition to CPU start. Reverse cleanup retains the original child and releases it before its dependent staging. The aggregate startup deadline, separate runtime timer, cooperative cleanup limit, unknown-ownership fence, and unavailable public exit code are explicit. Relevant scope: `contracts/runtime-and-evidence.md:31–83`; `contracts/reference-xdl.md:97–113`.

Source inspection supports the proposed use of the selected SDK:

- `PublicExecutionService.start` retains attempted acquisitions before dispatch, checks cancellation between phases, and performs failure cleanup.
- `stop` selects cancellation before waiting for the serialized operation path, permitting the planned supervisor/Event cooperation during synchronous startup.
- `OwnedChild` exposes observation and original-handle stop, without a public exit-code accessor or process-group control.
- The public service’s cleanup remains cooperative; the design does not present it as a hard real-time termination guarantee.

Source basis: platform `src/xverse/maestro/execution/runtime.py:310–522, 594–614` and `process.py:61–187`.

The Studio control contract also matches the inspected asynchronous `command.json` channel. It explicitly places precedence and the five-second budget at verified provider receipt, preserves the first owner terminal intent, and allows existing reconciliation to report `RUN_TERMINAL_BEFORE_COMMAND` for a late command. It does not require an absent acceptance-time callback or an unauthorized generic dispatch change. Source basis: Studio `runs/service.py:1061–1149, 1176–1272`; contract scope: `contracts/runtime-and-evidence.md:49–61`.

### The qualification receipt closes the build-to-enrollment link

The new receipt specifies one unambiguous canonical digest preimage: the complete embedded `build-receipt.json.verification` object. It excludes its own digest and later enclosing identities, avoiding a hash cycle. Explicit qualification selection, current-input rechecks, exact test rosters, retained direct ready/capture bytes, normal-stop witnesses, and independent trust binding are all described. Package-validator tests use inert fixtures, avoiding a dependency on an already qualified real package. Relevant scope: `contracts/verification-receipt.md:5–99`.

I read the normative `requiredCaseIds` roster and checked its six RTL scenario names and ten preserved runner methods against the selected reference source. The RTL scenarios are correctly distinguished from the single `rtl_contract` CTest node. The old runner does not supply the new receipt or direct-capture qualification, and the package accurately treats that work as future M0 implementation.

I also recomputed the synthetic example’s canonical receipt size and digest:

- **11,985 bytes**
- `sha256:4caf8122c593be4852f4ba9710b5b76847ecea5f9855e0b19199153b75ef7515`

Those match the example. I decoded and hashed its four embedded ready/capture objects; their stated sizes and digests match their bytes. These checks concern document identity only. The example’s synthetic status remains explicit.

### Evidence, authoring, and comparison preserve their boundaries

The two-source Argus allocation respects the absence of a public Maestro artifact-ingestion hook. The hardware annotation contract now fixes event-reference semantics, source identities, byte limits, retained provenance, and independent firmware/case/lifecycle/cleanup/integrity axes. Its protocol-only probe is not promoted into native or Studio evidence. Relevant scope: `contracts/runtime-and-evidence.md:85–136`; `contracts/argus-protocol-probe.md:3–32, 67–71`.

The authoring contract resolves the static-blueprint problem with unresolved tokens followed by an explicit, complete enrolled tuple. Its Deployment-then-Scenario saves use existing document APIs and revision chaining, disclose the lack of a two-document transaction, and define recovery from partial or ambiguous saves. Source inspection confirms that project creation consumes static examples and source saves use the existing revision mechanism. Relevant scope: `contracts/enrollment-authoring.md:73–124`; Studio `projects/service.py:300–385, 425–439`.

The external-import and comparison contracts retain immutable original records separately from freshly checked integrity. Strict request shapes, source-byte identity, idempotent retry behavior, capacity limits, compatibility precedence, phase-specific firmware verdicts, and user-normalization qualifications are specified. Missing or changed sources cannot become equal through defaults or historical cached validity. Relevant scope: `contracts/import-result.md:20–151`; `contracts/comparison-result.md:16–147`.

## Required-read attestation

**27/27 required files were read in full**, including all schemas, all six XDL templates, and the complete new verification-receipt document, schema, examples, and normative roster.

| # | Required file |
|---:|---|
| 1 | `design_draft.md` |
| 2 | `contracts/runtime-and-evidence.md` |
| 3 | `contracts/trust-record.md` |
| 4 | `contracts/reference-xdl.md` |
| 5 | `contracts/linux-regression-selection.md` |
| 6 | `contracts/rtl-profile.schema.json` |
| 7 | `contracts/capture.schema.json` |
| 8 | `contracts/provenance.schema.json` |
| 9 | `contracts/comparison-result.md` |
| 10 | `contracts/comparison-result.schema.json` |
| 11 | `contracts/import-result.md` |
| 12 | `contracts/import-result.schema.json` |
| 13 | `contracts/enrollment-authoring.md` |
| 14 | `contracts/enrollment.schema.json` |
| 15 | `contracts/argus-protocol-probe.md` |
| 16 | `contracts/verification-receipt.md` |
| 17 | `contracts/verification-receipt.schema.json` |
| 18 | `contracts/verification-receipt-examples.json` |
| 19 | `implementation-files.json` |
| 20 | `sources.md` |
| 21 | `baseline-inventory.json` |
| 22 | `contracts/reference-xdl/scenario.xdl.template.json` |
| 23 | `contracts/reference-xdl/experiment-lite-profile.xdl.template.json` |
| 24 | `contracts/reference-xdl/rtl-verification-profile.xdl.template.json` |
| 25 | `contracts/reference-xdl/deployment.xdl.template.json` |
| 26 | `contracts/reference-xdl/component.xdl.template.json` |
| 27 | `contracts/reference-xdl/system.xdl.template.json` |

JSON schemas and inventories were read in complete compact representations where useful; no keys or values were omitted. Output truncation occurred in combined inventory/source reads. I fetched the omitted portions subsequently. **No required-read gap remains.**

I also read the designated Design Critic persona and feature-spec standard in full.

## Isolation and execution attestation

- Reviewed as a fresh delegated critic without parent conversation history or private author answers.
- Did not read other review reports, other rounds, later canonical design documents, personal context, or memory.
- Did not call collaboration tools, agent-status tools, or spawn another agent.
- Used the frozen packet and selected repository source objects for substantive inspection.
- Made **no workspace writes or edits**.
- Ran **no tests, builds, native tools, browser sessions, or external research**.
- Read-only operations were file inspection, JSON decoding for complete document inspection, hash/size calculations, and Git source/identity inspection.
- Did not execute retained probes, qualification recipes, or source test bodies.

## Remaining gates

The clean review leaves the package’s stated implementation gates intact: M0 must implement and pass actual direct-apphost qualification; M1 must demonstrate the real Studio/backend/public-Maestro/native/Argus path; M2 must qualify bounded tracing and the implemented import/comparison behavior. M3a public-IP admission and M3b private-target intake remain separate. Their future or `NOT_RUN` status is disclosed by the design and is **not** a finding against this M0–M2 implementation plan.
