# Pre-run enrollment projection and reference authoring — planned v1

Status: **PLANNED / NOT_RUN**. This contract closes the path from independently enrolled host bytes to the first authored Studio project. It supplements [trust-record.md](trust-record.md), [reference-xdl.md](reference-xdl.md) and [runtime-and-evidence.md](runtime-and-evidence.md). Its closed public shapes are in [enrollment.schema.json](enrollment.schema.json); [enrollment-examples.json](enrollment-examples.json) contains synthetic document examples, not enrolled or executed binaries.

Normative allocation: `enrollment.schema.json` defines the complete public extension/response field shapes; this document defines derivation, bounds across fields, authoring and read semantics. `trust-record.md` remains authoritative for independent admission and the private trust-entry hash input; `reference-xdl.md` remains authoritative for the six-resource graph and allowed typed substitutions. Descriptor examples elsewhere must be projections of this complete shape, not a competing smaller contract. Any semantic conflict requires a documented repair before implementation.

## 1. Existing seams and selected implementation

At Studio baseline `00569aaef5bf5a52de5199cd6ffa947656af7989`, `xdl.examples.examples()` is static and `Projects.create()` obtains blueprint documents from that function. It receives neither installed providers nor a host artifact inventory. Catalog registration is inert metadata. Therefore the new blueprint cannot contain future build hashes and cannot manufacture admission by registering an artifact.

The selected path is:

1. The native host launcher independently admits a reference bundle and its exact trust entry as specified in `trust-record.md`.
2. The installed provider's existing `descriptor()` publishes a bounded, read-only `hardwareVerification.enrolledBuilds` projection through the existing `GET /api/v1/providers` and `GET /api/v1/capabilities` routes. The latter also returns the existing `capabilityDigest`.
3. The static catalog blueprint creates an inspectable project with explicit unresolved artifact tokens. The hardware panel obtains the real enrolled tuple from the descriptor and previews its exact source substitutions.
4. The panel saves those source documents with the existing revision-checked document `PUT` API. The existing preflight/start path then independently validates current source, installation and actual trusted bytes.

There is no generic provider registry, run dispatcher, semantic-edit registry or project service rewrite. A single additional read-only endpoint makes the **original** enrolled build receipt and source provenance inspectable before a run exists; it never returns executable artifact bytes. Selecting, inspecting or saving a tuple cannot enroll a build, change native installation, issue a permit, start a child or add authority to imported XDL.

## 2. Closed descriptor projection

Retain the existing v1 hardware capability fields and add exactly `installationDigest`, `enrollmentSetDigest` and `enrolledBuilds`, using the `hardwareVerification` definition in `enrollment.schema.json`. This is the entire closed hardware extension; the surrounding existing provider descriptor retains its current extension rules. The complete extension must be at most **16KiB** of canonical UTF-8 JSON and must still fit the existing descriptor's **64KiB, 4,096-node and depth-16** limits. Reject an oversized extension rather than silently truncating inventory. No pagination is necessary for the maximum four builds.

Each build contains exactly:

| Field | Source / meaning |
| --- | --- |
| `enrollmentId` | `rtl-enrollment-` followed by the 64 hexadecimal SHA-256 characters of the canonical independently selected trust **build entry**. It is a stable public build identity, not a bearer token. |
| `contractRef` | Fixed reference contract URN. |
| `sourceRevision`, `dirtyDiffDigest` | Full clean source commit and `null`, exactly matching the selected trust entry and admitted receipt. |
| `bundleManifestDigest`, `rtlSourceDigest`, `verificationReceiptDigest`, `approvedToolIdentityDigest` | Exact corresponding trust-entry digests, rechecked during admission. |
| `traceCapability` | `none` or `vcd`, from the same complete trust entry. |
| `firmwareArtifact`, `modelArtifact`, `buildReceipt`, `sourceProvenance` | Each is exactly `{uri,sha256,sizeBytes}`. URI is `urn:xverse:artifact:sha256:` plus that member's SHA-256 hex; size and hash are from the verified original member bytes. |

`buildReceipt.sha256` is the trust entry's `buildReceiptDigest`; `sourceProvenance.sha256` is its `referenceProvenanceDigest`. The firmware/model hashes likewise equal the trust entry's `firmwareDigest`/`modelDigest`. The enrollment-ID input is the complete closed build-entry object defined in `trust-record.md`, including these digests and `traceCapability`; do not hash a subset, serialized public descriptor, path or display label. Array entries are unique and sorted by `enrollmentId`. No two entries may have the same `(firmware SHA-256, model SHA-256, build-receipt SHA-256)` tuple with different enrollment identities: such ambiguity refuses installation.

`installationDigest` is the provider's stable installation identity computed by the exact closed preimage in [installation-identity.md](installation-identity.md), including the one actually bound complete trust build entry, entire original trust-file bytes, private anchored-host binding, implementation bytes, runtime closure and fixed templates. Derive it **before** this enrollment-set digest; the public projection is not its input. Changing an unbound trust entry changes installation identity after explicit re-enrollment while leaving that entry absent from the inventory. Per-run `launchDigest`, nonce, owner key, path and timestamps are excluded. This digest is not an authorization token. It is `null` only when the projected array is empty. A nonempty array requires a non-null installation digest. `enrollmentSetDigest` is SHA-256 over canonical UTF-8 JSON of exactly:

```json
{
  "schemaVersion": "xverse.rtl-enrollment-set/1.0",
  "installationDigest": "<actual stable installation digest or null>",
  "enrolledBuilds": ["<the complete sorted projected objects>"]
}
```

The display above describes the hash input, not executable example values. Canonicalization uses the existing sorted-key, compact, finite UTF-8 JSON semantics. The schema validates grammar; hash relationships, unique tuple identity, sorting and canonical byte bounds require explicit semantic checks. Neither schema validation nor a digest-shaped string establishes trust.

Only bundles whose actual bytes have been admitted and are available through the launcher's private binding appear. A trust record allowing four builds does not make all four downloadable or runnable: the current singular `--rtl-reference-bundle` binding supplies **one** actual bundle, so that installation normally projects one entry. Missing bundles and unselected trust entries are omitted. This contract does not add a multi-bundle launcher option. The public bound remains four; any future multiple-directory binding needs its own reviewed launcher contract.

When the provider is absent, invalid or unsupported on this host, the existing provider list may contain no such descriptor or an unavailable descriptor without this extension. The panel treats either as unavailable; it must not fabricate an enrollment/set identity. A valid empty projection, if emitted, has `enrolledBuilds:[]` and `installationDigest:null`. An unknown extension version or malformed/over-limit projection is unavailable for typed selection while the raw project source stays accessible. Descriptor availability is a metadata observation, not proof that a later native start will succeed.

M1 advertises `traceFormats:["none"]` and `externalComparison:false`. M2 advertises `traceFormats:["none","vcd"]` and `externalComparison:true` only after the required M2 qualification. For a selected build, trace choices are the intersection of these global formats and that build's `traceCapability`; `none` is always selectable. A trace-capable descriptor cannot upgrade a `none` build by authoring `format:vcd`.

## 3. Pre-run original receipt / provenance read

Add this **M1** route in the already allowlisted hardware API module:

```text
GET /api/v1/providers/renode.verilator/enrollments/{enrollmentId}/artifacts/{artifactKind}?enrollmentSetDigest=<Digest>
```

`enrollmentId` must match `^rtl-enrollment-[a-f0-9]{64}$`. `artifactKind` is exactly `build-receipt` or `source-provenance`. The sole query field is the required `enrollmentSetDigest`, once, with canonical digest grammar; refuse unknown/repeated query fields. This uses existing authenticated same-origin session/host policy and does not require a project, snapshot or run. It has no mutation body, idempotency key or acquisition side effect.

The complete HTTP 200 body is the closed `artifactReadResponse` schema. It returns `schemaVersion`, `providerId`, the requested `enrollmentId`, current matching `enrollmentSetDigest`, `artifactKind`, an artifact object `{uri,sha256,sizeBytes,fileName,mediaType}`, `encoding:"base64"`, and `contentBase64`. `fileName` is fixed to `build-receipt.json` or `reference-provenance.json`; media type is `application/json`. Base64 encodes the retained **original UTF-8 JSON bytes**, not a parse/reserialize operation. The envelope must be at most **1,400,000 UTF-8 bytes**. Decoded build receipt is at most **1MiB**; decoded source provenance is at most **64KiB**. Base64 uses the RFC4648 standard alphabet and canonical padding, no whitespace. Actual decoded byte size/hash must equal both the response metadata and the selected descriptor member. Clients must verify size/hash before showing verified status; unsupported content remains an error, not a partly trusted preview.

Reader lookup is by the frozen installed provider's bounded enrollment index, never by a request-supplied path or URL. Resolve only the two fixed member roles using admitted private bindings. Verify the original trust-record identity has not changed, the selected set ID still matches, the entry is still current, and the requested member's original bytes are regular/no-follow, bounded, valid portable JSON and match the frozen digest/size. Use the same safe member reader as installation; no directory search or unbounded full-bundle read is needed. A returned copy is inert evidence of the host's admission, not proof that arbitrary native code is safe. Runtime closure and all executable members are independently checked at actual preflight/start.

Only these two sanitized package members are readable. Never return the host trust file, Renode closure, firmware/native model bytes, launcher options, host paths, secrets, process handle, permit or generated runtime script. The package contract already forbids absolute host paths and secrets in the portable receipts; a member violating that admission contract must not be enrolled or served. Display decoded JSON as escaped plain source text; no HTML, script execution, external schema fetch or embedded link navigation. Offer a download with the fixed filename and inert JSON MIME using the same verified bytes. These cards are labelled **host-enrolled build receipt** and **source provenance**, distinct from a future run's observed hardware evidence.

Use existing `Problem` envelopes/codes: malformed/unknown request fields are `REQUEST_INVALID` (422); unsupported/missing provider or unavailable member is `RTL_ARTIFACT_UNAVAILABLE` (404); stale set ID, changed trust record or lost enrollment is `RTL_INSTALLATION_CHANGED` (409); member hash/size mismatch or malformed retained receipt JSON is `RTL_ARTIFACT_MISMATCH` (409); oversized member/envelope is `RTL_LIMIT_EXCEEDED` (413). Missing enrollment produces no fabricated empty receipt. Do not return partial bytes on error or include private paths in diagnostic text. Existing authentication/authorization errors remain unchanged. A response races with re-enrollment only by returning a coherent old set or refusing; it cannot splice a new member into the requested old identity. The client discards late responses for a superseded panel selection.

## 4. Static blueprint and first project

Register one static blueprint, ID **`m55-rtl-reference`**, title **M55 + RTL reference**, provider ID `renode.verilator`. Its source generator has no host or store parameter. It publishes the six template resources from `reference-xdl/`, using project filenames `component.xdl.json`, `system.xdl.json`, `deployment.xdl.json`, `scenario.xdl.json`, `experiment-lite-profile.xdl.json` and `rtl-verification-profile.xdl.json` (the existing project service adds `xdl/`). Do not place examples containing synthetic native artifact hashes in this catalog entry.

At catalog creation, fill only the static default case tokens: `CASE_ID="poll-and-irq"`, `IRQ_CONNECTED=true`, `TRACE={"format":"none"}`. Keep **all six artifact token names** unresolved: firmware digest/URI, model digest/URI, receipt digest/URI, including every repeated occurrence. The source is valid JSON text but deliberately fails executable artifact/profile validation. Advertise `limitations` explaining that host enrollment plus **Apply enrolled build** is required; do not label its source validated, preflight-ready or runnable. The hardware panel can show the fixed M55/APB3 contract from the pinned blueprint/profile presentation even while artifact placeholders are unresolved. Existing inspection/source mode remains available, and validation diagnostics remain visible without suppressing or converting them to PASS.

Create with existing `POST /api/v1/projects` body `{name,blueprintRef:"m55-rtl-reference"}`. Its returned project ID, numeric revision, document IDs and ETag are authoritative. Discover documents by exact resource kind/namespace/name, never by assuming `doc-2`/`doc-3` or trusting a filename alone. Require exactly the six known resources. The panel then reads `/capabilities`, validates the hardware extension, and presents its actual tuples. Nothing is automatically selected as executable merely because it is first or latest; a single available entry can be highlighted as a suggestion, but authoring occurs only through **Apply enrolled build**.

No-enrollment path: the project still opens and may be saved/exported/inspected. The panel displays **Reference bundle is not enrolled on this host**, fixed missing identity fields as unresolved, disabled Apply/start controls, and the documented native-host enrollment command. No upload/install/rebuild button, hidden default build or browser-requested trust record is introduced. Once the host operator completes the existing native enrollment/restart, **Refresh enrolled builds** reads current capabilities. The same project can then apply the actual tuple and proceed; deleting/recreating it is unnecessary.

## 5. Exact source edits and save semantics

Typed panel selection is `{enrollmentSetDigest,enrollmentId,caseId,traceFormat}` plus the current project's numeric `revision`; it is local authoring state, not a new HTTP permit or persisted executable identity. Recover the selected enrollment after reload by the unique complete firmware/model/receipt tuple in source. If no current entry matches, show the recorded identities as unavailable and require an explicit current selection. Do not append an `enrollmentId` or installation digest to the closed RTL profile; the source's content identities are canonical and the backend resolves them independently.

Before preview/apply, read the current project and capabilities. Retain project ID, revision, the App's existing project-load/interaction generation and the selected set ID. Refuse automatic typed editing when the resource set differs from the exact template contract (except permitted descriptions and admitted variable leaves), a parser reports duplicate/unknown content, or source drafts are unresolved. The initial typed workflow edits JSON blueprint documents. Imported YAML/other source can still be inspected and edited in source mode; v1 does not silently convert it to JSON. If the source modal is open or a `studio.draft.<projectId>.<documentId>` recovery entry differs from the committed source, defer Apply until the user saves or resolves that draft through the existing source editor. Storage-unavailable draft checks also defer Apply; do not discard an unread draft. This coordination stays in the allowlisted App and hardware panel, without changing the source editor implementation.

Compute both full candidate documents from one selected tuple, preserving every permitted `metadata.description` and all untouched semantic values within the two changed documents. Preserve the other four documents byte-for-byte. Replace parsed JSON leaves by the exact tree positions below after verifying their enclosing artifact IDs/resource identities, then deterministically serialize the two touched JSON objects; no concrete-syntax-tree or byte-position editor is required. Never perform text substitution or replace an arbitrary matching string. Present the changed identities, case/IRQ and trace before saving. The only variable leaves are:

| Document / JSON pointer | Value |
| --- | --- |
| Deployment `/spec/artifacts/0/sourceRef` and `/spec/artifacts/0/digest` | Selected `firmwareArtifact.uri` and `.sha256`; artifact ID must be `firmware`. |
| Deployment `/spec/artifacts/1/sourceRef` and `/spec/artifacts/1/digest` | Selected `modelArtifact.uri` and `.sha256`; artifact ID must be `model`. |
| Deployment `/spec/artifacts/2/sourceRef` and `/spec/artifacts/2/digest` | Selected `buildReceipt.uri` and `.sha256`; artifact ID must be `receipt`. |
| Scenario `/extensions/io.xverse.verification.rtl/firmwareArtifact/uri` and `/extensions/io.xverse.verification.rtl/firmwareArtifact/sha256` | Same firmware URI/hash. |
| Scenario `/extensions/io.xverse.verification.rtl/modelArtifact/uri` and `/extensions/io.xverse.verification.rtl/modelArtifact/sha256` | Same model URI/hash. |
| Scenario `/extensions/io.xverse.verification.rtl/buildReceiptDigest` | Same receipt hash. |
| Scenario `/spec/initialConditions/caseId` and `/extensions/io.xverse.verification.rtl/caseId` | One selected fixed case. |
| Scenario `/extensions/io.xverse.verification.rtl/irq/connected` | Boolean true iff `poll-and-irq`. |
| Scenario `/extensions/io.xverse.verification.rtl/trace` | Exact admitted none/VCD object from `reference-xdl.md`. |

Artifact array order is already fixed by the normative graph. Both copies of each repeated identity/case must agree. A typed render contains no remaining artifact token. M1 cannot offer VCD. The finite provider mapper independently performs these same equalities; frontend correctness is not trusted.

Save through existing `PUT /api/v1/projects/{projectId}/documents/{documentId}` with `{format:"json",content:<the complete UTF-8 JSON source string>}` and `If-Match:"<numeric revision>"`. This API saves source even when the overall project is not yet valid. Each response returns the complete project with incremented revision and its ETag. Source saves are **atomic per document, not across documents**; no multi-document transaction is claimed. Do not use `POST /edits`: its current semantic operation set cannot replace these artifact/profile leaves and requires an initially valid project.

Use this fixed sequence, omitting a PUT only when that document's candidate bytes already equal its current bytes:

1. Re-fetch capabilities immediately before Apply. If the selected set/entry or permitted trace format changed, stop before source writes and require a refreshed preview. Clear current preflight/start intent and disable other authoring/start actions in this client while the save is in flight.
2. PUT the complete Deployment at project revision `R`. If changed, retain its returned project and revision `R+1` using the existing App `commitProjectRevision` generation checks.
3. PUT the complete Scenario with the **returned** current revision, never the earlier `R`. Commit its returned project the same way. If only case/trace changed, this is the sole source save.
4. Read back the current project and capabilities. Compare the exact candidate resource values, repeated tuple, selected case/trace and current enrollment set; ignore stale responses from a different project-load/interaction generation. A newer unexpected project revision or changed tuple/set is a conflict, never Apply success. Only now report **Enrolled build applied** and allow a new existing preflight.

For first application, the intermediate revision still contains unresolved Scenario identities; when switching builds it normally contains mismatched Deployment/Scenario identities. Such input must fail provider admission before any native acquisition. If the two builds share identical executable and receipt tuple, they are the same entry by the uniqueness rule. A case-only edit affects one document and commits atomically. A currently valid old project may still be run from another tab using its existing independently validated frozen snapshot; this authoring flow does not retrospectively revoke unrelated existing snapshots or claim a global edit lock.

On HTTP 412/428, source-integrity conflict, transport ambiguity, selection change or failed second PUT, stop the sequence. Keep the last confirmed project and candidate preview, show **Source update incomplete; reload and compare**, and keep Apply/start disabled in this panel until reload/reconciliation. Do not roll back with blind PUTs, automatically overwrite another tab, retry against a new revision, or report a two-file transaction as successful. Existing project revision history preserves both commits. After reload, inspect whether neither, one or both candidate documents actually committed; a user may explicitly Apply again against the current revision to complete the same full tuple or choose another. The same generation checks prevent an old response from replacing a newly opened project. An intermediate project with mixed identities remains saveable/inspectable but cannot pass current backend admission.

Formatting of the two touched JSON documents may be regenerated deterministically; the complete saved source bytes are authoritative and remain visible in the existing source editor/history. Preserve permitted description values and do not rewrite the other four documents. Existing unknown/unsupported source stays intact: no typed control silently drops fields to make it fit this fixture.

## 6. Preflight, staleness and required verification

Existing backend preflight compares all six resources to the finite contract, resolves one complete tuple against current independent enrollment, verifies receipt/source/runtime/ELF/model identities and trace capability, and captures current installation/capability identity. Existing start rechecks those frozen identities and actual trusted bytes. A copied descriptor, an enrolled tuple from a different host, a stale set ID, a browser-supplied receipt or mutually consistent forged Deployment/Scenario source cannot bypass these checks. Read-only receipt endpoints do not mint or consume execution authority. Staleness detected after source save invalidates readiness, but does not erase the authored source or historical evidence.

Required future acceptance under existing RV-AC02/03/04/05/08/17 and STV-T002/T003, with STV-T001/005/006 authoring/UI/reader contributions, includes: first static project with no provider; refreshed real enrollment applied without recreating the project; every repeated leaf changed together; unknown/forged catalog metadata; actual pre-run receipt/provenance bytes and digest check; denied executable/host-path reads; mixed tuple and duplicate enrollment refusal; stale set before Apply and before preflight/start; M0 build with VCD requested; draft preservation; lost first/second save responses; failed second PUT; concurrent-tab 412; project-switch/late-response generation guards; recovery by explicit reload/re-Apply; and a successful first real M1 preflight/run after actual native qualification. Observe **no native acquisition** for refusal cases. These are future implementation tests, not claims of execution by this plan; no new task or acceptance-case IDs are introduced.

No new production paths are needed. Allocate projection/read lookup to existing planned `providers/renode_verilator/{enrollment,installation,__init__}.py`; static blueprint/discovery to `blueprints/rtl_cosim.py` and `xdl/examples.py`; closed HTTP models/read/API to `hardware_verification/{models,reader}.py` and `api/hardware_verification.py` with `api/app.py` registration; UI coordination to `HardwareVerificationPanel.tsx` and `app/App.tsx`; generated contracts/client to the already allowlisted API/OpenAPI/TypeScript files. Extend the existing planned admission/evidence/e2e test files. Parent task allocation must include this M1 reader under STV-T002/006 and UI flow under STV-T001/005; adding a new generic editing route is outside this contract.
