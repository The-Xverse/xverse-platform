# Stable provider installation identity — v1 planned contract

Status: **PLANNED / NOT_RUN.** Introduced as an author repair after review cycle 1; the exact current review disposition is recorded in `../egm/review-status.md`. Owners: STV-T002/003, within the already planned provider installation/enrollment/preparation files and native launcher. This document defines the one stable `installationDigest` used by the provider descriptor, enrollment set, preflight and frozen run. It introduces no endpoint, SDK method, persistent identity file, host credential or new production path.

## 1. Source-grounded scope

The inspected Studio baseline `00569aaef5bf5a52de5199cd6ffa947656af7989` already provides these mechanisms:

- `services/studio-api/src/xverse_studio/host/launcher.py` acquires `prepare_root` and `own_root` before `_owned_main` enrolls providers and before `create_app` exposes preflight. `host/ownership.py` and `security/managed_io.py` retain an `AnchoredDirectory(path, descriptor)`; Linux identity checks use `fstat` device/inode and no-follow acquisition. The planned launcher passes these already acquired private facts to RTL enrollment while preserving that lifetime. This is internal argument wiring, not a new SDK API.
- `providers/autoverse/platform_installation.py:native_identity/current_identity` hashes actual provider/SDK source bytes, runtime-root and host bindings; its host ID derives from an installation root. This is precedent for a local installation binding, not globally unique hardware identification.
- `storage/core.py:canonical/digest` supplies compact, sorted-key UTF-8 JSON and SHA-256. The definition below fixes its applicable value domain and exact inputs.
- `runs/service.py:_dispatch` creates a fresh `owner.key` only after run dispatch. `api/app.py` creates bootstrap/session tokens with fresh randomness. Neither is a persistent preflight host secret. **No key or HMAC participates in this identity.** Do not read a previous run's key or create a new host-key file.

The scope is the explicitly bound **Linux/x86_64 local installation**, including its acquired Studio data directory. It survives a backend process restart when all specified inputs remain identical. It is not a machine certificate, an authentication token, a sandbox or evidence that a binary was compiled safely. Another machine whose filesystem/path/byte facts are cloned may have the same digest; cross-host unique attestation is outside v1. Existing authentication, private directory ownership, independent trust selection and current byte checks remain necessary.

## 2. Canonical bytes and common types

Let `C(value)` be exactly `json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False).encode("utf-8")`, with **no BOM or trailing newline**. All object keys are ASCII and are sorted lexicographically at every depth. Reject duplicate input keys, unknown keys, unsupported versions, invalid Unicode/unpaired surrogates and out-of-domain values before hashing. Arrays retain their specified order; do not sort arbitrary arrays or normalize string contents. This contract uses strings, arrays, closed objects, nonnegative integers and the explicitly permitted `null`; it uses no floating point numbers or implicit coercion. Booleans are not integers.

`H(bytes)` is `"sha256:" + lowercase_hex(SHA256(bytes))`. `J(value)` is `H(C(value))`. `Digest` is exactly `sha256:` plus 64 lowercase hexadecimal characters. `Decimal` is a string matching `0|[1-9][0-9]{0,19}`; native device/inode/UID values must fit that range. `Revision` is 40 lowercase hexadecimal characters. `FilePin` is exactly `{path, sizeBytes, sha256}`: `path` is a relative POSIX source/member name without absolute prefixes, empty/`.`/`..` components, backslashes, NULs or links; `sizeBytes` is an integer; `sha256` is `H` of the original regular file bytes. Every list of pins is unique and lexicographically sorted by `path`, before `C` is applied. Maximum 240 UTF-8 bytes per pin path. No implicit git index, file mtime or filename-only identity is permitted.

Each derived identity below has its own literal `schemaVersion` inside the preimage. **That literal is the domain separator**; there is no additional prefix, NUL separator or digest-of-digest encoding step. Digest values are hashed as their complete 71-character strings when included in another JSON object. No preimage contains its own resulting digest.

## 3. Private host binding

`hostBindingDigest = J(hostBinding)`. `hostBinding` is a closed object with exactly:

| Key | Exact type and source |
| --- | --- |
| `schemaVersion` | Literal `xverse.rtl-host-binding/1.0`. |
| `os` | Literal `Linux`, after the existing actual-host compatibility check. |
| `architecture` | Literal `x86_64`, after the actual-host check. |
| `dataDirectory` | Exactly `{path, device, inode, ownerUid}`. `path` is the absolute POSIX path associated with the already owned native data-root anchor; the other values are `Decimal` strings from `os.fstat(anchor.descriptor).st_dev`, `.st_ino`, `.st_uid`. `inode` must not be `"0"`; owner UID must equal the launcher's effective UID. |
| `bundleRoot` | Absolute POSIX string for the explicitly selected `--rtl-reference-bundle`. |
| `renodeRoot` | Absolute POSIX string for the explicitly selected `--renode-root`. |
| `trustRecord` | Absolute POSIX string for the explicitly selected `--rtl-trust-record`. |

These four path strings are **private**, each 1–4096 UTF-8 bytes. Use the launcher's lexical absolute path with redundant separators and `.` removed; reject `..`, NULs and every symlink component through the existing no-follow acquisition. Do not silently resolve an alias to make it admissible. The runtime contract's stricter safe generated-token path grammar still applies. The directory's held descriptor and its named path must still identify the same acquired directory when checking admission. Exclude `st_nlink`, mtime, ctime, current size and mode from the hash: ordinary run-directory creation must not change identity. Check required ownership/permissions separately; unsafe changes refuse even when no hashed field changed.

Only the resulting digest may leave the private enrollment state. Do not publish/log the preimage, raw paths, UID, device/inode, or a supposed secret. A hash of predictable paths is **not a confidentiality guarantee**. No machine ID, hostname, MAC address, random boot ID, PID, timestamp, session/bootstrap token, per-run owner key, run directory, evidence directory, working directory or generated script enters this object. Binding the anchored data root follows the existing host-ownership boundary without claiming a persistent cryptographic host identity.

## 4. Provider implementation bytes

The descriptor's `implementationDigest` for `renode.verilator` is `J(implementation)`, with exactly:

| Key | Exact type and source |
| --- | --- |
| `schemaVersion` | Literal `xverse.rtl-provider-implementation/1.0`. |
| `providerId` | Literal `renode.verilator`. |
| `providerVersion` | The actual provider descriptor's version string, 1–64 ASCII characters matching `[A-Za-z0-9][A-Za-z0-9._+-]*`. |
| `platformRevision` | The installed SDK's full `Revision`, matching Studio's pinned `PLATFORM_REVISION` and installed distribution metadata as in existing native enrollment. It is the actual implementation revision, not the standalone reference-build revision. |
| `files` | The exact sorted `FilePin` collection below, 1–1024 entries, each at most 4MiB and aggregate at most 64MiB. |

Collect **all** actual regular `.py` and `.json` files recursively under each of the installed package roots `xverse_studio`, `xverse` and `xverse_xdl`. Prefix each relative name with, respectively, `studio/`, `platform-xverse/`, or `platform-xdl/`; these labels identify roles and do not expose installation paths. Exclude only `__pycache__` directories and files whose final suffix is neither `.py` nor `.json`. Include package `__init__.py` files, schemas, the actual RTL provider modules and shared backend modules. Bytecode-only distributions, missing package roots, symlinked members, unexpected nonregular selected members, duplicate names or bounds violations make this provider unavailable. Hash the installed source files, not a source checkout selected by the project or values copied from a manifest. The public SDK supplies no generic code-hash API; provider-owned bounded enumeration uses the already installed package/module locations and native safe readers.

This deliberately conservative backend code identity means a change to another backend Python/JSON module can also invalidate RTL preflight. It does not claim to hash the OS, CPython, arbitrary third-party libraries, frontend bundle or every dynamically loaded dependency. Native simulation execution bytes are separately pinned by the Renode closure and selected native-model build. The provider cannot use a version label or Git SHA as a substitute for these actual source hashes. A source file added/removed within the selected collection changes the digest even if the version string is unchanged.

## 5. Stable installation preimage

After **all** independent trust/runtime/bundle verification succeeds, compute `installationDigest = J(installation)`. The entire preimage is closed, at most 16KiB canonical UTF-8, with exactly:

| Key | Exact type and source |
| --- | --- |
| `schemaVersion` | Literal `xverse.rtl-provider-installation/1.0`. |
| `providerId` | Literal `renode.verilator`. |
| `contractRef` | Literal `urn:xverse:verification:m55-apb3-reference:v1`. |
| `implementationDigest` | The actual digest from section 4; equal to the surrounding provider descriptor. |
| `hostBindingDigest` | The actual private host digest from section 3. |
| `trustRecordBytesDigest` | `H` of the **original bytes** of the independently selected trust file, including its whitespace/newlines. It is not `J(parsedTrust)`. |
| `selectedBuild` | The **complete, unchanged closed trust build-entry object** defined in `trust-record.md`, selected by this actual bound bundle's manifest hash. Exactly one object in v1, not an array of unbound allowlist entries or public descriptor fields. |
| `runtime` | Exactly `{version, archiveSha256, closureDigest}` from the admitted `renode` trust entry, with version `1.17.0`, its exact fixed archive digest and actual verified closure digest. The latter is `J({files,links})` under `trust-record.md`; all actual runtime files and the one exact declared link must match before using it. |
| `fixedTemplates` | Exactly four sorted `FilePin` entries, for `capture.py.in`, `platform-no-irq.repl`, `platform.repl`, and `run.resc.in`. The sizes and hashes come from the actual verified original bundle member bytes and must equal the corresponding bundle-manifest entries. Each is at most 1MiB. |

`selectedBuild` binds source revision, clean-state null, bundle manifest, original outer build receipt, source provenance, firmware ELF, native model, RTL source closure, trace capability, embedded qualification receipt and complete approved build-tool identity. Its `approvedToolIdentityDigest` must equal `J` of the admitted sorted build-receipt `tools` array, with that array's exact closed fields and ordering defined by the build-receipt contract. No compiler executable needs to remain installed merely to run an already admitted bundle. Changing an installed compiler that is not used by this enrolled execution does not change this digest; a rebuilt/requalified bundle with different approved tool identity does.

The `selectedBuild.rtlSourceDigest` leaf is specifically the canonical one-member path/hash composite in [rtl-source-identity.md](rtl-source-identity.md), already checked against the admitted receipt and source provenance before this installation hash is computed. It is neither a raw source-file hash nor a model hash. The complete selected-build object and original trust bytes retain it unchanged; changing it requires recalculating the downstream identities after independent admission, not rewriting a historical installation.

The explicit template pins are redundant with the trusted manifest by design: they identify which **fixed source templates** feed preparation. Per-run substitutions and generated file hashes are excluded. The remaining four bundle members are bound through the manifest and complete selected build; do not add the mutable staging location to the preimage.

The **whole original trust-file digest** is intentional. Adding, removing, reordering or changing even an **unbound** build entry changes this identity after explicit re-enrollment, although that build still does not enter `selectedBuild` or `enrolledBuilds`. A formatting-only rewrite does too. Rewriting trust bytes during a backend lifetime first invalidates admission; do not silently refresh the digest and preserve an old preflight. The current singular launcher bundle binding remains singular. Future simultaneous multi-bundle enrollment needs an explicit contract revision rather than substituting an arbitrary build list into this v1 preimage.

No `enrollmentSetDigest`, public capability digest, run/snapshot ID, plan digest, profile/case/trace selection, reserved permit, timestamp, nonce, generated script, generated environment, per-run command/cwd/path, dynamic SDK `FixedProcessInstallation.installation_digest` or key participates. Their own validation/identities remain separate. The dynamic SDK identity is retained only as the run's `launchDigest`. There is no circular dependency on the enrollment projection: derive installation first, then the enrollment-set digest defined in `enrollment-authoring.md`.

## 6. Lifecycle and exact mutation expectations

Freeze the verified private inputs at native startup. Descriptor/preflight use their derived stable identity only while current admission checks succeed. Before start, recheck current source bytes, anchored host/path bindings, original trust bytes, bundle members and entire runtime closure; compare to the frozen identity and the identity captured by preflight. A mismatch/refusal uses existing `RTL_INSTALLATION_CHANGED`/applicable admission codes, invalidates preflight and acquires no native child. Latch an observed enrollment mutation as unavailable until explicit host restart/re-enrollment; restoring old bytes cannot silently revive an earlier preflight. Do not reissue a successful preflight by recomputing around a changed input. The original trust authority remains selected until explicit host restart/re-enrollment.

| Mutation | Identity and required result |
| --- | --- |
| Restart backend at the same path, directory object, source bytes, bundle/runtime and exact trust bytes | Same digest. Fresh backend admission remains required; historical ownership/permits do not revive. |
| New run ID, nonce, owner key, script path/cwd, generated environment or launch digest | Same stable digest. The fresh run retains its separate launch/script identities. |
| Change login/bootstrap/session token or TLS/authentication key outside these inputs | Same digest. Authentication policy is independent. There is no host-key rotation operation for this v1 identity. |
| Move/rename the Studio data root or bind a different bundle/runtime/trust-file path, even with identical bytes | Different `hostBindingDigest`, hence different installation identity. Re-enroll and preflight again. |
| Replace/restore the data directory at the same name with a different device/inode/owner UID | Different identity. A reboot/remount that changes the device value also changes identity; v1 promises backend-restart stability, not filesystem-independent permanence. |
| Add ordinary run/evidence children to the same owned data directory | Same identity; child contents, root size, nlink and timestamps are excluded. |
| Change bound ELF/model/template/receipt/provenance/runtime byte without successor trust | Refuse admission. Do not publish a new valid identity for untrusted bytes. |
| Select an independently admitted rebuilt successor, tool identity or trace-capability upgrade | New complete selected build and trust bytes produce a different identity. |
| Change only an unbound trust entry or trust JSON formatting | Current admission fails; after explicit re-enrollment, different trust-byte digest and installation identity. Actual inventory still contains only the bound build. |
| Change backend/provider/SDK selected source bytes or add/remove a selected source file | Different implementation digest; current preflight is stale. |
| Choose another permitted case, IRQ connection or trace request with the same installed build | Same stable identity; profile/configuration and capability checks still independently apply. |
| Unsafe path/permission/ownership state, missing file, symlink substitution or content mismatch | Refuse regardless of whether a hash value could be computed. A digest is not authority. |

Do not export the private host/implementation preimages through receipts or the descriptor. Public evidence retains the final identities and permitted portable artifact/tool provenance only. A digest collision or identical clone is not proof of original process ownership; existing owner/lease/cleanup rules remain authoritative.

## 7. Derivation fixture and future verification

`installation-identity-examples.json` contains a **synthetic arithmetic fixture**, all supplied leaf bytes/objects, exact intermediate digests, final canonical bytes and mutation expectations. It does not represent an official archive, a qualified build, actual installed files, successful admission or a native run. Its placeholder build digests cannot be used as a trust record. Canonical hash consistency can be checked without loading Renode, firmware, an SDK service or Studio.

The future allowlisted admission/preparation tests must verify the table, exact preimage/unknown-field rejection, canonical ordering, full original trust-byte binding, absent/mismatched sources, and unchanged identity across two differently parameterized run preparations. Observe zero acquisition on changed/untrusted inputs. These remain planned acceptance contributions to existing RV-AC04/05 and STV-T002/003; this author repair executes no application or native tests and does not close the EGM review gate.
