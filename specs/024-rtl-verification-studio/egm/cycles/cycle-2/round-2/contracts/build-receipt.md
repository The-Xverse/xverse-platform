# Outer build receipt — planned v1

**Status: PLANNED / NOT_RUN.** Introduced after review cycle 1; the current independent review disposition is recorded in `../egm/review-status.md`. This contract closes the outer receipt gap identified as G5-I-003. It specifies future reference packaging and enrollment, not a successful build or test. [build-receipt.schema.json](build-receipt.schema.json) is the closed structural schema; the bounds, preimages and equalities below are also mandatory. [build-receipt-examples.json](build-receipt-examples.json) is a complete, visibly synthetic document example and must never be enrolled.

## 1. Bytes, authority and order

`build-receipt.json` is one of the existing eight bundle members. Let `C(x)` be sorted-key, compact JSON encoded as UTF-8, with `ensure_ascii=false`, `allow_nan=false`, preserved array order, no BOM and no trailing newline. Let `H(x)` mean `"sha256:" + SHA256(C(x)).hexdigest()`. For an actual file, `fileHash` means the same prefixed SHA-256 over its **original bytes**, without decoding or normalization. These are the canonical semantics already used by [verification-receipt.md](verification-receipt.md); they are implementable in the existing native runner with the Python standard library.

The complete outer member **must itself equal `C(parsedReceipt)` byte for byte** and be at most 1,048,576 bytes. `buildReceiptDigest` is the fileHash of those complete original member bytes; it occurs in the independent trust entry and bundle manifest, never inside this receipt. The canonical embedded `verification` is at most 262,144 bytes; its digest is `H(receipt.verification)`. Every bound is conjunctive. Reject duplicate JSON keys, unknown fields or versions, nonfinite values, booleans or floating-point syntax in integer fields, coercions, noncanonical member bytes and zero/placeholder digests. JSON Schema integer validation alone does not reject `1.0`; the strict parser must enforce the integer-token rule.

The acyclic order is: measure clean source, selected tools/helper/runtime and the four build facts; qualify those inputs; validate the selected historical qualification receipt and current build; construct this outer receipt; hash its bytes; construct and hash the bundle manifest; independently select the complete trusted tuple; enroll. No receipt or prelaunch identity contains its own hash, a later bundle/trust digest, a Studio snapshot or an execution permit. The later stable provider identity is a separate contract. Recorded native identities use [qualification-identities.md](qualification-identities.md).

## 2. Exact outer fields and bounds

All rows are required, and no other top-level key is accepted. All nested objects are also closed. `Digest` is `sha256:` plus 64 lowercase hexadecimal characters, with the all-zero digest forbidden. Paths are ASCII relative POSIX paths of 1–240 characters, using only letters, digits, `_`, `+`, `.`, `-` and `/`; no empty, `.` or `..` component, leading/trailing slash or backslash. Validate confinement and file type separately; valid spelling does not authorize an arbitrary host path.

| Key | Exact shape and bound |
| --- | --- |
| schemaVersion | `xverse.rtl-build/1.0` |
| sourceRevision | Exactly 40 lowercase hexadecimal characters, the selected complete Git commit. |
| dirtyDiffDigest | `null`; dirty source cannot be qualified or packaged by this version. |
| sourceFiles | 1–128 entries, each exactly `{path,sizeBytes,sha256}`; path is repository-relative, sizeBytes is an integer 0–16,777,216, sha256 is Digest. Sorted by unique path; aggregate source bytes at most 67,108,864. |
| tools | 1–16 entries, each exactly `{name,version,executableSha256}`. Unique name matching `^[a-z][a-z0-9.+_-]{0,63}$`, version a nonempty string of at most 512 characters, executableSha256 a Digest. Sort by name. |
| helperRevision | Exactly `c9692ca32c8c160e0c268bd0f5207359cee1626d`; selected helper worktree and index must be clean. |
| integrationSourceManifest | The exact versioned source closure in §3; its canonical bytes are at most 262,144. |
| integrationSourceDigest | `H(integrationSourceManifest)`. |
| compatibilityPatch | The five exact fields in §4. |
| artifacts | Exactly `firmware`, `model`, `rtlTest`, `compatibilitySource`; each is exactly `{path,sizeBytes,sha256}`, as specified in §5. |
| templates | Exactly the four filename keys in §5; each value is exactly `{sizeBytes,sha256}`, with integer size 1–1,048,576 and Digest. |
| commands | The exact closed command array from `verification.commands`, in the same order, 1–32 entries; the two arrays must have identical canonical bytes. |
| verification | The entire selected `xverse.rtl-verification-receipt/1.0` object, structurally and semantically validated by its schema, required test roster, original blobs and native identity derivation. |
| limitations | 1–16 nonempty strings, each at most 1,024 characters. State measured limits accurately; strings confer no authority or exemption from a failed check. |

`sourceFiles` enumerates **every Git-tracked regular file below `examples/rtl-cosim/m55-apb3/` at sourceRevision**, with the full repository-relative path and original bytes. This includes CMake, runner, firmware, RTL, adapters, tests, templates, dependencies, source provenance and the retained XDL files; it is not a caller-selected shortlist. The fixture build/evidence directory is outside that source subtree. Reject tracked symlink/submodule entries and any untracked or ignored file used as build/test/template input. Require a clean index/worktree for the selected committed inputs. At qualify/package, derive the inventory from the selected Git tree and compare each current regular file against it. This is a fixture-source identity; the separate helper revision, runtime closure and tool list identify the explicitly selected dependencies. It does not claim a hermetic digest of an entire compiler installation.

The narrower `rtlSourceDigest` is the composite defined by [rtl-source-identity.md](rtl-source-identity.md): hash the canonical array containing exactly the repository-relative member path `examples/rtl-cosim/m55-apb3/rtl/top.sv` and its complete `sha256:`-prefixed raw hash. It is not that file's raw `sourceFiles[].sha256`, nor `H(sourceFiles)`. That contract also fixes full source-provenance inventory agreement and its pre-existing source-origin/containing-commit order. `verification.inputs` and the qualification digest preimages are unchanged.

The fixed recipe's tool list contains the logical names `arm-none-eabi-gcc`, `cmake`, `ctest`, `g++`, `gcc`, `git`, `make`, `python`, `renode`, `robot`, and `verilator`; any additional directly selected executable must also be recorded within the 16-entry bound. Measure each selected executable's bytes, never the output text of a path lookup. Resolve permitted administrator tool aliases once to the same regular executable used by the recipe, then recheck that selected target. `python` is the actual interpreter; `renode` is the selected portable apphost. `robot` identifies the selected Robot entry point; when invoked as a Python module its executable hash is that actual interpreter's hash and its version identifies the Robot package. Version is the bounded trimmed version string observed during preflight, without host path substitution; a changed executable/version changes the tool digest. Tool records, portable argv and limitations contain no credentials or absolute host paths. Dependency closure beyond these selected executable facts is not fabricated by the receipt.

The closed command fields are exactly `commandId, argv, workingDirectoryRole, startedAt, finishedAt, exitCode, timedOut, cancelled, stdout, stderr`. Each log value is exactly `{sha256,sizeBytes,truncatedBytes}`. The embedded schema supplies argv, timestamp and stream bounds; the embedded contract requires the original local logs during packaging. There are no outer-only `stdoutDigest`, `stderrDigest`, raw-argv hash or sanitized-argv hash fields. Copy the already validated portable command array unchanged. Do not append the in-progress package command as if it had already succeeded inside its own output. Documented role placeholders are data and are never executed by an enrollment reader.

## 3. IntegrationLibrary source closure

The entire exact preimage is:

```text
integrationSourceManifest = {
  "schemaVersion": "xverse.integration-library-source/1.0",
  "root": "plugins/IntegrationLibrary",
  "files": [ {"path": relativePath, "sizeBytes": integer, "sha256": Digest}, ... ]
}
integrationSourceDigest = H(integrationSourceManifest)
```

`files` is sorted by unique relative path, contains 1–1,024 entries, each at most 16,777,216 bytes, aggregate at most 67,108,864 bytes. The path is relative **to `plugins/IntegrationLibrary`**, so the source is recorded as `src/renode_bus.cpp`, not an absolute path or a repeated prefix. Include every regular file in that subtree, including CMake, C++/headers, HDL and vendored socket sources. No ignore list or extension filter applies. Reject symlinks within the subtree, devices, sparse files, hard-link aliases, missing/extra files and escaping components. Hash bounded reads from no-follow regular file descriptors and check file identity around reading; do not follow a path that can be replaced between validation and hashing.

At qualify/package, enumerate and hash the actual selected Renode root, verify the complete independently selected runtime closure, and derive this exact subtree manifest. At enrollment, first verify the complete actual runtime against the selected `renode.files` and `renode.links` in [trust-record.md](trust-record.md). Filter `renode.files` by the literal prefix `plugins/IntegrationLibrary/`, strip that prefix from each path, preserve each size/hash, sort by the resulting path and wrap it in the two fixed manifest constants above. Require **exact full object equality** with the receipt's integrationSourceManifest and recompute its digest. No runtime link may lie inside this subtree. The one separately permitted SystemCModule link is outside it and is not copied into this manifest. Re-enumeration of actual runtime files must match the same subset, so a trusted declaration alone cannot hide an extra, missing or changed source.

This is metadata inside the existing build receipt, not another bundle file or another installed SDK feature. The selected official Renode 1.17.0 source snapshot inspected for this document contains 58 regular files totaling 192,064 bytes here; the example records their actual source hashes. This read-only measurement is not native qualification. The old source runner's `integration_sha256` map used a different shape and excluded selected paths; it is **not** interchangeable with this versioned digest. New code constructs the defined preimage explicitly.

## 4. Exact compatibility patch

`compatibilityPatch` has precisely these five keys:

```json
{
  "sourcePath": "plugins/IntegrationLibrary/src/renode_bus.cpp",
  "originalSha256": "sha256:4ec89bb22cbcb85b000ea4635fa7bff2cc90f729d4a120dce9a7381a7e32f2e2",
  "generatedPath": "compat/renode_bus.cpp",
  "generatedSha256": "<Digest of original generated file bytes>",
  "reason": "Adapt the pinned Renode 1.17.0 socket connect call to SocketConnectionArgs in a build-local copy."
}
```

The displayed angle-bracket value denotes a required measured Digest, not a literal admissible value. The other four values are constants. Require originalSha256 to equal the manifest entry for `src/renode_bus.cpp` and the actual selected runtime file hash. The pinned reference CMake reads this file from `${RENODE_ROOT}/plugins/IntegrationLibrary`, requires that original hash, and generates only `${BUILD_ROOT}/compat/renode_bus.cpp`; it does not modify the runtime source tree.

For byte-reproducible verification, replace exactly one ASCII byte substring `channel->connect(receiverPort, senderPort, address);` with the ASCII bytes represented by `SocketConnectionArgs args{receiverPort, senderPort, address, 3000};\n    channel->connect(&args);`. Here `\n` means one LF byte and the second line begins with four spaces. Preserve every other source byte, including the existing indentation before the matched substring and the original line ending after it. Refuse zero or multiple matches and any original hash mismatch. At qualify/package, require the actual generated build file to equal this transformation and the compatibilitySource artifact record. Enrollment can reproduce the same byte transformation in memory from the independently verified runtime source and require the generated size/hash; no missing generated source file is claimed to have been reopened from the bundle.

## 5. Four build facts and the eight actual members

| artifacts key | Exact build-relative path | Maximum bytes | Actual bundle member? |
| --- | --- | ---: | --- |
| firmware | `firmware.elf` | 1,048,576 | Yes, at that exact root name. |
| model | `libVtop.so` | 16,777,216 | Yes, at that exact root name. |
| rtlTest | `rtl_test` | 16,777,216 | No; the exact executable CTest ran is a retained build fact. |
| compatibilitySource | `compat/renode_bus.cpp` | 1,048,576 | No; this generated source is a retained build fact and its bytes are reproducible from §4. |

Each artifact is nonempty. Native qualify measures all four after building, runs the exact recorded rtlTest, and rechecks them after the selected checks. Package reopens all four under the selected build root with no-follow regular-file checks and verifies size/hash against the qualification inputs and outer facts before publishing. Build-local `build-identity.json` is useful for this comparison but is not a new package member or an authority that replaces actual file hashes. The old runner already names these four artifacts; this schema gives each a definite outer destination.

`templates` has exactly `capture.py.in`, `platform-no-irq.repl`, `platform.repl`, and `run.resc.in`. Their values describe original template bytes used for qualification, before per-run identity/path substitution. The source mapping is fixed: the first, second and fourth are respectively `capture/capture.py.in`, `capture/platform-no-irq.repl` and `capture/run.resc.in` below the fixture; `platform.repl` is at the fixture root. Their size/hash must equal the corresponding sourceFiles entries, and package copies those original bytes to the named bundle members. `templateDigest = H(templates)` with this complete four-key object, not a list of filenames or rendered output hashes.

The actual package continues to contain exactly `firmware.elf`, `libVtop.so`, `platform.repl`, `platform-no-irq.repl`, `run.resc.in`, `capture.py.in`, `build-receipt.json`, and `reference-provenance.json`, plus the separate `bundle-manifest.json`. Its existing roles, 32 MiB aggregate bound, text limits and no-link rules remain in [runtime-and-evidence.md](runtime-and-evidence.md). No `rtl_test`, `compat/renode_bus.cpp`, standalone verification receipt, command log or IntegrationLibrary file is added. Every actual member's original size/hash must match the manifest; provenance also binds the independent selected trust entry under its own schema.

## 6. Mandatory cross-checks

Let `B` be this outer object, `V = B.verification`, and `I = V.inputs`. The checks below are cumulative with the full embedded qualification and independent trust checks. A reader may not validate only the JSON schema or only a self-consistent manifest.

| Shared fact | Required exact equality or calculation |
| --- | --- |
| Source revision / cleanliness | `I.sourceRevision == B.sourceRevision == bundleManifest.sourceRevision == selectedTrust.sourceRevision`; both dirtyDiffDigest fields and selected trust value are null. |
| Fixture source list | `I.sourceFilesDigest == H(B.sourceFiles)`. At qualify/package, exact Git inventory and bytes agree; enrollment retains historical source metadata under independently trusted buildReceiptDigest. |
| Owned RTL source | Select exactly `examples/rtl-cosim/m55-apb3/rtl/top.sv` from `B.sourceFiles`. Its `sha256` remains the raw file-byte hash. Calculate `H([[entry.path,entry.sha256]])` using the exact membership/root/encoding in rtl-source-identity.md and require equality to `selectedTrust.rtlSourceDigest`; the actual compiled RTL closure has exactly that member. |
| Source provenance | Under rtl-source-identity.md §2, its complete `files` projection equals `B.sourceFiles` minus only the provenance file itself; the fixed RTL subset produces the same composite. Its original bytes also match the unique provenance sourceFiles entry, actual bundle member/manifest and `selectedTrust.referenceProvenanceDigest`. Historical origin is checked at qualify/package without a self-hash or containing-commit cycle. |
| Tools | `I.toolIdentityDigest == H(B.tools) == selectedTrust.approvedToolIdentityDigest`. At qualify/package, actual selected executable/version observations agree. |
| Helper | `I.helperRevision == B.helperRevision == c9692ca32c8c160e0c268bd0f5207359cee1626d`; actual helper is at that clean commit when qualifying/packaging. |
| IntegrationLibrary | `I.integrationSourceDigest == B.integrationSourceDigest == H(B.integrationSourceManifest)`; exact selected actual/trusted runtime subset equality in §3. |
| Generated compatibility source | `I.compatibilitySourceDigest == B.compatibilityPatch.generatedSha256 == B.artifacts.compatibilitySource.sha256`; generatedPath equals the artifact path; original source hash, deterministic generated size/hash and transformation all agree. |
| Firmware | `I.firmwareDigest == B.artifacts.firmware.sha256 == actual bundle firmware hash == selectedTrust.firmwareDigest`; all corresponding sizes agree. |
| Model | `I.modelDigest == B.artifacts.model.sha256 == actual bundle model hash == selectedTrust.modelDigest`; all corresponding sizes agree. |
| RTL test executable | `I.rtlTestDigest == B.artifacts.rtlTest.sha256`; actual selected local `rtl_test` size/hash agree at package time. At enrollment this remains an exact historical outer fact bound by selected buildReceiptDigest, not a nonexistent bundle member read. |
| Four templates | `I.templateDigest == H(B.templates)`; each value equals its fixed sourceFiles entry and the corresponding actual bundle member size/hash. |
| Qualification commands | `C(B.commands) == C(V.commands)`; unique command IDs, actual selected check references, admitted logs and all semantic rules from verification-receipt.md. |
| Full runtime | `I.renodeClosureDigest == selectedTrustDocument.renode.closureDigest == H({files,links})` for the completely verified actual runtime. |
| Trace capability | `I.traceCapability == selectedTrust.traceCapability`; required qualification roster and actual model capability match none/vcd, with no claim that M1 accepts vcd before M2. |
| Embedded original receipt | `H(V) == selectedTrust.verificationReceiptDigest`; at package time its canonical bytes equal the explicitly selected original qualification receipt file. Recompute every native prelaunch identity and original ready/capture blob per qualification-identities.md. |
| Containing receipt / bundle | Actual canonical build-receipt member fileHash equals both manifest.buildReceiptDigest and selectedTrust.buildReceiptDigest; actual manifest fileHash equals selectedTrust.bundleManifestDigest. Match one complete selected trust entry without mixing versions. |

Enrollment checks every equality it can reproduce from the actual bundle, actual runtime, complete admitted receipt and independent selected trust tuple. Sources, old tool executables, rtl_test, historical logs and native processes are not copied into the bundle. Their retained facts remain historical facts authenticated by the explicit receipt selection; enrollment does not claim to rerun them. A regenerated self-consistent receipt is a different receipt and must fail an unchanged independent selection.

Any mismatch refuses before publication at package time and before any native acquisition at enrollment. In particular, changing only `V.inputs.rtlTestDigest`, only `B.artifacts.rtlTest.sha256`, or removing the outer rtlTest destination must refuse. Recomputing native identities or the embedded digest does not waive the outer equality or independent containing digest. Reject changed IntegrationLibrary entries even when the enclosing manifest digest is recomputed, missing/extra source or template entries, a changed patch key/reason/original hash, command-array disagreement, and a ninth package member. No fallback to legacy result.json or old `build-identity.json` shapes converts those failures to success.

Also reject a raw `top.sv` hash substituted for the composite, an altered RTL path/root/member set, or changed source/provenance bytes under unchanged selected trust. Recomputing the source pair digest alone never grants successor admission. The original and synthetic raw-versus-composite witnesses are in [rtl-source-identity-examples.json](rtl-source-identity-examples.json).

## 7. Implementation and example boundary

Implement the serializers, bounded readers and comparisons in the already allowlisted reference runner/package tests and Studio enrollment/receipt readers. The production allowlist remains 84 paths; this document adds no production path, native helper binary, SDK dependency or package member. The example wrapper contains a full outer object and expected canonical sizes/hashes, plus explicit negative mutations. Its synthetic command results, executables, source revision and source bytes are visibly marked and provide only document/schema coverage. Only its separately described IntegrationLibrary/compatibility source calculations came from read-only local source inspection. A document check is not an executed qualification case, M0 pass, enrollment approval or EGM re-review. The exact current independent review disposition is recorded separately in `../egm/review-status.md`; example arithmetic itself establishes no review approval.
