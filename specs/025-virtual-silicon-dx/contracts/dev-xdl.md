# Contract — developer XDL resources, session parameters and project routes

Status: PLANNED. Requirements: DX-FR-001, DX-FR-003. Task: DX-T004 (`SDX/provider/dev_xdl.py`, `SDX/provider/preparation.py`, routes in `SDX/api.py`). Parameter schema: [`dev-session-parameters.schema.json`](dev-session-parameters.schema.json) (Studio copy `SDX/schemas/dev-session-parameters.schema.json`).

## 1. Resources (five; no new profile) — normative files
The five templates are **contract files** in [`dev-xdl/`](dev-xdl/); their bytes are normative (2-space JSON, final newline, `{{TOKEN}}` placeholders):

| File | SHA-256 |
| --- | --- |
| `dev-xdl/component.xdl.template.json` | `6dd6f2d83676fdc056a5da02442a6e299bef0a73ef6b19dc4cbe2f6acaa03bcb` |
| `dev-xdl/system.xdl.template.json` | `c2b4171ddf210bde514f962d82096470a16a2bfe8b9e005499473075997ca7e6` |
| `dev-xdl/deployment.xdl.template.json` | `22f4f5823429bee663257d02c4f7a363a7ce38fca2719308854698e7f34d9e8a` |
| `dev-xdl/scenario.xdl.template.json` | `75f6ec65013bcae31bd81dc518e02ec3cdb7decb61e05b9e4038cbc3c046354d` |
| `dev-xdl/experiment-lite-profile.xdl.template.json` | `105d0b4b4a7d90950a6f7cf7c40e51e95736fb722b857f8f543b7bc27fd11036` |

They were derived from the 024 templates `specs/024-rtl-verification-studio/contracts/reference-xdl/{component,system,deployment,scenario,experiment-lite-profile}.xdl.template.json` (unchanged from `e1eb2ca5` to `97bc52dd8`) by [`dev-xdl/derive_dev_xdl.py`](dev-xdl/derive_dev_xdl.py) (stdlib; re-running it reproduces the files byte for byte). The derivation, for readers:

| Edit | Change |
| --- | --- |
| E1 | Every string `"org.xverse.studio.rtl"` becomes `"org.xverse.studio.rtl-dev"`. |
| E2 | Every provenance `limitations` array becomes `["Developer session only; exploratory observations, never a verification verdict.", "Static compilation is not execution or runtime acceptance."]`. |
| E3 | The RTL-verification Profile template is not used. |
| E4 | Deployment `targets[0].capabilities` = `["developer-renode-verilator"]`; every string starting `rtl-reference-` becomes `rtl-developer-…`. |
| E5 | Deployment `artifacts` = firmware, model, hdk (exact objects in the file); `cpu-binding.artifactIds = ["firmware","model","hdk"]`; `readiness.requiredConditions = ["developer-hdk-enrolled","admitted-developer-firmware","execution-capacity-available"]`. |
| E6 | Every string `"reference-case"` becomes `"developer-session"`; `initialConditions = {"reset":"reference-contract","sessionKind":"{{SESSION_KIND}}"}`; the step `id`, its `action.operation` and its experiment `target.element` all become exactly `"run-developer-session"`. |
| E7 | Scenario `observers`, `metrics`, `acceptanceIntent` replaced by the objects in the file (`developer-observation`, `developer-observation-record`, `urn:xverse:development:no-assessment:v1`). |
| E8 | Scenario `extensions["io.xverse.verification.rtl"]` removed; `extensions["io.xverse.experiment"].parameters = "{{SESSION_PARAMETERS}}"`. |

Static evidence (exploratory, P10): with tokens substituted (synthetic digests; run and debug parameter lists) the five documents compile under the registered experiment-lite profile alone (`probes/p10/`). Rendered project files: `xdl/component.xdl.json`, `xdl/system.xdl.json`, `xdl/deployment.xdl.json`, `xdl/scenario.xdl.json`, `xdl/experiment-lite-profile.xdl.json` (same formatting).

## 2. Values
| Token | Value |
| --- | --- |
| `FIRMWARE_URI` / `FIRMWARE_DIGEST` | `urn:xverse:dev-firmware:sha256:<hex>` / `sha256:<hex>` of an admitted firmware (`hex` = 64 lowercase). |
| `MODEL_URI` / `MODEL_DIGEST` | `urn:xverse:artifact:sha256:<model hex>` / model SHA-256 of the enrolled HDK. |
| `HDK_URI` / `HDK_MANIFEST_DIGEST` | `urn:xverse:virtual-hdk:<hdkId>:<version>` / enrolled HDK manifest digest. |
| `SESSION_KIND` | `"run"` or `"debug"`; must equal parameter `dx-session-kind`. |
| `SESSION_PARAMETERS` | array per `dev-session-parameters.schema.json` (run: `dx-contract-ref`, `dx-irq-connected`, `dx-lane`, `dx-session-kind`, `dx-virtual-duration-ns`, `dx-wall-timeout-seconds`; debug: `dx-attach-timeout-seconds`, `dx-contract-ref`, `dx-irq-connected`, `dx-lane`, `dx-lease-seconds`, `dx-mmio-debugger-reads`, `dx-session-kind`, `dx-workspace-key`), sorted by `id`, every item `mutability:"configuration"`. |

Initial project values: firmware tokens stay unresolved (the project is inspectable; preflight is blocked with `RTL_DEV_PROFILE_UNSUPPORTED` reason `UNRESOLVED_TOKENS` until the first `xverse-dx prepare`/`run`/`debug` sets an admitted firmware); session parameters start as `run` with `dx-virtual-duration-ns 110000000`, `dx-wall-timeout-seconds 30`, `dx-irq-connected` from the request.

## 3. Module `SDX/provider/dev_xdl.py`
- `documents(*, hdk: HdkIdentity, irq_connected: bool) -> dict[str, str]`: the five template files (embedded in `SDX/provider/dev_xdl.py` as byte-identical constants, `test_dev_xdl_templates_match_contract` compares them with `$DX_PLATFORM_CONTRACTS/dev-xdl/`) with HDK/model tokens substituted, firmware tokens unresolved, initial run parameters. Substitution replaces a JSON string value that is exactly `"{{TOKEN}}"` by the token's JSON value and re-serializes with `json.dumps(value, indent=2, ensure_ascii=False) + "\n"`.
- `apply_inputs(documents: dict[str, str], *, firmware: AdmissionRecord | None, session: SessionInputs | None, hdk: HdkIdentity | None) -> dict[str, str]`: returns new texts with exactly the firmware leaves (Deployment `/spec/artifacts/0/sourceRef`, `/spec/artifacts/0/digest`), the Scenario session leaves (`/spec/initialConditions/sessionKind`, `/extensions/io.xverse.experiment/parameters`) and, when `hdk` is given (retarget), the model and HDK leaves (`/spec/artifacts/1/sourceRef|digest`, `/spec/artifacts/2/sourceRef|digest`) replaced; raises `ValueError("DX_INPUTS_INVALID")` if a resulting parameter list does not validate against the Studio schema copy.
- Types: `SessionInputs` (frozen dataclass) = `kind`, `irq_connected`, and either `virtual_duration_ns`, `wall_timeout_seconds` (run) or `workspace_key`, `attach_timeout_seconds`, `lease_seconds`, `mmio_debugger_reads` (debug); it is parsed from the camelCase wire object of `cli.md` §6.1 (`cli-output.schema.json` `$defs/dxInputsRequest`) field by field (`irqConnected`→`irq_connected`, …). `HdkIdentity` = `hdk_id, version, manifest_digest, model_sha256` (from the enrollment). `AdmissionRecord` = the stored `dxFirmwareAdmission` record (`admissionId, sha256, sizeBytes, admittedAt, source`). `MappedDevSources` = `documents, private_config, session, firmware_admission_id`.
- `locate(documents)`, `contract_differences(documents) -> list[str]`: template equality with all variable leaves masked (mapper rule §5).

## 4. Project routes (DX router)
`POST /api/v1/dx/projects` body `{"name": 1..120, "irqConnected": bool}`, **no Idempotency-Key** (create-or-get; never run inside Studio's `Store.idempotent`, whose open transaction would deadlock `Projects.create`'s own `store.tx()`): under the DX route's own lock, if exactly one project with this exact `name` exists and it is a dev project (§5 template check), return it (200); more than one → 409 `DX_INPUTS_INVALID` ("ambiguous project name"); none → `Projects.create(name, documents=dev_xdl.documents(...), provenance={"createdBy":"xverse-dx","lane":"developer"})` → 201. A same-named non-dev project → 409 `RTL_DEV_PROFILE_UNSUPPORTED`. Refusal: dev provider unavailable `DX_UNAVAILABLE`. The CLI names projects `<workspace basename> (DX) <workspaceKey>`, unique per workspace.
`PUT /api/v1/dx/projects/{projectId}/inputs` with `If-Match: "<revision>"`, body `dxInputsRequest` (`cli.md` §6.1), **no Idempotency-Key** (idempotent by content: an identical repeat writes nothing; never inside `Store.idempotent`). The route computes `apply_inputs(current texts, …)`; if every resulting text equals the current text it returns the current project (200, unchanged revision) **without calling** `Projects.mutate` (which always writes a revision); otherwise it calls `Projects.mutate(projectId, revision, transform, origin={"kind":"dx_inputs"})` once, writing Deployment and Scenario in one revision. `retargetHdk: true` substitutes the currently enrolled HDK identity. Refusals: 412 `REVISION_CONFLICT` (existing), 422 `DX_INPUTS_INVALID`, 409 `RTL_DEV_FIRMWARE_UNKNOWN` (admission missing/invalid), 422 `RTL_DEV_PROFILE_UNSUPPORTED` (project is not a dev project per §5 template check).

## 5. Finite mapper (`preparation.py::map_dev_sources(documents, enrollment, policy, store) -> MappedDevSources`)
Refuse `RTL_DEV_PROFILE_UNSUPPORTED` unless the five documents equal the §1 templates with every token resolved, apart from `metadata.description` (≤ 1024 chars). Then in order: (1) the parameter list validates against the schema (`RTL_DEV_PROFILE_UNSUPPORTED`, reason `PARAMETERS_INVALID`); (2) `initialConditions.sessionKind == dx-session-kind` (`SESSION_KIND_MISMATCH`); (3) firmware digest names a `dxFirmwareAdmission` whose store copy re-hashes equal (`RTL_DEV_FIRMWARE_UNKNOWN`); (4) model and HDK artifacts equal the enrolled HDK (`RTL_DEV_INSTALLATION_CHANGED`); (5) policy limits (`RTL_DEV_POLICY_LIMIT`): kind enabled, ranges ≤ policy, `allow` only if `debug.allowMmioDebuggerReads`. Private effective configuration: `{"providerId","hdkManifestDigest","firmwareSha256","modelSha256","irqConnected","session","platformFile","policyDigest","hdkTrustBytesDigest"}`.
