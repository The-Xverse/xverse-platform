# RTL source identity — reference v1 planned contract

**Status: PLANNED / NOT_RUN.** This contract resolves C2R1-D-001 / C2R1-I-001. It is authoritative for the meaning of the existing `rtlSourceDigest` across packaging, independent trust, enrollment, retained native evidence and external normalization/comparison. It adds no production path, payload member, public field or qualification-input field. Owners remain RV-T004, STV-T002/STV-T006 and STV-T008 in the existing 84-path allocation. [rtl-source-identity-examples.json](rtl-source-identity-examples.json) supplies document/hash witnesses only.

## 1. Exact member set and preimage

For `urn:xverse:verification:m55-apb3-reference:v1`, the complete owned RTL source closure has **exactly one member**:

```text
examples/rtl-cosim/m55-apb3/rtl/top.sv
```

The root is the selected **source repository root**, not the fixture directory, `rtl/`, installed bundle, simulator working directory or an absolute host path. The spelling above is exact, case-sensitive ASCII with `/` separators. No prefix stripping, basename substitution, path alias, Unicode normalization or `.`/`..` resolution is allowed. The actual member must be a Git-tracked regular file at the selected clean build revision, with original bytes matching the build receipt's `sourceFiles` inventory. The reference build must compile this entire source and no additional RTL source/include. The selected original reference CMake sets `VTOP` to `rtl/top.sv`, whose module is self-contained; this is a source-inspection fact, not qualification evidence.

There is no caller-selected glob or recursive membership discovery for this identity. Missing, duplicate, renamed or additional RTL members fail this reference contract. A target requiring another RTL member, include or path needs its own reviewed membership contract and contract identity before admission; appending an entry or changing the file extension filter under this v1 is prohibited. A byte change to the same member is a new source identity and requires the existing clean-successor qualification and independent trust selection.

Let `C(value)` be exactly:

```python
json.dumps(value, sort_keys=True, separators=(",", ":"),
           ensure_ascii=False, allow_nan=False).encode("utf-8")
```

There is no BOM, leading/trailing whitespace or trailing newline. Object keys are sorted lexicographically at every depth; arrays keep their specified order. This preimage contains only arrays and ASCII strings. `H(bytes)` is `"sha256:" + hashlib.sha256(bytes).hexdigest()`, with exactly 64 lowercase hexadecimal characters after the prefix. In particular, the inner hash includes the literal `sha256:` prefix; it is not bare hexadecimal, uppercase text, a raw 32-byte digest or a Git object ID.

For every member, first hash the **original file bytes** without decoding, newline conversion, BOM removal or source normalization. Construct pairs of exactly two strings, `[repositoryRelativePath, H(originalFileBytes)]`. Sort pairs lexicographically by path, reject duplicate paths, and require the path list to equal the exact membership above. Then:

```text
rtlSourcePairs = [["examples/rtl-cosim/m55-apb3/rtl/top.sv", rawTopSvDigest]]
rtlSourceDigest = H(C(rtlSourcePairs))
```

The outer preimage is the array itself: no wrapper object, schema/version field, file size, source revision, contract URN, trailing newline, additional domain prefix or resulting digest is included. The contract identity selects this exact preimage definition. A different target must define its membership explicitly rather than silently changing this array's meaning.

`sourceFiles[].sha256` remains the original-file-byte digest. Its `sizeBytes` is separately checked but is not inserted into the pair. Generated C++, wrapper/bridge C++, IntegrationLibrary sources, firmware, templates, compiled model and source-provenance JSON do not participate in `rtlSourcePairs`; their existing build and qualification identities still bind them. `verification.inputs.sourceFilesDigest` continues to hash the **complete** sourceFiles array with paths, sizes and raw hashes. It is not `rtlSourceDigest` and its preimage is unchanged.

## 2. Existing source-provenance member and acyclic agreement

The existing `reference-provenance.json` is a committed portable source statement, retained unchanged in the eight-member bundle. Preserve its closed root shape from [runtime-and-evidence.md](runtime-and-evidence.md): exactly `schemaVersion`, `referenceRevision`, `successorRevision`, `dirtyDiffDigest`, `files`, `limitations`. Do not add an `rtlSourceDigest`, build receipt digest, bundle digest or containing-commit field to it.

For this reference, apply these exact values and meanings:

| Member | Requirement |
| --- | --- |
| `schemaVersion` | Literal `xverse.rtl-source-provenance/1.0`. |
| `referenceRevision` | Literal `70ca4217a417bd67c3a6d84a8010319c40812266`, the original reference source origin. |
| `successorRevision` | `null` when the original reference commit supplies the complete listed source inventory and bytes; otherwise the full 40-character lowercase hexadecimal ID of an already existing clean source commit supplying that inventory and bytes. It must differ from referenceRevision and from the build receipt's containing sourceRevision. |
| `dirtyDiffDigest` | `null`; dirty source remains inadmissible. |
| `files` | The exact complete fixture-source inventory described below, sorted by unique repository-relative path, with 1–127 closed `{path,sizeBytes,sha256,sourceRevision}` objects. Paths, sizes and raw hashes follow build-receipt FilePin rules. Every `sourceRevision` equals `successorRevision` when nonnull, otherwise `referenceRevision`. |
| `limitations` | At most 16 nonempty strings of at most 256 Unicode characters each; no paths to private hosts, credentials or source excerpts. |

The existing 64KiB original-byte bound applies. Require valid UTF-8 JSON with no BOM, duplicate/unknown keys, unsupported version, nonfinite values, invalid digest/revision spelling, coercions, or boolean/floating-point integer values. Original member bytes need not equal canonical JSON: retain and hash their exact admitted spelling, including formatting/newlines. The closure always uses `C` of the extracted pairs, not a hash of the provenance file.

Let `P` be the parsed source-provenance member and `B` the admitted outer build receipt. `P.files` covers **every** Git-tracked regular file below `examples/rtl-cosim/m55-apb3/`, excluding only `examples/rtl-cosim/m55-apb3/reference-provenance.json` itself. It therefore retains all ported RTL, firmware, CMake, wrapper, runner, tests, templates, dependency, README and XDL byte hashes. It is neither a caller-selected subset nor the one-member RTL closure. Agreement means **all** of the following:

1. At qualify/package, independently enumerate the fixture subtree at the one stated pre-existing origin commit, excluding only the provenance file itself. Every listed file is regular tracked source with the stated original-byte size/hash, and the inventory matches exactly without omissions or additions. If the complete inventory/bytes equal the original reference, use the null successor form. Otherwise a nonnull successor supplies that complete source snapshot; later provenance-only/build changes may preserve the origin.
2. Project all `P.files` to `{path,sizeBytes,sha256}` and require exact equality with `B.sourceFiles` after excluding its unique provenance-file entry. Then select only the fixed RTL member from each list and independently derive the §1 pairs: their canonical pair bytes and `rtlSourceDigest` must be identical. Do not equate the provenance file's own hash or an individual member's raw hash to the closure digest.
3. The unique `B.sourceFiles` entry `examples/rtl-cosim/m55-apb3/reference-provenance.json` has exactly the size and original-byte hash of the packaged `reference-provenance.json`. Its bundle-manifest size/hash and `selectedTrust.referenceProvenanceDigest` agree with those same original bytes. The selected trust's `rtlSourceDigest` equals the calculated closure digest from step 2.
4. Enrollment repeats every equality reproducible from the actual bundle and independently selected receipt/trust. Historical Git origins are checked at qualify/package and retained as authenticated historical facts; runtime enrollment does not require a source checkout or claim to rerun that check.

`P.files` deliberately excludes `reference-provenance.json` itself; generated receipts/manifests/outputs remain outside the committed fixture-source subtree under the existing build recipe. The full build source inventory still includes the committed provenance file as an ordinary raw-byte source entry. First commit any changed fixture-source snapshot, then author the provenance statement naming that already existing origin, commit the provenance/build candidate without changing any covered source, and qualify/package the resulting clean containing commit. `B.sourceRevision` names that containing commit and need not equal the files' source origin. Never write the containing commit ID back into its own committed provenance file. This order has no file self-hash, Git commit fixed point or qualification/bundle/trust cycle.

## 3. Propagation and comparison

| Boundary | Required value and check |
| --- | --- |
| Package / outer receipt | Derive the one-member pair array from validated `B.sourceFiles`; cross-check the provenance projection and actual source bytes as above. Preserve the existing raw hashes. |
| Independent trust | `selectedTrust.rtlSourceDigest` equals the calculated composite. A raw-leaf substitution refuses before any native acquisition even if the value matches the digest grammar. Independent selection of the complete tuple remains required. |
| Stable installation | Copy that complete selected trust entry, including this composite, into the existing installation preimage. The original trust-byte digest and downstream installation/enrollment hashes change if a trust value changes. |
| Enrollment projection | Copy the same composite unchanged to `enrolledBuilds[].rtlSourceDigest`; recompute enrollmentId/set digest under their existing preimages. |
| Native provenance and result | Retain the same admitted composite in `artifacts.rtlSourceDigest` and the corresponding public result projection. Historical readback verifies the retained receipt/provenance agreement; it does not substitute current installed source or use `modelDigest`. |
| External normalization | The normalizer uses the same path root, exact member set, original-byte leaf hash, pair order and `C`/`H` recipe for `report.rtlSourceDigest`. It remains a user-supplied claim, not independent verification of external source bytes. |
| Functional comparison | Native and external `rtlSourceDigest` must be equal after existing integrity/completeness gates. Different nonnull values produce `incompatible` with `RTL_IDENTITY_MISMATCH`; missing required identity retains the existing indeterminate rule. |

Import contains no external source closure or raw RTL file, so it cannot recompute the asserted source digest and must not claim to detect every false or raw-leaf assertion at import time. A raw-leaf assertion may pass digest syntax; comparing it with the verified reference composite rejects functional compatibility as `RTL_IDENTITY_MISMATCH`. A native source contract/equality failure is an integrity failure, taking precedence over compatibility. Merely replacing every visible field with the same raw hash does not bypass the mandatory native receipt calculation.

## 4. Document witnesses and future checks

At the selected original source revision, the 2,724-byte member has raw hash `sha256:553d9c27d8bd4b9c3d82727391cab37c05bd82ea9259c14f49bf4ed17dd55f0c`. Its exact pair preimage is:

```json
[["examples/rtl-cosim/m55-apb3/rtl/top.sv","sha256:553d9c27d8bd4b9c3d82727391cab37c05bd82ea9259c14f49bf4ed17dd55f0c"]]
```

Hash those 118 UTF-8 bytes, excluding the displayed code block's newline, to obtain `sha256:caf0a80bb9980e7f3f6efe8b6bdab6764e33d2f43d8cb6f3e454fc9c43d329ec`. The raw and composite values differ. This is read-only source/hash arithmetic, not an admitted trust entry or executed build.

The example file also derives the composite from the existing synthetic build-receipt leaf without changing `verification.inputs` or `verificationReceiptDigest`, records cross-boundary equality witnesses, and specifies refusal of raw substitution, path aliases, missing/extra/duplicate members, byte and line-ending changes, malformed inner hashes and changed provenance facts. Source-byte changes with remeasured hashes remain inadmissible against unchanged selected trust; a genuinely new candidate follows the existing clean-successor process. Existing planned package/enrollment/evidence/import/comparison tests implement these checks in their already allocated files. Document arithmetic and schema checks establish no native qualification, application acceptance or independent review approval.
