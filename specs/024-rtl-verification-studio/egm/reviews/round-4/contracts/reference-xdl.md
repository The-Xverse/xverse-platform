# Exact reference XDL graph and finite mapper — planned v1

This contract closes the executable graph for M0–M2. The six JSON templates in `reference-xdl/` are the normative resource values after the finite substitutions below. They use the existing five XDL resource kinds; there are **two Profile resources**, not a new kind. A template containing `{{…}}` is deliberately not an executable XDL document. Neither substitution nor static compilation enrolls a binary or grants runtime authority.

The older four-resource example from reference source `70ca4217a417bd67c3a6d84a8010319c40812266` remains historical, illustrative input. Its observation flow, two targets and lifecycle prose are not admitted by this graph. The new provider must not reinterpret the old example as this contract.

## 1. Exact resource set

Every resource uses `apiVersion: xverse.io/xdl/v1alpha1` and namespace `org.xverse.studio.rtl`.

| Template | Kind / name | Version | Role |
| --- | --- | --- | --- |
| component.xdl.template.json | Component / reference-firmware | 1.0.0 | Software identity with fixed capabilities, empty interfaces/endpoints/parameters |
| system.xdl.template.json | System / m55-reference | 1.0.0 | One `mcu` node; firmware component instance; cpu and ip devices |
| deployment.xdl.template.json | Deployment / local-reference | 1.0.0 | One process target, three bindings, three declared artifacts |
| scenario.xdl.template.json | Scenario / reference-case | 1.0.0 | One start step, one capture observer, one fixed assessment metric |
| experiment-lite-profile.xdl.template.json | Profile / experiment-lite | 0.1.0 | Required existing experiment compiler contract |
| rtl-verification-profile.xdl.template.json | Profile / rtl-verification | 1.0.0 | Closed hardware extension contract |

Resource names, element IDs, references and versions are fixed. Source filenames may differ within the existing submission's portable filename rules, but six distinct resources with these exact identities must be present. A fourth unit, another component, second target, seventh resource, extra binding, duplicate or renamed identity is unsupported. All arrays use the order in the templates; optional schema fields absent in a template remain absent unless explicitly allowed below. Unknown executable content is rejected, not silently removed.

The complete selected resource references are:

- System: `xdl://org.xverse.studio.rtl/system/m55-reference`
- Deployment: `xdl://org.xverse.studio.rtl/deployment/local-reference`
- Scenario: `xdl://org.xverse.studio.rtl/scenario/reference-case`

The public experiment compiler at SDK `7e6f91e385f836f0f0e944b8c830aee930f5c771` requires exactly one Profile declaring `io.xverse.experiment`, version `0.1.0`, schemaRef `https://xverse.io/profiles/experiment-lite/v0.1/schema.json`, plus the Scenario's `scenario-intent` extension and explicit seed. The RTL Profile is additional; it does not replace that requirement. Register both independently pinned schema paths with the compiler and `InspectionHost.schemas`. No schema URL is fetched from imported content.

## 2. Complete substitution set

Substitution is a typed tree operation at the listed token leaves, never text replacement in a YAML/JSON string. The generator receives only independently admitted artifact identities, the selected fixed case and an admitted trace mode. No arbitrary nested object, code, source filename or host path is substituted.

| Token | Type and exact source | Occurrences |
| --- | --- | --- |
| FIRMWARE_DIGEST | `sha256:` plus 64 lower-case hex; enrolled ELF bytes | Deployment firmware artifact digest; Scenario firmwareArtifact.sha256 |
| MODEL_DIGEST | Same type; enrolled native model bytes | Deployment model artifact digest; Scenario modelArtifact.sha256 |
| BUILD_RECEIPT_DIGEST | Same type; retained admitted build-receipt bytes | Deployment receipt artifact digest; Scenario buildReceiptDigest |
| FIRMWARE_URI | Exactly `urn:xverse:artifact:sha256:` followed by firmware digest hex | Deployment firmware sourceRef; Scenario firmwareArtifact.uri |
| MODEL_URI | Same construction from model digest | Deployment model sourceRef; Scenario modelArtifact.uri |
| BUILD_RECEIPT_URI | Same construction from receipt digest | Deployment receipt sourceRef |
| CASE_ID | `poll-and-irq` or `irq-disconnected` | Scenario initialConditions.caseId and RTL extension caseId |
| IRQ_CONNECTED | JSON boolean; true iff caseId is poll-and-irq | Scenario RTL extension irq.connected |
| TRACE | Exact object `{format:none}` in M1; M2 additionally permits `{format:vcd,maxBytes:8388608,maxCycles:110000,signalSet:reference-public-v1}` after capability admission | Scenario RTL extension trace |

`none`/`vcd`/`reference-public-v1` above denote JSON strings. All token occurrences must agree. Any token left unresolved is a preflight failure. Digest-shaped values in a static test are not admitted execution artifacts. The independent host trust record and package enrollment, specified by the enrollment contract, must establish actual byte identities before start. The finite mapper must compare all three declarations against that enrollment; a self-consistent forged resource bundle is insufficient.

The only permitted non-executable resource edit is `metadata.description`: it may be absent or a nonempty string of at most1024 characters. It is retained in the exact source bytes but never interpreted. Everything else in metadata remains equal to the template, including fixed provenance and absence of arbitrary labels/annotations. Studio's separate presentation/layout state is outside these XDL documents. Whitespace, key ordering and JSON/YAML serialization may differ; compare parsed typed values, not serialized byte order. Do not coerce bool/int/string values. Source-byte identities still record the submitted form and the existing compiler remains authoritative for semantic/plan identity.

## 3. Graph, artifacts and execution owner

The System has exactly one node `mcu`, one Component instance `firmware` referencing `reference-firmware`, and two devices `cpu` and `ip`. There are no System interfaces, endpoints or flows; their arrays are explicitly empty. APB and IRQ wiring are fixed by the hardware profile and native fixture, and are not X-COM traffic.

The Deployment has exactly one target `rtl-process-target`, `targetClass: process`, with the fixed capability `reference-renode-verilator`. Host registration supplies one public `TargetBinding` with this target ID, provider `renode.verilator`, the actual provider implementation digest, `realization_classes=('simulated',)` and `target_classes=('process',)`. Artifact declarations have IDs `firmware`, `model`, `receipt` and ordinary kinds `firmware`, `model`, `data` respectively. All have version1.0.0 and maturity prototype. The receipt is data and is never loaded as executable code.

| Binding ID | Logical element | Artifact IDs | Native effect |
| --- | --- | --- | --- |
| cpu-binding | System m55-reference, element cpu | firmware, model, receipt | Sole Renode acquisition owner |
| firmware-binding | System m55-reference, element firmware | firmware | Frozen ELF file binding, no process |
| ip-binding | System m55-reference, element ip | model | Frozen native-model file binding, no process |

The intentionally explicit logical IDs returned by public inspection are:

- `xdl://org.xverse.studio.rtl/system/m55-reference#cpu`
- `xdl://org.xverse.studio.rtl/system/m55-reference#firmware`
- `xdl://org.xverse.studio.rtl/system/m55-reference#ip`

All three use the same process target and provider. A target denotes the coupled execution context; binding count is not process count. The provider alone defines acquisition ownership. Every binding carries the fixed experiment `realization-intent` payload with `delivery:staged`; there is no retry/protocolBinding, resource claim, remote or physical target, container, externalAssetRef, simulator declaration or generic network adapter.

The target and bindings contain the literal lifecycle labels from the template (`rtl-reference-prepare`, etc., ownership `original-public-maestro-service`). These are finite declared labels matched by the mapper; they are not shell commands or dynamically resolved method names. Altering one rejects admission.

## 4. Scenario and observation meaning

The Scenario has one immediate step `run-reference`, actionKind start, target cpu, schedule0ns in `host-observation`, and action `{operation:run-reference-case}`. The experiment step extension has phase start, empty dependencies and empty parameters. This means “execute the selected admitted fixture once”; it does not ask a generic scheduler to execute arbitrary action text. Delayed starts, added steps, other action objects, dynamic faults and arbitrary durations are unsupported.

`initialConditions` is exactly `{reset:reference-contract,caseId:<selected>}`. The fixed case chooses the positive or IRQ-disconnected platform template; reset and all hardware constants are taken from the closed RTL profile. The seed is exactly0 with `unitSemantics:fixed-no-random-stimulus`; it does not claim randomized determinism or replay of external simulators.

Observer `hardware-capture` targets logical firmware and declares the fixed capture schema URN. It means the provider reads all seven words in the hardware contract, including IP status/result/pending, after the two requested virtual intervals. It is not an additional model instance or polling X-COM flow. The fixed `samplingIntent` string describes the provider operation; the mapper matches it and does not parse arbitrary prose as a sampling instruction.

The sole metric `reference-case-assessment` links that observer to `urn:xverse:verification:reference-oracle:v1`. Its admitted interpretation is the fixed seven-field/two-snapshot reducer in the runtime contract. No expression evaluator, user-supplied expected signature, threshold, generic calculation plugin or third result axis is introduced. The provider result retains firmwareVerdict and caseAssessment separately.

`host-observation` has clockClass monotonic, epoch backend-task-entry, rate nanoseconds. This is a declaration for host observations; the source records actual elapsed readings only when observed. The fixed step's at0ns is initialization intent, not a claim that OS process launch took zero time. Requested Renode durations and RTL cycles remain separate result/provenance fields; no timeMappings are present.

## 5. Finite mapper algorithm

`prepare_effective_configuration` is pure; it has no launch, download, write or artifact enrollment effect.

1. Decode the exact submitted sources with the existing bounded loader and validate both core and Profile schemas. Retain the original bytes. Reject duplicates, malformed JSON/YAML, unresolved tokens and unsupported resource count/identity.
2. Locate the six exact resource identities. Read the Scenario's proposed case/trace/artifact declarations. Validate their closed types and bounded values, check the case/IRQ correlation, and compare actual artifact and receipt identities against the independently admitted installation/trust record.
3. Instantiate the six normative templates from only those validated substitutions. Remove `metadata.description` from both the expected and submitted comparison copies after checking its optional type/length. Compare every remaining typed leaf, field presence and ordered array exactly. This catches executable fields that the generic compiler legitimately preserves but does not interpret. Do not modify the original documents or discard unknown content before validation.
4. Invoke the public compiler with both pinned schema files and the exact original documents. Use its actual selection, planDigest and inputSemanticDigest in CanonicalSubmission. Public `inspect_submission` must yield exactly the three logical units above and the single registered target/provider. Reject a mismatch before making a permit.
5. Return `EffectiveConfiguration(documents=submission.documents, private_config=<canonical bytes>, installation_digest=<actual>)`. The canonical private configuration is a closed object with `contractRef`, `profile` (the entire validated RTL extension), `graphContractVersion:"1.0"`, `selectedResources` (closed object with keys system/deployment/scenario containing their three full selection URIs), `logicalUnits` (closed object with cpu/firmware/ip keys and their complete logical IDs), and `artifactBindings` (array in firmware/model/receipt order of closed objects `{id,uri,sha256}`). Serialize using UTF8 JSON with sorted object keys, no insignificant whitespace, no nonfinite values and exact integer/boolean types. These fields completely determine the fixed native recipe; trusted private installation paths are resolved only through the enrolled installation object, never through XDL text. The current public SDK independently recompiles these effective documents and verifies semantic/plan equality.
6. Build all nine public LifecyclePhase values below, verify them with `plan_lifecycle`, and preserve its returned graph/digest. Only after successful current admission may the backend create the existing exact HostExecutionPermit and call the retained public service.

The literal fixed sections are executable contract guards. Accepted dynamic fields map to effects as follows: firmware/model/receipt identities select only enrolled immutable bytes; caseId and irq.connected select the fixed IRQ wiring; trace selects the reviewed native trace mode; every CPU/memory/bus/clock/execution constant is asserted before the fixed script/platform is generated and included in frozen private configuration. Provider/contract/version select this finite mapper. No accepted executable field is merely displayed while ignored by execution.

## 6. Exact lifecycle expansion

All phases use providerId `renode.verilator` and the corresponding complete logical ID above. Each phase declares timeout_seconds10; the shared aggregate startup deadline in the main runtime contract still bounds all phases together.

| phase_id | logical element | operation | needs |
| --- | --- | --- | --- |
| fw-prepare | firmware | prepare | empty |
| fw-start | firmware | start | fw-prepare |
| ip-prepare | ip | prepare | empty |
| ip-start | ip | start | ip-prepare |
| cpu-prepare | cpu | prepare | fw-start, ip-start |
| cpu-start | cpu | start | cpu-prepare |
| cpu-ready | cpu | ready | cpu-start |
| fw-ready | firmware | ready | fw-start, cpu-ready |
| ip-ready | ip | ready | ip-start, cpu-ready |

Firmware/IP preparation stages admitted files, their start phases activate file bindings, CPU preparation creates the fixed scripts/nonce, CPU start launches exactly one original child, and readiness phases verify the same ready marker and exact bindings. Reverse cleanup releases the CPU child before staged support bindings. Ready phases acquire nothing. Use dependency-derived order from the public planner, never rely on array position alone.

## 7. Verification and implementation allocation

The companion `reference-xdl/static-validation.json` records only the static compiler/inspection/lifecycle experiment performed while preparing this design. Its deliberately synthetic artifact/implementation digests cannot enroll or launch anything. A static preparation probe used an echo-only provider stub to exercise the existing SDK APIs; it did **not** implement or test the finite production mapper above. Runtime, package admission and Studio execution remain NOT_RUN. The retained `reference-xdl/static-probe.py` reproduces the static probe with `python static-probe.py --sdk-root /absolute/clean/sdk-checkout`; it must use the selected SDK revision and installed Python dependencies. It requires no native tools, owner permit, network or actual ELF/library.

M0/RV-T003 and STV-T001/003 must carry these values into the platform examples and Studio `blueprints/rtl_cosim.py` and provider preparation implementation. Add the two Profile example files to the future platform write allowlist if the ported examples become this executable graph. The contract templates themselves are planning artifacts, not a second runtime source of hidden policy. The implementation must pin the actual packaged template/blueprint source digest in provider identity.

Required meaningful admission cases are: all four case/trace combinations at their admitted milestones; mismatched duplicate artifact digests; malformed bool/int; one extra unit/binding/target/resource; wrong or missing experiment Profile; changed step/action/schedule/observer/metric/lifecycle string; extra extension; altered reset/clock; unknown field; supported description/serialization edits; unchanged semantic/plan identity between CLI and Studio for identical documents. Execute no native process in refusal tests. Live reference cases remain separately assigned to RV-AC06/08/10.
