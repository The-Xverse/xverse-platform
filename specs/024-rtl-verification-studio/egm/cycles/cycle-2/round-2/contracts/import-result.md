# Closed external hardware import and HTTP projections — planned v1

**Status: PLANNED.** This is the normative import representation for STV-T008 and RV-AC19/RV-AC20, with comparison consumption under RV-AC21, and repairs G3-I-003. It specifies future persistence and API behavior. The accompanying fixtures are synthetic document examples; their validation does not implement or execute the Studio application, firmware or a simulator.

[import-result.schema.json](import-result.schema.json) is the closed JSON Schema2020-12 source. Every object rejects unknown properties, every listed property is required, and null is admitted only where explicitly stated.

| Schema location | Model and use |
| --- | --- |
| Root | `HardwareImportView`, identical POST and GET-detail body |
| `#/$defs/request` | `HardwareImportRequest`, exactly report and rawBase64 |
| `#/$defs/report` | `ExternalHardwareReport`, one canonical case and its two phases |
| `#/$defs/record` | `HardwareImportRecord`, immutable original public facts |
| `#/$defs/storage` | `StoredHardwareImport`, private Store value |
| `#/$defs/idempotencyResult` | Private immutable reference returned by the Store callback |
| `#/$defs/listItem` | `HardwareImportListItem`, bounded public metadata |
| `#/$defs/listPage` | `HardwareImportListPage`, versioned items/nextCursor envelope |

Structural validation is supplemented by the exact semantic checks below. Reject duplicate JSON keys before schema validation, nonfinite numbers, coercion, booleans or floating-point encodings in integer fields, unsupported versions, invalid calendar dates and inconsistent derived values. A JSON Schema validator by itself does not check file identity, byte counts, cross-field equality or whether a number arrived using integer JSON syntax.

## 1. Request and normalized report

Authenticated POST `/api/v1/hardware-evidence/imports` accepts exactly `{report,rawBase64}`. Use existing session, CSRF, origin/host and Idempotency-Key requirements. No caller chooses bundleId, importedBy, storage paths, an expected outcome, an oracle or a derived assessment.

`report.schemaVersion` is exactly `xverse.external-hardware-result/1.0`. Its exact members are `schemaVersion,producer,toolVersion,originalName,rawSha256,normalization,firmwareDigest,rtlSourceDigest,functionalConfigDigest,contractRef,caseId,cases`.

- producer is `palladium|other`, an asserted origin label. toolVersion is1–128 characters.
- originalName is1–128 ASCII characters, begins with an alphanumeric character, and thereafter contains only alphanumeric, dot, underscore or hyphen. It is an inert display basename; it is never used as a storage filename or interpreted as a path.
- Every digest is `sha256:` followed by64 lowercase hexadecimal characters. All-zero placeholders are rejected. The firmware/RTL/configuration values remain the normalizer's asserted identities; validating their syntax does not verify an external build.
- `rtlSourceDigest` asserts the exact composite in [rtl-source-identity.md](rtl-source-identity.md): for this reference, the single repository-relative member `examples/rtl-cosim/m55-apb3/rtl/top.sv`, its `sha256:`-prefixed original-byte hash, and the specified canonical path/hash array encoding. The raw file hash, basename-relative array and native model digest are different identities. Import has no external source bytes to recompute this claim; it must not infer source verification from valid syntax. A raw-hash assertion fails compatibility against the verified reference composite with `RTL_IDENTITY_MISMATCH` under the comparison contract.
- normalization is exactly `{kind:"user-supplied",version:"1.0",description}`; description is1–1024 characters.
- contractRef is `urn:xverse:verification:m55-apb3-reference:v1`; caseId is `poll-and-irq|irq-disconnected`.
- cases has exactly two observations, ordered `after-run`, then `after-settle`. Both repeat the report's exact canonical caseId. A single report cannot mix cases or IRQ configurations under one functionalConfigDigest.

Each observation is exactly `{caseId,phase,raw,firmwareVerdict,completeness,clock,unknowns}`. raw contains exactly `verdictWord,irqCount,mailboxResult,stage,ipStatus,ipResult,pending`, each an unsigned32-bit integer or null. completeness is `complete|partial|unknown`; complete requires all seven values nonnull. Supplying all values does not override an explicit partial/unknown declaration. unknowns is an array of at most16 strings of at most256 characters. clock is null or exactly `{domain,unit,value}`; domain/unit are1–128 characters and value is a canonical nonnegative decimal string of1–64 digits, with no leading zero except `"0"`. Clocks are observations in their declared domain; they provide no cross-simulator time alignment.

firmwareVerdict is `pass|fail|unknown`, decoded only from that phase's raw verdictWord. Decode exactly1611489293 (`0x600d600d`) as pass; `(word & 0xfff00000)==0xbad00000` as fail; every other value, including null, as unknown. The supplied label must agree whenever that observation is admitted, including partial observations with a known word. A contradiction rejects the report. A phase may therefore retain firmware PASS while its coverage is partial.

Decode rawBase64 using strict standard padded Base64. Reject whitespace, URL-safe alphabet, malformed padding, noncanonical unused bits and any spelling that differs from re-encoding the decoded bytes. The empty string represents zero bytes; it supplies no additional proof of the reported observations. Recompute SHA-256 over the exact decoded bytes and require equality to rawSha256. Raw data is retained as inert bytes; no parser guesses a vendor grammar, executes source content, follows a URL or runs a supplied mapping. The relation between the raw data and normalized words remains explicitly user supplied.

## 2. Derived fixed two-phase assessment

Persist exactly `{expectedOutcome,firmwareVerdict,caseAssessment,completeness}` as `record.assessment`. These four fields are derived, never request overrides.

| Case | expectedOutcome | Expected raw values in **each** phase, in seven-field order |
| --- | --- | --- |
| poll-and-irq | firmware-pass | verdictWord=1611489293; irqCount=1; mailboxResult=591751049; stage=8; ipStatus=2; ipResult=591751049; pending=0 |
| irq-disconnected | missing-irq-failure | verdictWord=3134193672; irqCount=0; mailboxResult=1; stage=6; ipStatus=2; ipResult=591751049; pending=1 |

Aggregate firmwareVerdict is fail if either phase decodes fail; otherwise pass only if both decode pass; otherwise unknown. Aggregate completeness is complete only if both phases declare complete and contain all seven values. Otherwise it is unknown if either phase declares unknown, and partial otherwise. Null never means zero, an absent event or a matching value.

caseAssessment is indeterminate when aggregate completeness is not complete. With complete observations, it is pass only if **all seven exact values in both phases** equal that case's fixed signature; otherwise it is fail. Complete observations with an unknown firmware word consequently fail the fixed case signature, while any later value comparison still applies its separate unknown-verdict gate. Malformed data is rejected before creation; a retained import has no `error` caseAssessment. This differs from a native execution, which can retain a malformed-capture error outcome.

The successful disconnected-IRQ negative case therefore retains `firmwareVerdict:"fail"` and `caseAssessment:"pass"`. No process exit, simulator success, cleanup result, performance or timing result is derived from an external report.

## 3. Immutable original, private wrapper and exact bytes

Generate bundleId with the existing `storage.core.uid("hwimp-")`, which appends a lowercase hyphenated UUID4. The resulting identifier is exactly42 characters. Use a fresh private managed directory `hardware-evidence-imports/<bundleId>/` with two fixed members: `raw.bin` contains the decoded bytes and `report.json` contains the canonical normalized report bytes. No supplied basename affects these paths. Files must be regular managed files opened without following untrusted links; paths never appear in the public models.

Persist exactly the following wrapper under existing Store kind `hardwareEvidenceImport`, keyed by record.bundleId:

```text
StoredHardwareImport {
  schemaVersion: "xverse.hardware-import-storage/1.0",
  recordDigest: Digest,
  record: HardwareImportRecord,
  importedBy: authenticated principal string
}
```

This block is type notation. The example file contains complete JSON instances. importedBy is the exact authenticated `request.state.principal`, a nonempty string of at most128 characters without ASCII control characters. The pinned app currently assigns `local-operator`; do not accept this field from the requester or expose it in public projections. Existing session and idempotency metadata remain private in their existing mechanisms.

The original record contains **exactly** `schemaVersion,bundleId,createdAt,requestDigest,rawDigest,rawSizeBytes,reportDigest,reportSizeBytes,report,assessment,qualification`. Its version is `xverse.hardware-import/1.0`. Store.put must never be used to replace an existing import's original record. A new assertion requires a new import.

| Field | Exact derivation |
| --- | --- |
| requestDigest | SHA256 of canonical UTF8 `{report,rawBase64}` after strict admission; Base64 has its one admitted canonical spelling |
| rawDigest | SHA256 of the exact decoded original bytes; equals report.rawSha256 |
| rawSizeBytes | Exact length of those original bytes,0–4194304 |
| reportDigest | SHA256 of the exact canonical UTF8 report.json bytes |
| reportSizeBytes | Exact length of those canonical report bytes,1–16384 |
| recordDigest | SHA256 of the canonical UTF8 entire original record, which contains no self-hash field |

Canonical JSON uses Studio `storage.core.canonical`: sort object keys, compact separators, ensure_ascii=false, allow_nan=false, preserve array order, encode UTF8, and append no newline or BOM. Prefix every hash with `sha256:`. Character limits are Unicode code-point counts; byte limits are independently enforced on the canonical UTF8 serialization. Do not hash a pretty-printed report or substitute a reserialized raw source file.

createdAt is the actual import creation wall-clock time. current.checkedAt and list status.checkedAt are actual fresh verification wall-clock times. All timestamps are exactly `YYYY-MM-DDTHH:MM:SS.mmmZ`,24 characters, UTC, milliseconds, seconds00–59, with a valid calendar date. They are not simulation clocks. Do not infer causal or simulation duration by subtracting different clock domains or by assuming a wall clock cannot adjust.

qualification is exactly `{normalizationAuthority:"user-supplied",producerAuthenticity:"not-attested",executionAllowed:false,timing:"not-evaluated",fullSystemEquivalence:"not-evaluated"}`. It is retained in every original record and therefore in every detail response. Internal digest consistency does not attest Palladium origin or verify the supplied normalization. These imports never confer provider, process, hardware or execution authority.

Validate the wrapper and original record before constructing any public result: wrapper version, private principal shape, key/bundle identity, recordDigest, canonical embedded report size/digest, rawDigest/report.rawSha256 equality, fixed report schema and every derived assessment. Validate requestDigest at creation and, whenever both originals are verified available, by reconstructing the canonical admitted request from the original bytes and embedded report. A mismatch under otherwise matching original pins is invalid metadata, not a changed-source projection. Never silently repair or upgrade invalid history.

## 4. POST/detail response and fresh current integrity

POST and GET `/api/v1/hardware-evidence/imports/{bundleId}` return exactly `{schemaVersion,recordDigest,record,current}`. The view version is `xverse.hardware-import-view/1.0`. Public record and recordDigest are the original values; importedBy is absent. The private wrapper itself is never serialized as an HTTP response.

current is exactly `{checkedAt,availability,integrity,completeness,caseAssessment,files,reasonCodes}`. files has exactly raw and report. Each file state is `{availability,integrity,observedDigest,observedSizeBytes,reasonCodes}`. observedDigest is the freshly measured digest or null when no bounded stable read was possible. observedSizeBytes is a freshly observed nonnegative exact integer of at most9007199254740991 or null when unavailable/unrepresentable. It is not the original size field and never replaces it. Check a regular file's size before reading; do not read an over-limit source to compute its digest. A changed-read/file-identity race cannot produce a valid check.

| Current file condition | availability / integrity | Observed values and reason |
| --- | --- | --- |
| Stable bounded original bytes, exact original size and digest, report schema also valid | available / valid | Measured digest/size; empty reasonCodes |
| Stable bounded readable bytes with a different original size or digest | available / invalid | Measured digest/size; RAW_CHANGED or REPORT_CHANGED |
| Missing original or ordinary access/read failure | unavailable / unavailable | Digest/size null unless size was safely observed before the read failed; RAW_UNAVAILABLE or REPORT_UNAVAILABLE |
| Unsafe/nonregular/link target, over-cap file, inconsistent read or failed structural check | unavailable / invalid if no bounded stable read; otherwise available / invalid | Only safely observed size/digest, otherwise null; RAW_INVALID or REPORT_INVALID |

A report whose bytes differ is REPORT_CHANGED even when its new JSON is parseable. Do not use its new fields to update the original report, derive a new verdict or repair a missing value. If both changed and structural-invalid facts are independently established, both applicable reasons may be retained. Oversize input is refused before full reading; an over-cap file yields INVALID, without claiming a complete digest measurement.

Aggregate availability is available only when both required files have available checks. Aggregate integrity is invalid if either file is invalid; otherwise unavailable if either is unavailable; otherwise valid. If aggregate integrity is valid, current.completeness and current.caseAssessment equal record.assessment's original values. Otherwise completeness is unknown and caseAssessment is indeterminate. Preserve every original report word, assessment, timestamp, size and digest even when current integrity fails. Restoring the exact original bytes can make a later check valid again; it does not rewrite history.

The closed reason vocabulary is `RAW_CHANGED,RAW_INVALID,RAW_UNAVAILABLE,REPORT_CHANGED,REPORT_INVALID,REPORT_UNAVAILABLE`. Each array is unique and lexicographically sorted, at most6 entries. A raw file state uses RAW_* only; a report file state uses REPORT_* only. Current reasonCodes is exactly the sorted union of both file arrays. Valid file states have no reasons and nonnull original-matching observations; nonvalid states have at least one applicable reason. A valid source can have an original failing or indeterminate caseAssessment without an integrity reason.

GET returns200 for a valid stored record even if its source bytes changed or disappeared. It returns404 for an unknown bundleId. An invalid stored wrapper, record, cross-field derivation or recordDigest returns409 `HARDWARE_IMPORT_RECORD_INVALID`; an unsupported stored/import report version returns422 `HARDWARE_IMPORT_UNSUPPORTED`. This error distinction matches the comparison contract: malformed history is refused, while a valid original with altered/missing source bytes retains a qualified current projection.

New POST returns201. An identical request under the same idempotency key returns200 with the same original identity, record and recordDigest, plus a **freshly rechecked** current projection. Use existing Store.idempotent's canonical-payload fingerprint and principal/route scope; JSON member order and whitespace do not create a new identity. Its callback result is exactly `{schemaVersion:"xverse.hardware-import-reference/1.0",bundleId,recordDigest}`. On both new and repeated requests, load/verify that original reference and construct current **after** idempotency lookup. Never cache the original HTTP current projection as the durable idempotency result. A later identical retry after tampering therefore returns the same original record with invalid current integrity. A changed request under the same key uses existing IDEMPOTENCY_CONFLICT409. Reusing identical content with a different key creates a new import and consumes capacity.

## 5. List page and source-checked cursor convention

GET `/api/v1/hardware-evidence/imports` takes optional cursor and limit query parameters. The hardware endpoint defaults limit to50 and admits1–100. It follows the pinned Studio convention: `offset=int(cursor or "0")`, then select records in `Store.all` order, which is SQL `rowid DESC`, using `[offset:offset+limit]`. Non-integer cursor raises existing CURSOR_INVALID422. A negative offset or out-of-range limit raises existing LIMIT_EXCEEDED422. Keep the existing integer parser rather than inventing a Base64 cursor. An offset beyond the retained count gives an empty page with null nextCursor.

The exact body is `{schemaVersion:"xverse.hardware-import-list/1.0",items,nextCursor}`. nextCursor is `str(offset+limit)` if more rows exist, otherwise null. Because at most128 imports exist and emitted cursors always precede the last row, emitted cursors have at most3 canonical decimal digits. Do not emit the requested incoming spelling, a row ID, a timestamp or a total-count alias. Insertion between pages can move offset windows, as in the existing API; this is not a snapshot cursor guarantee.

Each item is exactly `{schemaVersion,bundleId,producer,createdAt,recordDigest,rawDigest,reportDigest,status}` with version `xverse.hardware-import-list-item/1.0`. Original metadata comes from record; status is exactly `{checkedAt,availability,integrity,completeness,caseAssessment}` from a fresh current projection for that selected row. It contains neither importedBy nor host paths, raw data, normalized words, tool version or normalization text. The explicit import namespace identifies these as user-normalized sources; detail supplies the complete qualification.

Select the metadata page first, then validate and recheck only its selected originals with the same bounds and rules as detail. Do not open every retained raw file before slicing. An invalid selected record fails the page with HARDWARE_IMPORT_RECORD_INVALID409; an unsupported selected version gives HARDWARE_IMPORT_UNSUPPORTED422. Do not skip a corrupt row and silently shift the cursor. A missing/changed source file is still a valid list item with qualified status. Safely failing enumeration of malformed stored JSON also uses the record-invalid error; it does not claim an empty collection.

Source basis: Studio revision `00569aaef5bf5a52de5199cd6ffa947656af7989`, `services/studio-api/src/xverse_studio/api/app.py` (`page`), `api/evidence_exchange.py` (`evidence_imports`) and `storage/core.py` (`Store.all`, `uid`, `canonical`, `Store.idempotent`). Existing generic routes allow up to200 items; hardware's narrower50/100 policy is deliberate and does not change generic pagination.

## 6. Bounds, publication and failures

| Resource | Hard bound |
| --- | --- |
| Retained imports |128; no automatic eviction |
| Decoded original raw bytes |4194304 bytes (4MiB) |
| Canonical standard Base64 string |5592408 characters, plus decoded-byte check |
| Incoming encoded JSON request body |6291456 bytes (6MiB), independently of unchanged global8MiB bound |
| Canonical normalized original report |16384 bytes (16KiB) |
| Canonical original record |24576 bytes (24KiB) |
| Canonical private stored wrapper |32768 bytes (32KiB) |
| Serialized POST/detail view or list page |65536 bytes (64KiB) each |
| List count |Default50, maximum100 |

Serialize API JSON compactly with UTF8 and enforce the actual response-byte cap. Character limits do not waive byte caps. Structural maxima are conjunctive: a report whose individually permitted Unicode strings jointly exceed16KiB is refused. The fixed list item shape remains below640 bytes even at its longest admitted strings;100 items fit the64KiB page. Whole fixture-document size is not an HTTP response limit.

Admit request/version/schema, decoded-size/hash, report-byte bound and fixed semantic derivations before publication. Perform capacity check, private staged file publication, Store.put and idempotency-reference insertion under the existing transaction/ownership discipline. Acquire a fresh unpredictable managed destination exclusively, write exactly raw.bin/report.json with fixed private names, verify their sizes/digests, then publish the complete directory before committing its metadata/reference. Use existing rollback hooks to remove only the newly owned staged/published files when the transaction rolls back. Never overwrite a pre-existing bundle directory or record. A crash before metadata commit can leave only an inert unreferenced private directory; readers must never discover/import it automatically or treat it as an execution asset. A committed record is the only import-discovery authority. Recheck originals for the response after commit, so a subsequent filesystem change cannot be hidden by a creation-time projection.

Capacity includes all retained records, including records whose source bytes later become unavailable. The129th new import is refused. An identical admitted retry bypasses new-record allocation/capacity and still rechecks its originals. Raw/report files and original metadata are immutable through this API; no delete, repair, executable asset or generic bundle import endpoint is added.

Use existing Problem envelopes. Invalid normalized values, strict Base64 or semantic contradictions use HARDWARE_IMPORT_INVALID422; raw hash mismatch uses HARDWARE_IMPORT_HASH_MISMATCH422. Unsupported versions use HARDWARE_IMPORT_UNSUPPORTED422. Byte/capacity bounds use RTL_LIMIT_EXCEEDED413. Invalid persisted records use HARDWARE_IMPORT_RECORD_INVALID409. Existing outer request-validation, authentication, idempotency and not-found errors remain unchanged; unexpected publication/storage failure uses the existing sanitized INTERNAL_ERROR500 and must leave no valid partially published record. Pagination errors are the existing codes described above.

## 7. Comparison adapter and document validation

The comparison source reader consumes `HardwareImportView`, never a flat legacy import shape or private wrapper. Map external bundleId from `record.bundleId`; caseId, contractRef, producer, toolVersion, firmwareDigest, rtlSourceDigest and functionalConfigDigest from `record.report`; original reportDigest/rawDigest from `record`. Use `record.assessment.caseAssessment` only for a source admitted by the current integrity/coverage gates. The mapped phase's firmwareVerdict comes from that phase's decoded original word, never the aggregate assessment.

External sourceStates availability/integrity/completeness come from current. When creating a comparison, map RAW_CHANGED/REPORT_CHANGED to EXTERNAL_SOURCE_INTEGRITY_INVALID in its original sourceStates. When rechecking an existing comparison against its original pins, map these changed-byte reasons to EXTERNAL_SOURCE_CHANGED in its current projection. Map RAW_INVALID/REPORT_INVALID to EXTERNAL_SOURCE_INTEGRITY_INVALID and RAW_UNAVAILABLE/REPORT_UNAVAILABLE to EXTERNAL_SOURCE_UNAVAILABLE in the corresponding projection. The comparison contract adds its coverage/unknown-observation reasons as applicable. Changed or unavailable bytes do not supply comparison values; the public original report remains visible as history but is not a currently verified comparison input. Valid retained original pins remain available even if source files disappear. Malformed import metadata fails source selection with the import record/version error instead of inventing an external bundle. These rules preserve the existing comparison precedence and distinguish record history from current original-byte verification.

[import-examples.json](import-examples.json) contains four complete request/private-storage/public-view examples: positive success; exact expected IRQ-negative success with firmware failure; partial coverage retaining observed firmware PASS; and complete unequal words. It also contains fresh idempotent retry, changed-raw and missing-report public projections sharing the exact negative example's immutable original, and two limit2 list pages in newest-insertion-first order. Fixture notices live outside all closed models. Raw/report/request/record digests are actually computed from the shown synthetic bytes/objects; rtlSourceDigest is the composite derived from the synthetic source pair in rtl-source-identity-examples.json. Firmware/configuration identities remain synthetic label hashes, not executed artifacts.

Document-only checks validate the schema, all nested request/report/record/storage/reference/view/item/page instances, strict Base64 round trips, digest and exact-size derivations, fixed oracles, original immutability across later views, private-field exclusion and cursor order. They also exercise rejected structural/semantic boundary examples. They are not application, firmware or simulator tests.

Future implementation checks belong in the existing allowlisted hardware_verification models/exchange/comparison, API routes/generated schemas/client, comparison UI and external-import/comparison tests under STV-T008. Test actual transactional publication/rollback, invalid stored record, missing/changed sources, fresh idempotent retries, capacity, strict bounds and read races there. This contract adds no production path and makes no Palladium parser, authenticity, execution or equivalence claim.
