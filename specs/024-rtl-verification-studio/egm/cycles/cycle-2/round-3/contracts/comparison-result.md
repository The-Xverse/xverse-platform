# Closed hardware comparison record and HTTP projection — planned v1

**Status: PLANNED.** This is the normative representation for STV-T008 and RV-AC21. It repairs G2-IR-002 and fixes the source-reference versus case-compatibility distinction in G2-D-002. It specifies future persistence/API behavior; the accompanying examples were schema-validated only, not produced by a simulator or application test.

[comparison-result.schema.json](comparison-result.schema.json) is the closed JSON Schema2020-12 source:

| Schema location | Type / use |
| --- | --- |
| Root | `HardwareComparisonView`, identical POST/GET response shape |
| `#/$defs/storage` | `StoredHardwareComparison`, value persisted under existing Store kind `hardwareComparison` |
| `#/$defs/record` | `HardwareComparisonRecord`, immutable original decision |
| `#/$defs/request` | Validated comparison request |

The root and every nested model reject unknown properties. Every listed property is required; null is admitted only where the schema explicitly says so. Reject duplicate JSON keys before validation, nonfinite numbers, booleans or floating-point encodings where unsigned integers are required, unsupported schema versions, and coerced values. The semantic checks in this document supplement the structural schema; JSON Schema alone cannot enforce equality between fields or verify original files.

## 1. Request admission and source identity

The request is exactly `{runId,bundleId,mappings,fields}`. Keep the admitted array order in the immutable request. `fields` is a unique nonempty subset of the seven names, maximum7; `mappings` has one or two unique phase mappings. Both known source IDs must exist; an unknown run/import returns the existing not-found404 without creating a comparison.

Each mapping is `{runCaseId,externalCaseId,phase}`. Validate runCaseId against the actual selected run's canonical case, and externalCaseId against the actual selected imported report's canonical case. Both must be members of `poll-and-irq|irq-disconnected`; arbitrary aliases or IDs that do not name their respective source reject422. The two IDs **may differ**. A valid native positive case mapped to a valid external negative case reaches compatibility assessment and produces retained `incompatible`, provided source integrity/coverage are otherwise sufficient. It is not an unsupported request merely because the cases differ. A repeated phase rejects422. The report still contains one canonical case and exactly its two phases; multi-case imports remain unsupported.

`after-run` and `after-settle` identify the two contract-defined observations. A known run whose expected phase has not produced a verified capture may be compared as `indeterminate`; this is missing observation, not an unknown phase identifier. Selecting a different phase or any timing field rejects422. This allows the API to represent the specified missing-capture case without fabricating a snapshot.

Only the same original source bytes captured for this comparison may supply observations. Use public source readers and bounded original-artifact verification. Do not activate a tool, reconstruct the runtime, read current hardware, or use today's enrolled installation to fill a historical gap.

## 2. Exact stored value and HTTP envelope

Persist exactly this closed wrapper as the value of Store kind `hardwareComparison`, keyed by comparisonId:

```json
{
  "schemaVersion": "xverse.hardware-comparison-storage/1.0",
  "recordDigest": "sha256:<64 lowercase hex>",
  "record": "<HardwareComparisonRecord object>"
}
```

The quoted placeholder above is explanatory notation, not a schema-valid instance; the example file contains complete valid objects. `record.schemaVersion` is `xverse.hardware-comparison/1.0`. No new SQL table or mutable second run database is introduced. Store idempotency metadata remains in its existing private mechanism, outside this closed public record.

POST and GET return exactly:

```json
{
  "schemaVersion": "xverse.hardware-comparison-view/1.0",
  "recordDigest": "sha256:<64 lowercase hex>",
  "record": "<the immutable original record>",
  "current": "<fresh current-integrity projection>"
}
```

The actual record contains exactly `schemaVersion,comparisonId,createdAt,request,requestDigest,sources,sourceStates,overallStatus,rows,qualification,reasonCodes`, with shapes in the schema. The view does not flatten current integrity into the original record. `recordDigest` is SHA-256 over the canonical UTF8 encoding of the entire record, which contains no self-hash member. `requestDigest` likewise hashes the canonical UTF8 request. Use Studio `storage.core.canonical`: sorted object keys, compact separators, ensure_ascii=false, allow_nan=false; retain array order. Prefix each digest with `sha256:`. All-zero placeholder digests are invalid implementation data.

`createdAt` is the actual record creation wall-clock time; `current.checkedAt` is the actual recheck time. Both use UTC `YYYY-MM-DDTHH:MM:SS.mmmZ` (exactly24 characters, milliseconds, seconds00–59). Validate calendar dates, not only the pattern. They describe host observations and do not align simulator clocks. A wall-clock adjustment is not inferred to reverse causal order; comparisons do not subtract these timestamps to derive simulation timing.

Generate comparisonId using the existing backend ID mechanism with prefix `hwcmp-`. Never accept a caller-chosen replacement record ID. A new record returns201. Repeating an identical idempotent request returns200 with the same comparisonId, record and recordDigest; the `current` projection is rechecked and may differ. A changed body under the same idempotency key conflicts under existing Store rules. The idempotency callback stores/returns the immutable record reference; the HTTP handler computes the current projection afterward, so a stale projection is not the durable idempotency result.

GET returns200 for a readable valid stored record even when an original source has since changed or disappeared. Unknown comparisonId returns404. A stored wrapper/record with invalid schema or recordDigest returns409 `HARDWARE_COMPARISON_RECORD_INVALID` and is not presented as trustworthy history. An unsupported stored schema returns422 `HARDWARE_COMPARISON_UNSUPPORTED`. Never silently rewrite or upgrade a stored record. These errors are distinct from a valid record whose source now has invalid integrity.

Bounds: at most128 retained comparison records; existing identical idempotent retries do not consume capacity. Refuse a new record at capacity with `RTL_LIMIT_EXCEEDED`413. Canonical stored wrapper bytes must be<=32768; HTTP view bytes<=65536. The source pins and row structures below keep normal records well below those limits. No pagination/list endpoint is added by this contract.

## 3. Source pins and their exact meaning

`sources` has exactly `native` and `external`. These pin original identity, not current mutable installations.

| Native member | Identity bound |
| --- | --- |
| runId, snapshotId, caseId, contractRef | Selected frozen run, input snapshot and admitted canonical case/contract |
| lifecycleSourceId, hardwareSourceId | `lc-`/`hw-` plus first32 lowercase SHA256 hex over UTF8 runId; distinct evidence roles |
| planDigest | Actual compiled plan identity, never substituted with Studio input semantics |
| inputSemanticDigest | Actual frozen Studio/XDL input semantic identity |
| lifecycleManifestDigest | SHA256 of the original lifecycle Argus manifest bytes |
| hardwareManifestDigest | SHA256 of the original hardware Argus manifest bytes |
| captureDigest | SHA256 of original retained capture.json UTF8 bytes |
| provenanceDigest | SHA256 of original retained provenance.json UTF8 bytes |
| firmwareDigest, modelDigest, installationDigest | Original ELF, native model and stable enrolled installation identities retained with that run |
| rtlSourceDigest | Original composite source-closure identity defined by [rtl-source-identity.md](rtl-source-identity.md), verified against the retained receipt/source-provenance subset |
| functionalConfigDigest | Original functional-configuration identity defined by the runtime contract |

Native digest members are explicitly Digest-or-null because an identified run can fail before producing all of these original facts. A null pin is not a wildcard and is never replaced by a later artifact in the same record. Known expected digests may be retained even when the corresponding original is currently unavailable; an unavailable observed value remains null/unknown. Never derive an identity from unverified changed bytes to make them appear original.

| External member | Identity bound |
| --- | --- |
| bundleId, caseId, contractRef | Selected original import and its asserted canonical case/contract |
| producer, toolVersion | Original report's asserted producer/version, not independently attested authenticity |
| reportDigest | SHA256 of the canonical normalized report bytes retained at import |
| rawDigest | SHA256 of the exact decoded original raw bytes retained at import, equal to the admitted rawSha256 |
| firmwareDigest, rtlSourceDigest, functionalConfigDigest | Original report's asserted functional identities |

An external import must already have passed the import schema/hash/publication contract, so these pins are non-null and read from its retained identity metadata. If that identity record itself cannot be read or validated, reject source selection rather than invent a bundle. If only its pinned source bytes are unavailable or changed, retain an indeterminate comparison with those known expected pins.

Native model and installation bytes need not equal an external simulator's implementation; they are provenance, not cross-simulator equality conditions. Firmware ELF, RTL source closure, functional configuration and contract/case identity are compatibility conditions. Manifest pins bind their original indexes; use the public reader to verify the complete indexed evidence/artifact closure, including referenced portable receipts. Merely matching a manifest file hash does not exempt its indexed files from verification. No executable ELF/model needs to remain installed for comparison readback.

The external `rtlSourceDigest` asserts the identical one-member, repository-relative path/hash recipe in rtl-source-identity.md; the import alone does not verify its source bytes. Substituting the raw `top.sv` hash on the external side makes a complete otherwise valid pair `incompatible` with `RTL_IDENTITY_MISMATCH`. A malformed native receipt/source-provenance agreement instead fails native integrity first. Copying a raw hash to both visible source pins cannot bypass validation of the original native composite.

## 4. Source states, rows, and assessments at creation

`record.sourceStates` retains exactly the source assessment used to create the original decision. Each source state is `{availability,integrity,completeness,reasonCodes}`:

- availability is `available` only when all original bytes required for this comparison can be read; otherwise `unavailable`.
- integrity is `invalid` if a required original fails a known digest/schema/public-reader check; otherwise `unavailable` if a required check cannot be made or lacks an original pin; otherwise `valid`. Invalid takes precedence over unavailable when both are observed within one source.
- completeness is `complete` only for admitted complete evidence containing the two required observations; `partial` for valid but explicitly incomplete coverage; `unknown` for explicitly unknown coverage or when integrity/availability prevents a reliable coverage assessment. Native completeness respects the original public readers' assessment. External completeness requires both declared phases complete with all seven raw words present.

Rows follow the exact request.mappings order; each row's `mapping` must equal the corresponding request mapping. Its fields follow request.fields order and contain exactly those names once each. Each field entry is `{name,native,external,status}`. Values are original u32 observations, or null when unavailable; a null never means zero or equality. A side with invalid/unavailable original observation bytes supplies null values, not data parsed from those changed bytes. A side independently verified at creation may retain its known values even when the other side makes the comparison indeterminate.

`firmwareVerdicts` is `{native,external,status}`. Its values are **phase-specific** pass/fail/unknown, decoded from that mapped raw verdictWord under the fixed reducer, not copied from the run's aggregate verdict. The external assertion must already agree with its raw word as required by import validation. `caseAssessments` is `{native,external}` and refers to the fixed-oracle **whole two-phase case assessment** for each respective source, not a renamed phase verdict. Missing/incomplete observations make that assessment indeterminate; malformed native capture may make it error. It is displayed but is not an additional equality axis.

For the exact IRQ-disconnected signature, both firmware verdicts are fail and both case assessments are pass. That can yield `equal-for-selected-functional-fields`; it never converts the firmware failure to pass. If an otherwise compatible external selected raw value differs, its case assessment may fail and the comparison is different because of the selected value, not because the aggregate case-assessment label differed.

## 5. Deterministic status and reason rules

For each row, apply these gates in order:

1. Invalid/unavailable source integrity, missing required compatible identity, incomplete coverage, missing selected observation or unknown phase firmwareVerdict → `indeterminate`. All field and firmware comparison statuses are `indeterminate`; retain independently verified values, but do not compare them as an admitted complete pair.
2. With complete verified inputs, mismatching contract, actual canonical cases, firmware ELF, RTL closure or functional configuration → `incompatible`. All field and firmware comparison statuses are `not-compared`, even when their displayed numeric values happen to match.
3. Compatible complete inputs → compare each selected integer exactly and phase firmwareVerdict independently. Each comparison status is `equal` or `different`. Any difference makes the row `different`; all equal gives `equal-for-selected-functional-fields`.

Case assessments do not alter this precedence. Different observational clock domains do not make value-only comparisons incompatible; differing configured IP frequency changes functionalConfigDigest and does. Timing remains not-evaluated.

`record.overallStatus` is the highest-precedence row status: indeterminate, then incompatible, then different, then equal-for-selected-functional-fields. Do not aggregate by the first array row. The same precedence applies when two selected phases disagree.

The schema's closed reason-code vocabulary has these meanings:

| Codes | Meaning |
| --- | --- |
| NATIVE_SOURCE_UNAVAILABLE / EXTERNAL_SOURCE_UNAVAILABLE | Required original bytes cannot be read |
| NATIVE_SOURCE_INTEGRITY_INVALID / EXTERNAL_SOURCE_INTEGRITY_INVALID | Original digest/schema/public-reader verification fails |
| NATIVE_OBSERVATION_MISSING / EXTERNAL_OBSERVATION_MISSING | The required mapped observation is absent |
| PARTIAL_COVERAGE | A valid source declares or demonstrates incomplete required coverage |
| COVERAGE_UNKNOWN | Required coverage is explicitly unknown despite readable original bytes |
| UNKNOWN_FIRMWARE_VERDICT | Either mapped verdict cannot be decoded to pass/fail |
| IDENTITY_UNAVAILABLE | A required compatibility identity is unknown, not a wildcard |
| CONTRACT_MISMATCH / CASE_MISMATCH | Verified original contract IDs or actual canonical cases differ |
| FIRMWARE_IDENTITY_MISMATCH / RTL_IDENTITY_MISMATCH / FUNCTIONAL_CONFIG_MISMATCH | Corresponding verified compatibility digests differ |
| FIELD_DIFFERENCE / FIRMWARE_VERDICT_DIFFERENCE | A compatible complete pair has the corresponding unequal value/phase verdict |
| NATIVE_SOURCE_CHANGED / EXTERNAL_SOURCE_CHANGED | A later check differs from a non-null original pinned digest |
| SOURCE_NOT_PINNED | A later artifact cannot be compared to an original pin because that pin was null |

Use only applicable reasons. Sort each reason array lexicographically, remove duplicates and retain at most the first16. For an original non-equal row, retain at least one causal reason. Equal rows have an empty reason array. Original overall reasonCodes is the bounded sorted union of row reasons. Do not emit FIELD_DIFFERENCE for fields that were not admitted for comparison. Source-specific state reasons may be retained alongside those causal row reasons, but current-only SOURCE_CHANGED/SOURCE_NOT_PINNED reasons do not retroactively enter original records.

`qualification` has exactly five constant fields: scope=`selected-functional-fields`; normalizationAuthority=`user-supplied`; producerAuthenticity=`not-attested`; timing=`not-evaluated`; fullSystemEquivalence=`not-evaluated`. It remains present for every status. A byte hash, equal selected values, or successful negative case does not attest vendor provenance, verify the user's normalization, or establish Palladium equivalence.

## 6. Current integrity projection and immutable history

`current` is exactly `{checkedAt,integrity,status,sources,reasonCodes}`. Its sources have the same state shape as sourceStates, assessed **now against the original non-null pins**. A recorded null pin cannot be filled by new bytes; report SOURCE_NOT_PINNED and unavailable integrity for that source. Availability can become available while original-pin verification remains unavailable. Creating a new comparison is required to use newly available observations.

Recheck recordDigest first, then selected original source manifests, capture/provenance, import report/raw bytes and the original indexed closure. A changed digest gives the corresponding SOURCE_CHANGED reason and invalid integrity. An original reader/schema failure without a differing observed digest gives SOURCE_INTEGRITY_INVALID. Missing bytes give SOURCE_UNAVAILABLE. Never execute or re-enroll tools while rechecking.

Aggregate current.integrity is invalid if either source is invalid, otherwise unavailable if either is unavailable, otherwise valid. If it is not valid, current.status is indeterminate. If valid, current.status remains record.overallStatus, including an original indeterminate result; GET does not recompute original row outcomes from changed/new data. current.reasonCodes is the bounded sorted union of current source reasons; when current integrity is valid, it also includes original record.reasonCodes so a retained original incompatibility/difference remains explained.

The original record, its sourceStates, rows, qualification, createdAt and recordDigest remain byte-identical across reads. The UI displays the original decision with a separate current-integrity indicator and uses current.status for current qualified presentation. A previously equal record with changed external bytes therefore retains original equal rows and fail/pass negative-case facts while current.status becomes indeterminate. It must not look like a newly verified equal result.

## 7. Synthetic examples and implementation validation

[comparison-examples.json](comparison-examples.json) contains five full schema-valid views:

1. Equal expected IRQ-negative signatures in both phases.
2. A compatible external mailboxResult difference.
3. An originally missing native capture, represented as indeterminate/null.
4. A later GET of example1 whose external source changed; record and recordDigest remain identical to example1.
5. Valid mappings between different actual canonical cases, producing retained incompatible.

The fixture notice is outside the closed views. Every digest is nonzero and explicitly synthetic. RequestDigest and recordDigest hash the actual shown canonical JSON; rtlSourceDigest is derived from the synthetic source pair in rtl-source-identity-examples.json. Other source pins remain synthetic label hashes. These values are never eligible execution identities or live evidence. Root-schema validation, storage/record validation and digest/identity assertions for these examples are document checks only.

Future implementation must validate: structural closure; strict decoding; request/source mapping equality; row and field order/count; exact digest verification; source-state/row/overall/current precedence; code applicability; full negative-case reducer; original-record immutability; changed/missing source handling; idempotency and capacity. Allocate to the already listed models/comparison/API/generated-client/UI and tests under STV-T008. Do not add generic recorded-observation comparison behavior or change its admission contract.
