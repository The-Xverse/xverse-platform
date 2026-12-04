# Sources and baseline inventory — capability 024

Status: **plan only**. Inspected 2026-11-27. The machine-readable companion is [baseline-inventory.json](baseline-inventory.json). Source inspection identifies available contracts; it does not establish a new live capability, accept a candidate, or authorize publication.

## 1. Selected source pair

| Source | Repository / revision | Evidence and disposition |
| --- | --- | --- |
| SRC-01 | The-Xverse/xverse-platform, `studio/autoverse-sdk-build-fixes` at `7e6f91e385f836f0f0e944b8c830aee930f5c771` | Selected SDK candidate for024. It contains public Maestro execution/recovery and Argus APIs used by the selected Studio. Existing022/023 acceptance remains scoped to those capabilities. |
| SRC-02 | The-Xverse/xverse-studio, `feat/autoverse-reproduction-guide` at `00569aaef5bf5a52de5199cd6ffa947656af7989` | Selected Studio implementation candidate. Its branch name understates the app/provider/evidence implementation. New hardware workflow acceptance is NOT_RUN. |
| SRC-03 | The-Xverse/xverse-platform, remote main at `7fab6a290c3731533c2b88517158055c768b9d4e` | Historical reference base;15 commits behind SRC-01. Do not select it merely because it is named main. |
| SRC-04 | The-Xverse/xverse-platform, `studio/autoverse-sdk-12615d4` at `12615d402ba16cde3cd48c55b70aca464ea90261` | Direct predecessor of SRC-01, one commit behind; SDK build-prerequisite changes separate the two. |
| SRC-05 | The-Xverse/xverse-platform reference source at `70ca4217a417bd67c3a6d84a8010319c40812266` | Executed bounded Cortex-M55/APB3 proof; separate lineage based on SRC-03. It is not an installed platform or Studio provider. |
| SRC-06 | The-Xverse/xverse-platform evidence packet at `da919e73a9f5e87201cfa568461cbc78cfb9121e` | Retains source SRC-05's original run and independently scoped review/supplemental results; documentation packaging did not rerun the experiment. |

Source-level compatibility proof: SRC-02 `services/studio-api/pyproject.toml`, `config/platform-compatibility.json`, and `services/studio-api/src/xverse_studio/xdl/__init__.py` all pin SRC-01's exact revision. The provider code imports `xverse.maestro.execution` public types that exist at that pin. `config/platform-compatibility.json` expressly does not grant runtime admission. M0 must resolve the actual locks and verify the assembled candidate before implementation claims; package version0.4.0 alone is insufficient.

Primary links: [SDK](https://github.com/The-Xverse/xverse-platform/tree/7e6f91e385f836f0f0e944b8c830aee930f5c771), [Studio](https://github.com/The-Xverse/xverse-studio/tree/00569aaef5bf5a52de5199cd6ffa947656af7989), [Studio dependency](https://github.com/The-Xverse/xverse-studio/blob/00569aaef5bf5a52de5199cd6ffa947656af7989/services/studio-api/pyproject.toml), [SDK compare](https://github.com/The-Xverse/xverse-platform/compare/7fab6a290c3731533c2b88517158055c768b9d4e...7e6f91e385f836f0f0e944b8c830aee930f5c771).

Historical Studio sources are not the selected baseline: remote main `9b1d5fe0772feb8bf6110eae5eddb2c1d393588d` is an initial scaffold; `implement/studio-m0-m4` at `5e19ac1bb00f761785b22302945957b96d0b5ff6` is243 commits behind SRC-02. Its reference-only dispatch limitation must not become a fictional current refactor task.

## 2. Numbering, instructions, and frozen Windows lane

SRC-01 already contains `specs/022-maestro-public-execution` and `specs/023-maestro-released-recovery`;024 is the next unused platform number. SRC-05's `specs/022-m55-rtl-cosim` collides by number. Preserve that reference history; M0 must explicitly port/renumber applicable artifacts without overwriting SDK022 or pretending the two are one capability. SRC-02 has only `specs/001-industry-agnostic-studio`;002 is the next unused Studio number. Companion002 should allocate additive implementation work and cross-link platform024/Studio001 contracts, not duplicate the canonical platform M0 specification. Existing Studio001 task IDs T001–T100 and their histories remain intact.

Engineering source witnesses:

- Platform `AGENTS.md` and `docs/architecture/XVERSE_VNEXT_ARCHITECTURE_AND_CODEX_GUIDANCE.md` at SRC-01. The required `.specify/memory/constitution.md` and `.specify/commands/speckit.plan.md` are absent at that pin/selected checkout. M0 must reconcile this source gap; do not invent or copy an unrelated constitution.
- Studio `AGENTS.md`, `.specify/memory/constitution.md` version1.2.0, and `specs/001-industry-agnostic-studio/{spec,plan,tasks,acceptance,sources}.md` at SRC-02. Preserve the existing industry-neutral React/TypeScript + native FastAPI architecture, authoritative XDL, ownership, and evidence contracts.
- [Studio ADR-0069](https://github.com/The-Xverse/xverse-studio/blob/00569aaef5bf5a52de5199cd6ffa947656af7989/docs/architecture/ADR-0069-windows-work-hold.md) at SRC-02 records an active explicit user freeze on all Windows implementation, tests, provisioning, packaging, compatibility, and acceptance work. The new024 request does not lift it. Preserve existing requirements and evidence; create no Windows work or new Windows gate.
- [PublicExecutionService](https://github.com/The-Xverse/xverse-platform/blob/7e6f91e385f836f0f0e944b8c830aee930f5c771/src/xverse/maestro/execution/runtime.py) at SRC-01 independently rejects non-Linux hosts with `MPX-RUNTIME-OS-UNSUPPORTED`. Studio `platform_observability/argus.py::ArgusSources.capture` at SRC-02 also rejects unsupported non-Linux reads. These provider/reader boundaries do not redefine Studio's native core-host requirements.

The historical Autoverse validation scope in Studio AGENTS does not establish hardware verification. This user-authorized024/002 scope needs its own reference/real-IP evidence while preserving earlier Autoverse obligations. No acceptance status is inherited.

## 3. Concrete source seams

All Studio Python paths in this table are relative to `services/studio-api/src/xverse_studio/` at SRC-02; SDK paths are relative to `src/xverse/` at SRC-01.

| Responsibility | Existing path and callable/type | Allocation for024/002 |
| --- | --- | --- |
| Installed provider | Studio `api/app.py::create_app(..., installed_providers=None)` → `runs/service.py::Runs(..., installed_providers=None)`; `providers/descriptors.py::validate_installed_binding` | Add a host-installed provider; generic dispatch already supports it. Proposed package `providers/renode_verilator/` is new work, not an existing implementation. |
| Provider callbacks | `descriptor()`, `readiness(documents, compiled, provider_id, provider, active_count)`, `controls`, `installation`; `prepare_backend_task(root)` or `worker_module`; optional `run_metadata(config)`, `close_backend_owner()` | Readiness returns checks/diagnostics/configuration/limits. Fixed host enrollment supplies paths and commands; imports do not install/run providers. |
| Persistent owner | Studio `providers/backend_task.py::BackendTask`; `providers/autoverse/platform_owner.py`; `host/launcher.py` | Reuse original task/process identity and persistent public-service lifetime. A live backend PID is not task liveness. Keep lost ownership/acknowledgement unknown. |
| Public Maestro preparation | SDK `maestro/execution/{inspection,admission,planning}.py`: CanonicalSubmission, InspectionHost, EffectiveConfiguration, prepare_execution, plan_lifecycle | Preserve original source, input-semantic and plan identities; reject unsupported/ignored fields before activation. Pure preparation does not issue permission. |
| Runtime | SDK `maestro/execution/runtime.py`: RuntimeProvider, PublicExecutionService, RuntimeContext, PhaseReceipt; `permissions.py::HostExecutionPermit` | Implement bounded dispatch/cleanup/observation over actual owned resources; no private runtime imports. Call start/read/observe/stop through the public service. |
| Artifacts and native bindings | Studio `catalog/__init__.py::ArtifactRegistration`, `projects/local_bindings.py::LocalBindings`, `api/local_bindings.py` | Existing firmware/model/executable-component/data metadata and private local bindings are inert. Actual hash/toolchain/ISA/source-closure verification belongs to admission. |
| XDL/profile | Studio `xdl/__init__.py::XDLAdapter`, `profiles/__init__.py::ProfileRegistry`, `profiles/native-runtime-v1.schema.json`, `xdl/edits.py` | Add explicit namespaced hardware semantics and preserve one executable source. Register exact schemas in both authoritative adapter and registry. No second UI configuration language. |
| Run/preflight/results | Studio `runs/service.py`, `api/app.py`, `api/reruns.py`, `evidence/{reader,query}.py` | Reuse exact snapshots, idempotent run/command handling, SSE/resync and frozen reruns. Process exit, HAL verdict, cleanup and evidence status stay distinct. |
| Comparison/exchange | Studio `comparison/{observations,runs}.py`, `assertions/evidence.py`, `api/{advanced,evidence_exchange}.py` | Add admitted hardware/Palladium interpretation. Matching field names or hashes do not admit numeric semantics or confer execution authority. |

RuntimeProvider methods are `prepare_effective_configuration(submission, inspection)`, `lifecycle_phases(configuration, prepared)`, `validate_runtime(configuration, prepared)`, `dispatch(phase, configuration, context)`, `cleanup(phase, configuration, context)`, and `observe_runtime(configuration, context)`. `PublicExecutionService.start(prepared, graph, permit, *, idempotency_key)` requires exact host-bound inputs; read/observe/stop use the run identity and expected state version where specified. See baseline-inventory.json for exact signatures and source locators.

## 4. Public evidence surface and limits

SRC-01 `src/xverse/argus/__init__.py` exports EvidenceStore, EvidenceRun, EvidenceReader, EvidenceLimits, EvidenceManifest and diagnostics. Concrete safe public operations:

```text
EvidenceStore.open_run(root, *, run_id, plan, run_envelope=None,
    source_byte_digests=None, limits=None, obligations=(), clocks=None)
EvidenceStore.read_run(root, *, limits=None)
EvidenceStore.read_records(root, *, limits=None, checkpoint=None)
EvidenceRun.append_event(*, event_id, producer_id, event_kind, ...)
EvidenceRun.record_artifact(relative_path, *, media_type='application/json',
    schema_version='1.0', role='evidence')
EvidenceRun.flush_buffer(); EvidenceRun.finalize(); EvidenceRun.abort(reason=...)
EvidenceReader.records(); EvidenceReader.metric_inputs()
EvidenceReader.export_json(); EvidenceReader.export_jsonl()
```

`record_artifact` hashes/indexes an already present confined regular file; it neither creates nor decodes a waveform. The reader preserves recorded versus assessed evidence states and verifies indexed bytes without rewriting history. It computes no metric and infers no cross-clock conversion. The producer must enforce trace byte/time bounds; artifact count limits alone are insufficient.

**Selected evidence allocation:** Maestro retains sole ownership of its lifecycle store. The provider owns a separate fresh `<runId>.hardware.argus` root under the host-owned run area, created through public EvidenceStore, with the same run ID and compiled plan identity. Studio registers two distinct bounded opaque source IDs, one for lifecycle and one for hardware, and exposes a typed hardware reader. Neither root is selected from imported metadata. ArgusBinding source IDs allow letters/digits/dot/underscore/hyphen, start alphanumeric and are at most128 characters; a colon-qualified ID is invalid.

PublicExecutionService exposes no general artifact-ingestion or writer handle. Do not access private `_Run.evidence`, mutate its manifest, or open a competing writer at its root. NativeObservationBatch validates actual declared flows/routes/observation shapes; do not wrap APB observations in a fictional native X-COM projection.

Minimal **planned integration shape**, derived from public APIs and not executed024 evidence:

```python
from xverse.argus import EvidenceStore

# Host/provider has already admitted this fresh root, current hashes and bounds.
# Use the compiler's complete plan; there is no public EvidencePlan constructor.
plan = prepared.inspection.to_data()['plan']
writer = EvidenceStore.open_run(
    hardware_root,  # fresh <runId>.hardware.argus; do not pre-create/reuse it
    run_id=prepared.submission.run_id,
    plan=plan,
    source_byte_digests=verified_source_hashes,  # name -> lowercase SHA256 hex
    limits=hardware_limits,  # explicit EvidenceLimits, within reader capacity
    obligations=(),  # new hardware completeness contract supplies its own checks
    clocks=initial_source_clocks,
)
writer.append_event(
    event_id=event_id, producer_id=provider_id,
    producer_sequence=sequence, event_kind='annotation',
    clocks={'source': observed_source_clock},
    extensions={'io.xverse.rtl.verification': hardware_record},
)
writer.flush_buffer()  # appended-line durability point
# After a bounded raw trace is safely staged inside this provider-owned root:
writer.record_artifact(trace_relative_path, media_type=trace_media_type,
                       schema_version=trace_schema_version, role='evidence')
# Finalize after declared completeness/byte/ownership checks; abort on failure.
manifest = writer.finalize()
reader = EvidenceStore.read_run(hardware_root, limits=hardware_reader_limits)
records = reader.records()
```

The `io.xverse.rtl.verification` namespace and `hardware_record` are proposed024 schema work, not an existing Argus hardware decoder. The typed record must preserve schema version, producer kind, run/plan/input/source/installation identities, observed fact and completeness/clock information defined by the new contract. Unknown required fields/versions must block interpretation. Argus event kinds are run-opened/run-closed/run-failed/observation/snapshot/annotation; lifecycle kinds are writer-owned, while annotation plus the namespaced extension avoids pretending that a raw bus transaction is an existing native observation envelope. Calling finalize establishes its recorded/assessed obligations, not a HAL functional pass.

`initial_source_clocks` and each event clock use the public shape `{'source': {'domain': domain_id, 'unit': declared_unit, 'value': observed_finite_number}}`. For distinct Renode modeled time and RTL cycle counters, declare separate clock domains; use the source's actual unit/value and never infer CPU-cycle equivalence or timing alignment. Optional producer_sequence, correlation_id and causation_id must come from actual recorded relations. Link the two source envelopes by shared run/plan identity; do not manufacture an in-store causal predecessor from a different root.

EvidenceStore verifies the supplied plan's apiVersion/planVersion and digest with the authoritative `xverse_xdl.experiment_plan.plan_matches_digest`; it generates the manifest. Do not construct a synthetic manifest or placeholder digest. Public source locators at SRC-01: `src/xverse/argus/{api,planbinding,schema,clocks,writer,reader,limits}.py`. Manifest creation is private implementation behind open_run; callers depend on the public API. read_records supports an optional reader-produced checkpoint only for unchanged verified prior bytes; it is not simulation replay or a resume token for execution.

SRC-02 `platform_observability/argus.py` supplies `ArgusBinding(source_id, root, run_id, plan_digest)` and `ArgusSources(bindings=()).capture(source_id)` / `.read(source_id, *, limit=100, cursor=None)`. Only trusted host code selects roots. Captures bound records4096, artifacts64, source bytes64MiB, manifest1MiB, and retain source witnesses and independent recorded/assessed verdicts. Raw captures are internal, not browser payloads.

`platform_observability/views.py` supplies `PlatformEvidenceBinding(source, input_semantic_digest, provider_id, installation_digest, implementation_digest, endpoint_owners=(), payload_codecs=())` and `PlatformViews.read(binding, query)`. Existing `provider.platform_evidence_binding(run, snapshot)` connects this to Runs. Current views are orchestration/communications/evidence, with finite-number and Boolean UTF8 payload codecs; waveform/Palladium decoding is new work. Preserve the distinction that Argus `plan.semanticDigest` binds the compiled plan while Studio retains a separate input semantic digest.

Current ArgusSources.capture returns accepted records/statuses/source witness, not an artifact index or trace bytes. The new typed hardware reader must explicitly project the public `EvidenceReader.manifest['artifacts']`, preserve verified hash/size/role/schema identity, and expose only bounded opaque artifact IDs/ranges through its new versioned contract. It must not offer an arbitrary filesystem path endpoint or assume an existing waveform route. Original evidence remains immutable and reader failure stays visible.

Current `api/evidence_exchange.py` accepts its bounded manifest/snapshot/run/report/evaluations/annotations envelope plus `evidence/reference.jsonl`; it does not accept arbitrary VCD/FST/Palladium files. ADR-0062 preserves original integrity separately from unavailable reader interpretation. ADR-0066 blocks unsupported numeric comparison with `COMPARISON_EVIDENCE_UNSUPPORTED`. New import contracts must retain inert original evidence, digests, provenance, compatible case/configuration/clock semantics and gaps; they must not relabel external evidence as studio.reference.

## 5. UI and verification anchors

Reuse current frontend `apps/studio-web/src/features/`: catalog/ArtifactRegistrationForm.tsx; deployments/DeploymentComposer.tsx and ResolutionPanel.tsx; preflight/PreflightReview.tsx; runs/RunControls.tsx and RunStartupStatus.tsx; results/ResultsView.tsx, FrozenInputs.tsx, RecordedObservationRecords.tsx and PlatformViews.tsx; comparison/ComparisonWorkspace.tsx; exchange/EvidenceInspection.tsx. Keep generated `packages/contracts/{openapi.json,api.ts}` aligned. New hardware forms/viewers are additive profile/provider-backed work.

Existing test sources to preserve selectively: SDK `tests/maestro_public/test_{inspection,admission,planning,runtime,multi_element,native_exchange,recovery}.py`; Studio `tests/contract/test_{capabilities,platform_owner,platform_argus,platform_views,autoverse_maestro_preparation,autoverse_maestro_execution}.py`; `tests/integration/test_{preflight,recorded_replay_and_rerun,comparison_evidence_admission,evidence_bundle_exchange}.py`; E2E `readiness-contract.spec.ts`, `run-startup-outcomes.spec.ts`, `run-reconnect.spec.ts`, `frozen-input-inspection.spec.ts`, `recorded-comparison.spec.ts`, and `platform-live-follow.spec.ts`. These were inspected, not executed as024 evidence.

New feature verification must execute actual HAL→RTL PASS and deliberately disconnected-IRQ expected FAIL through Studio, plus source/hash staleness, unsupported fields, missing dependencies, timeout/cancel/cleanup, uncertain ownership, trace bounds, inert external imports and immutable historical results. Prior standalone proof and browser fixtures cannot substitute for this new acceptance.

## 6. Reference proof and toolchain provenance

SRC-06 `specs/022-m55-rtl-cosim/evidence/{validation,live-result}.json` records source `70ca4217a417bd67c3a6d84a8010319c40812266`, a clean tree, and run `20261127T041658Z-e10d1bc8`. The normal firmware test passed; the disconnected-IRQ test passed because firmware reported its expected failure. The record classifies the result as a validated bounded reference with user acceptance/main admission pending. It does not validate this SDK/Studio pair.

SRC-05 `examples/rtl-cosim/m55-apb3/dependencies.json` pins Renode1.17.0 with packaged IntegrationLibrary3.0, portable archive SHA256 `4ba7c68b59e2447f188ef4b4b112fcccd2802582c460beedceb63b84e5605a5f`, and antmicro/renode-verilator-integration `c9692ca32c8c160e0c268bd0f5207359cee1626d`. Recorded versions: Verilator5.032, Arm GCC14.2.1, CMake3.31.6, Robot6.1, Python3.12.14, native GCC/G++14.2.0, Renode build1.17.0+20260907gitf1dd1b4af/.NET8.0.12. This does not establish compatibility with newer versions or the separate Studio Python3.13.13/Node24.22.1 environment.

Qualified envelope: reference IP/firmware only; modeled Cortex-M55 CPU timing; aligned32-bit APB3 MMIO in a256-byte window, always-ready slave and one IRQ. User IP/HAL, DMA, full-SoC timing, four-state behavior, power, safety coverage and Palladium parity are unverified. Static four-resource XDL Ready is declaration consistency, not provider readiness. Supplemental unit/XDL results have separately disclosed missing invocation/exit metadata; preserve those limitations.

## 7. REF-002 source availability and dispositions

SRC-07 is SRC-01 `docs/architecture/{SADS_REQUIREMENTS_TRACEABILITY.md,sads-requirements-traceability.json}`. It identifies `XVerse_System_Architecture_Design_v0.1.docx`, SHA256 `ed99aa6caf1995e70a555edc36fed1938a071e60f3c1f6a4eebaae2c3423cb5a`. The register contains275 exact IDs/owners/dispositions and no normative sentences. The source DOCX was not found in the inspected local inventory; its normative text is unavailable/unverified here.

| Candidate allocation IDs | Existing area / scope |
| --- | --- |
| XVE-SYS-0031–0055 | Model integration/execution;0044 explicitly remains needs_clarification. |
| XVE-SYS-0056–0103,0106–0115 | Maestro/runtime orchestration;0104/0105 do not exist in the source register. |
| XVE-SYS-0116–0138 | Runtime environment. |
| XVE-SYS-0159–0178 | UI/SDK; Studio001 retains architectural ownership. |
| XVE-SYS-0179–0197 | Argus observability. |
| XVE-SYS-0198–0215 | Results/export. |
| XVE-SYS-0216–0235 | Security; local enforcement is not general IAM/compliance proof. |
| XVE-SYS-0236–0250 | Extensibility/integration. |
| XVE-SYS-0251–0264 | Time; general synchronization/real-time/determinism satisfaction unclaimed. |
| XVE-SYS-0265–0279 | Recovery; broader failover remains outside qualified prototype scope. |

These are applicability candidates, not invented statement-level mappings. Preserve `allocated` architectural ownership with `source_text_status: unavailable`, `applicability: unverified`, `satisfaction: not_claimed`; if a single feature disposition cannot justify applicability, use `needs_clarification`. SDK022/023 traceability uses allocated and explicitly declines normative satisfaction. The current plan implements no SADS requirement. Missing source wording does not block explicit user-derived requirements, but blocks claims of detailed SADS compliance. Preserve source anomalies (missing0004/0007/0104/0105, exact nonstandard00014/00015, truncated0044). X-COM0139–0158 remains separate; APB3 does not satisfy that section by analogy.

## 8. Outstanding source reconciliation

M0 must verify the selected pins/locks, recover or explicitly disposition missing platform Spec Kit guidance, resolve the022 collision, port/recheck the reference, confirm exact public API/schema identities, and freeze the hardware/evidence/import contracts. No production source, provider, dependency pin, branch merge, runtime admission, Windows lane, or publication is changed by these inventory artifacts.


## Successor design contracts

The exact Linux regression command/node/exclusion authority is [contracts/linux-regression-selection.md](contracts/linux-regression-selection.md) with its hashed JSON ledger. It refines the earlier file inventory and forbids unfiltered whole-file execution of the two excluded Windows-policy cases. [contracts/reference-xdl.md](contracts/reference-xdl.md) fixes the concrete executable graph. [contracts/trust-record.md](contracts/trust-record.md) defines independent host trust. [public-rtl-validation.md](public-rtl-validation.md) is source-only M3a admission research, not executed compatibility.

The current Studio Runs.command and Runs._reconcile_command retain asynchronous acceptance/publication and RUN_TERMINAL_BEFORE_COMMAND semantics. The hardware owner consumes that signed channel; no accepted monotonic timestamp or provider callback is assumed. The complete new durable comparison model is contracts/comparison-result.md plus its schema and synthetic examples.


## Pre-run authoring and import projection witnesses

At SRC-02, `xdl/examples.py::examples` is static and `projects/service.py::Projects.create` consumes those static examples. Catalog declarations do not supply admitted build bytes. Existing provider/capability descriptor reads and revision-checked per-document PUT saves supply the seams in [contracts/enrollment-authoring.md](contracts/enrollment-authoring.md). The semantic edit route cannot perform the proposed arbitrary artifact/profile leaf replacements or admit the initial unresolved project. The closed descriptor and original-member response are [contracts/enrollment.schema.json](contracts/enrollment.schema.json); existing generic project/dispatch sources are inspection-only. Two document saves have no cross-document transaction guarantee.

SRC-02 `storage/core.py` fixes canonical JSON, UUID-prefixed identity, idempotency and rowid-descending enumeration; `api/app.py` and `api/evidence_exchange.py` fix the current integer-offset page convention and authenticated principal seam. [contracts/import-result.md](contracts/import-result.md) and its schema close the new immutable-original/private-wrapper/current-view/list representation without changing generic storage.

SRC-01 `argus/causation.py`, `writer.py` and `reader.py` treat correlationId as an accepted event reference. The planned hardware annotation therefore sets it to None and supplies no causationId. [contracts/argus-protocol-probe.md](contracts/argus-protocol-probe.md) retains an actual public-API writer/readback check using the real compiled static plan and synthetic protocol artifacts: corrected sequences complete, arbitrary runId correlation incomplete. This is author protocol evidence, not new native/Studio acceptance or a substitute for RV-AC12.


The original SRC-05 runner writes per-invocation legacy `build-dir/evidence/<run-id>/result.json`; it has no portable closed qualification receipt and does not prove the new direct capture. [contracts/verification-receipt.md](contracts/verification-receipt.md) and its schema specify that added planned behavior. The selected canonical receipt is embedded in the existing build-receipt.json member and its canonical object supplies the independent verificationReceiptDigest preimage. No old test status or synthetic document example is promoted into current build qualification.

## After-cap author repair witnesses

The three contracts below were introduced as author repairs after the first cycle's fifth review target was frozen. Their introduction was not an additional Goldfish round or proof of readiness. Historical repair details remain in egm/reviews/round-5/resolution.md; the current independent disposition for the exact content target is recorded separately in egm/review-status.md.

[contracts/installation-identity.md](contracts/installation-identity.md) fixes the stable provider identity and source/host/trust/runtime/template preimages. At SRC-02, `host/launcher.py` acquires `prepare_root`/`own_root` before enrollment and `create_app`; `host/ownership.py` and `security/managed_io.py` retain the anchored directory. The actual `runs/service.py:_dispatch` owner key is generated per run and is unavailable for persistent preflight identity. Existing bootstrap/session tokens are also volatile. The new contract therefore uses the already acquired private path/device/inode/UID facts and introduces no host secret or identity file. The existing AutoVerse installation source hashing supplies precedent, while the exact RTL inventory and bounds are new planned behavior.

[contracts/qualification-identities.md](contracts/qualification-identities.md) fixes native-only prelaunch identities from the measured thirteen-field input object and fixed recipe. It reuses the capture wire shape without claiming a compiled Maestro plan, Studio snapshot, runtime permit or Argus admission. Original witnesses remain historical qualification facts, and later recomputation only verifies their documented bindings.

[contracts/build-receipt.md](contracts/build-receipt.md), its closed schema and complete synthetic example fix all outer fields, including the actual RTL test executable fact. The pinned IntegrationLibrary subtree was read to measure 58 regular files / 192,064 bytes and reproduce the exact copied `renode_bus.cpp` patch. The source manifest is compared to the exact corresponding subset of the independently verified runtime closure. This read-only measurement and synthetic hash/schema validation do not execute qualification or enrollment. No production allowlist path or package payload member was added.

## Cycle 2 identity repair witnesses

[contracts/rtl-source-identity.md](contracts/rtl-source-identity.md) fixes the single reference RTL member, repository-relative path root, prefixed original-byte hashes and canonical pair-array preimage. SRC-05 `CMakeLists.txt` selects `rtl/top.sv`; the inspected self-contained 2,724-byte source has raw SHA256 `553d9c27d8bd4b9c3d82727391cab37c05bd82ea9259c14f49bf4ed17dd55f0c`. The specified 118-byte pair array hashes to `caf0a80bb9980e7f3f6efe8b6bdab6764e33d2f43d8cb6f3e454fc9c43d329ec`. This establishes the difference between a raw file pin and the composite identity. Its example file checks propagation and complete source-provenance inventory agreement; the provenance statement names a pre-existing source-origin commit so it has no self-hash or containing-commit cycle.

The generated-script subsection of [contracts/runtime-and-evidence.md](contracts/runtime-and-evidence.md) fixes the separate dynamic manifest over exactly `capture.py` and `run.resc`. [contracts/generated-script-identity-examples.json](contracts/generated-script-identity-examples.json) supplies synthetic original bytes, canonical manifest bytes and expected mutation hashes. These are newly specified preparation rules and document arithmetic, not claims that SRC-01/SRC-02 already implement them or that the original native proof emitted these identities. Both identity repairs preserve the existing 84 production paths, eight bundle payload members and NOT_RUN product acceptance state. Their independent review disposition is recorded outside the content target in egm/review-status.md.
