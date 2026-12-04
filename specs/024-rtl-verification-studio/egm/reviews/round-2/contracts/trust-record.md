# Independent host trust record — v1 planned contract

Status: PLANNED / NOT_RUN. Owners: RV-T004 and STV-T002. This closes the admission distinction between an internally consistent bundle and an explicitly trusted executable build. No new SDK authority, public upload path, signing infrastructure or reproducible-build claim is introduced.

## Authority and creation

The trusted host operator supplies two separate launcher options: `--rtl-reference-bundle ABSOLUTE_DIRECTORY` and `--rtl-trust-record ABSOLUTE_FILE`, plus `--renode-root ABSOLUTE_DIRECTORY`. These options are accepted only by the existing native host launcher; project imports, APIs, browser requests and the bundle manifest cannot set or replace them. Implement in the already allowlisted `host/launcher.py` and `providers/renode_verilator/{enrollment,installation}.py`.

The trust file is an administrator-controlled, regular, no-follow file outside the untrusted bundle directory and outside imported project trees; maximum 1MiB. Read its actual bytes once at host startup, validate the closed format below, retain its digest and frozen contents as private enrollment authority, and recheck the original file digest before each start. A changed/missing record invalidates admission until an explicit host restart/re-enrollment. Its authority is the host operator's exact build selection, not its own self-signature or untrusted file permissions. A host owner capable of replacing both trusted application/configuration and native code is outside this import boundary.

RV-T004 produces a **candidate** trust record from the actual clean-source build/test receipt in a separate output path; generating that candidate does not enroll it. After inspecting the source/recipe, affected test evidence and actual hashes, the host operator selects those exact bytes through the independent launcher option. Existing authorization to run the reviewed local reference may cover this selection; do not invent a second approval prompt for every run. A remote or browser-supplied candidate is never automatically promoted. This is explicit local trust, not cryptographic proof of how a binary was compiled.

Only clean committed source is admitted in v1: sourceRevision must be full40hex and dirtyDiffDigest null. Subsequent M0/M2 source changes require a new clean source commit, rebuilt outputs, repeated affected checks and independently selected successor trust record. Neither original70ca421 binary hashes nor a mutable branch name automatically admit successor artifacts. The original executed reference remains evidence, not a wildcard allowlist.

## Closed format

The root has exactly:

- `schemaVersion`: `xverse.rtl-host-trust/1.0`.
- `contractRef`: `urn:xverse:verification:m55-apb3-reference:v1`.
- `builds`: 1–4 unique entries, sorted by bundleManifestDigest.
- `renode`: one runtime closure declaration.

Each build entry has exactly `sourceRevision` (40 lowercase hex), `dirtyDiffDigest` (null), `bundleManifestDigest`, `buildReceiptDigest`, `referenceProvenanceDigest`, `firmwareDigest`, `modelDigest`, `rtlSourceDigest` (each sha256-prefixed64hex), `traceCapability` (`none` or `vcd`), `verificationReceiptDigest` (digest of retained exact test receipt), and `approvedToolIdentityDigest` (digest of the canonical sorted build-receipt tool list). At most4 versions may be explicitly enrolled; no implicit latest selection. The bundle's actual manifest bytes and every independently named digest must match one complete entry. Do not splice fields from different entries.

`renode` has exactly `version` (`1.17.0`), `archiveSha256` (`sha256:4ba7c68b59e2447f188ef4b4b112fcccd2802582c460beedceb63b84e5605a5f`), `closureDigest`, `files`, and `links`. `files` is a lexicographically sorted unique array of 1–4096 `{path,sizeBytes,sha256}` entries; sizeBytes is a nonnegative integer, one file <=256MiB, aggregate<=1GiB. Regular-file paths are relative POSIX names, no traversal, symlink components, devices or hard-link aliases; the one separately declared archive link is handled below. `links` is exactly one declaration `{path:"plugins/SystemCModule/lib/socket-cpp",target:"../../IntegrationLibrary/libs/socket-cpp"}`, matching the inspected official archive. Verify that exact link text and confined resolved target; do not follow it while enumerating regular files. The target subtree is separately covered by regular-file hashes. No additional link, external resolution, device or alias is admitted. `closureDigest` is SHA256 over canonical JSON of `{files,links}`. Include every regular file extracted from the selected official portable archive: apphost, managed assemblies, native runtime, config/platform scripts and plugin/IntegrationLibrary files, not only `renode`. The supplied runtime root must contain exactly those regular files and the declared archive link; mutable caches/logs/build output live elsewhere. Reject unexpected/missing/changed files.

This larger closure is verified by provider installation code with bounded chunked reads and aggregate byte bounds. The SDK's FixedProcessInstallation has a128-file limit; do not cram a4096-entry portable runtime into it. Pin the direct apphost and fixed generated script/config files through that public object, while the trusted provider independently verifies the complete frozen runtime closure during admission and again before launch. Retain both identities. No runtime bytes are downloaded at start. Host runtime files are administrator-owned immutable deployment inputs during a run; a hostile host owner is not modeled as a sandboxed adversary.

For canonicalization, use the selected public canonical JSON function/semantics already used by Maestro (sorted keys, compact UTF8, finite values); reject duplicate keys, unknown fields, unsupported version, booleans for integers and invalid digest grammar. No absolute paths or credentials appear in the portable trust format; launcher path bindings remain private.

## Admission algorithm and finite checks

1. Freeze/validate independent trust bytes and direct runtime root as above.
2. Open the requested bundle manifest and compare its original-byte digest with one admitted build; require matching contract/source/receipt/tool/artifact identities.
3. Validate every fixed member against the bundle manifest and independent build entry; copy from no-follow descriptors with hash/size checks to a fresh private staging directory. A forged manifest with matching internal hashes but no trusted manifest digest fails before native loading.
4. Enforce the requested trace mode against the admitted build capability. A trace-off M0 library cannot be used for M2 by changing a profile field.
5. Derive stable provider installationDigest from the enrolled templates/tool/artifact/runtime/trust identities; keep per-run generated command/cwd/nonce as a separate launchDigest, never as a replacement preflight identity; invalidate preflight on any mutation. Do not make host paths public.

Acceptance RV-AC04/05 includes: self-consistent forged ELF/model bundle; copying a trusted record inside the bundle without the independent launcher binding; changed trust bytes after preflight; dirty successor; changed Renode runtime DLL with unchanged apphost; M2 profile with M0 model; and an explicitly admitted clean successor. Test refusal by observing no native acquisition, not only an error string. This is planned verification, not proof that those tests have run.

Author source check of the already downloaded official archive found1906 regular files totaling187362784bytes, maximum file25998080bytes, about274KiB of compact file manifest, plus the single declared internal link. These measurements guide the bounds; the future trust record must calculate actual hashes, not reuse the approximate inventory as verification.
