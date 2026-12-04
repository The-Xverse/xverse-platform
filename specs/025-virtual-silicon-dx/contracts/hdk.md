# Contract — Virtual HDK release `xverse.virtual-hdk/1.0` and its trust record

Status: PLANNED. Schemas: [`hdk-manifest.schema.json`](hdk-manifest.schema.json), [`hdk-trust.schema.json`](hdk-trust.schema.json) (Studio copies in `SDX/schemas/`, byte-equal, SCH-01). Requirements: DX-FR-002, DX-FR-011, DX-FR-014. Tasks: DX-T003 (builder), DX-T004 (Studio enrollment).

## 1. Purpose and authority

An HDK is an immutable data release that developers run fresh firmware against: native RTL model, two platform descriptions, C header, provenance and notices. It contains no script, template or command. Two kinds of HDK content are nevertheless consumed by Renode and are therefore constrained: the model library `model/libVtop.so` is trusted native code (authorized by the operator trust record), and the two platform descriptions (`.repl`) are interpreted by Renode — they define the memory map, the IP aperture and the IRQ wiring. Studio enrolls them **only** if their bytes equal the reviewed reference descriptions whose digests are fixed in `SDX/reference_contract.py` together with Studio's memory-map, aperture and load-rule constants (`design.md` §7.4); any other description is refused (`DX_HDK_PLATFORM_UNREVIEWED`) until a reviewed 025 amendment changes the constants and digests together. Session scripts are Studio code (D-DX16). In 025 the HDK is built on the workstation by the host operator from the committed sources (authored by the hardware engineer) and the qualified M0 bundle (`design.md` §2.1). Authority comes only from the separate trust record selected with `--dx-hdk-trust`.

## 2. Directory layout (exact; nothing else may exist)

```text
<hdk-root>/
  hdk-manifest.json
  docs/LICENSE-NOTICES.md
  docs/README.md
  include/xverse_ref_ip.h
  model/libVtop.so
  platform/platform-no-irq.repl
  platform/platform.repl
  provenance/build-receipt.json
  provenance/reference-provenance.json
```

Nine files: eight roster files plus the manifest. Enrollment walks the tree with no-follow descriptors (reused `installation.read_member`) and refuses any symlink, device, FIFO, socket, extra or missing entry, or directory other than `docs`, `include`, `model`, `platform`, `provenance` (`DX_HDK_LAYOUT`).

## 3. Manifest fields (closed; `hdk-manifest.schema.json` is normative)

| Field | Value and exact source (builder) |
| --- | --- |
| `schemaVersion` | `"xverse.virtual-hdk/1.0"` |
| `hdkId` | `--hdk-id` (default `"m55-apb3-reference-hdk"`), grammar `^[a-z0-9][a-z0-9-]{0,62}$` |
| `version` | `--hdk-version` (SemVer) |
| `targetContractId` | `"urn:xverse:verification:m55-apb3-reference:v1"` |
| `platformRevision` | `git -C <root> rev-parse HEAD`, `<root> = Path(__file__).resolve().parents[4]`; the builder first checks that `<root>` equals the path printed by `git -C <root> rev-parse --show-toplevel` (`HDK_USAGE` otherwise) |
| `derivedFrom.bundleManifestDigest` | selected formal trust build `bundleManifestDigest`; builder checks `== H(<bundle>/bundle-manifest.json bytes)` |
| `derivedFrom.buildReceiptDigest` | selected build `buildReceiptDigest`; check `== H(<bundle>/build-receipt.json bytes)` |
| `derivedFrom.verificationReceiptDigest` | selected build `verificationReceiptDigest`; check `== H(C(build-receipt.verification))` |
| `derivedFrom.sourceRevision` | selected build `sourceRevision`; check `== build-receipt.sourceRevision` |
| `rtlSourceDigest` | selected build `rtlSourceDigest` (024 composite; not recomputed) |
| `integrationSourceDigest` | `build-receipt.integrationSourceDigest` |
| `toolchainIdentity.toolIdentityDigest` | `build-receipt.verification.inputs.toolIdentityDigest`; check `== H(C(build-receipt.tools)) == selected build approvedToolIdentityDigest` |
| `runtimeIdentity.renodeVersion` | formal trust `renode.version`, must be `"1.17.0"` |
| `runtimeIdentity.archiveSha256` | formal trust `renode.archiveSha256`; check `== "sha256:4ba7c68b59e2447f188ef4b4b112fcccd2802582c460beedceb63b84e5605a5f"` (builder constant equal to Studio `installation.RENODE_ARCHIVE_SHA256`; the archive itself is not measured) |
| `runtimeIdentity.closureDigest` | formal trust `renode.closureDigest`; check `== H(C(measured closure))` where the measured closure is §6.2 |
| `runtimeIdentity.apphostSha256` | `sha256` of the entry with `path == "renode"` in formal trust `renode.files`; check equal to the measured closure entry for `renode` |
| `modelAbi` | `{"os":"Linux","architecture":"x86_64","elfClass":64,"elfMachine":62,"elfType":3,"interpreter":null,"needed":<§6.3>,"searchPaths":[]}` |
| `files` | the eight roster entries of §4 in byte order of `path`, each `{role, path, sizeBytes, sha256}` |
| `limitations` | exactly `["Reference APB3 IP and memory map only; not a user SoC.", "Debug halt and MMIO semantics are qualified only by DX-AC09/DX-AC10 evidence.", "No SVD is shipped; peripheral views are intentionally unavailable."]` |
| `licenseNotices` | exactly the four sections of `docs/LICENSE-NOTICES.md` (§6.4) as `{component, license, noticePath:"docs/LICENSE-NOTICES.md"}`, in file order |

`hdkManifestDigest = H(C(manifest))`; `hdk-manifest.json` on disk must equal `C(manifest)` byte-for-byte (`DX_HDK_MANIFEST_NONCANONICAL`). Duplicate keys, unknown keys or versions, floats or booleans in integer fields are refused before hashing.

## 4. File roster (fixed for 1.0)

| Role | Path | Source in builder | Max bytes |
| --- | --- | --- | --- |
| `license-notices` | `docs/LICENSE-NOTICES.md` | `examples/rtl-cosim/virtual-hdk/m55-apb3/LICENSE-NOTICES.md` | 65 536 |
| `readme` | `docs/README.md` | `examples/rtl-cosim/virtual-hdk/m55-apb3/README.md` | 65 536 |
| `c-header` | `include/xverse_ref_ip.h` | `examples/rtl-cosim/virtual-hdk/m55-apb3/include/xverse_ref_ip.h` | 65 536 |
| `native-model` | `model/libVtop.so` | bundle `libVtop.so` | 16 777 216 |
| `platform-description-no-irq` | `platform/platform-no-irq.repl` | bundle `platform-no-irq.repl` | 65 536 |
| `platform-description` | `platform/platform.repl` | bundle `platform.repl` | 65 536 |
| `build-provenance` | `provenance/build-receipt.json` | bundle, intact | 1 048 576 |
| `source-provenance` | `provenance/reference-provenance.json` | bundle, intact | 65 536 |

Total ≤ 25 165 824 bytes.

## 5. Trust record `xverse.virtual-hdk-trust/1.0`
Operator-authored, outside the HDK. Fields per schema. The builder writes a candidate with `trustId = "<hdkId>-<version>"` (dots in the version kept) and `operatorNote = "Candidate written by build_hdk.py; review before use."`. Studio selects the single entry whose `manifestDigest` equals the measured digest; zero or more than one → `DX_HDK_UNTRUSTED`.

## 6. Builder `examples/rtl-cosim/virtual-hdk/m55-apb3/build_hdk.py`

### 6.1 Invocation and protocol

```text
python3 -I examples/rtl-cosim/virtual-hdk/m55-apb3/build_hdk.py \
  --bundle <dir> --formal-trust <file> --renode-root <dir> \
  [--hdk-id m55-apb3-reference-hdk] --hdk-version 1.0.0 --output <new-dir>
```

Success: exit 0, stdout exactly one line `{"hdkManifestDigest":"sha256:…","output":"<abs path>","trustCandidate":"<abs path>"}`. Refusal: exit 3, stdout empty, stderr exactly one line `<CODE>: <reason token>` with `<CODE>` from: `HDK_USAGE` (exit 2 instead of 3), `HDK_OUTPUT_EXISTS`, `HDK_BUNDLE_MISMATCH`, `HDK_BUNDLE_UNTRUSTED`, `HDK_TRUST_INVALID`, `HDK_RECEIPT_MISMATCH`, `HDK_RUNTIME_MISMATCH`, `HDK_MODEL_ABI`, `HDK_SOURCE_DIRTY`, `HDK_PLATFORM_UNREVIEWED`, `HDK_NOTICES_INVALID`, `HDK_LIMIT`, `HDK_IO`; nothing is written (the temporary sibling directory is removed). No network, build or execution of bundle content.

### 6.2 Steps (first failing step decides the code)
`HDK_IO` = an OS error while reading or writing in any step (reported at that step); `HDK_LIMIT` = an input above its cap (bundle members ≤ 24 MiB in total, each read file ≤ its role cap) in the step that reads it.
1. Refuse if `--output` or `<output>.trust-candidate.json` exists (`HDK_OUTPUT_EXISTS`).
2. Read `<bundle>/bundle-manifest.json`, verify each listed member's size and SHA-256 and that its top-level `buildReceiptDigest` equals `H(<bundle>/build-receipt.json bytes)` (`HDK_BUNDLE_MISMATCH`).
3. Parse `--formal-trust` with the 024 rules (closed `xverse.rtl-host-trust/1.0`; reimplemented in stdlib with the same key sets as Studio `enrollment.parse_trust`) (`HDK_TRUST_INVALID`); select exactly one build whose `bundleManifestDigest == H(bundle-manifest bytes)` (`HDK_BUNDLE_UNTRUSTED`).
4. Check every `derivedFrom`/`toolchainIdentity` equality of §3 and that the bundle's `libVtop.so` SHA-256 equals `build-receipt.artifacts.model.sha256` (`HDK_RECEIPT_MISMATCH`).
5. Runtime: walk `--renode-root` producing `{"files":[{path,sizeBytes,sha256} for every regular file, sorted by path], "links":[{path,target} for every symlink]}` with the same rules as Studio `installation.runtime_closure` (no-follow walk; `__pycache__` refused; the only admitted link is `plugins/SystemCModule/lib/socket-cpp → ../../IntegrationLibrary/libs/socket-cpp`); require `H(C(closure)) == trust renode.closureDigest`, the `renode` entry equal to the trust entry, and `archiveSha256` equal to the builder constant (`HDK_RUNTIME_MISMATCH`).
6. Source binding (erratum E-1, deviation DX-T003-D4, reviews X3-01…X3R4-03). Every `git` invocation runs with an isolated configuration: inherited `GIT_*` and `XDG_CONFIG_HOME` removed, `HOME` an empty temporary directory, `GIT_CONFIG_NOSYSTEM=1`, `GIT_CONFIG_GLOBAL=/dev/null`, `--no-replace-objects` and `-c core.useReplaceRefs=false`. (a) `git status --porcelain=v1 --untracked-files=all -- examples/rtl-cosim/virtual-hdk/m55-apb3` must print nothing; (b) `HEAD^{commit}` is resolved once and the raw commit, every tree down to and below the HDK source directory and every blob are read with `git cat-file --batch` and re-hashed by the builder (reasons `hdk-source-object-hash`, `hdk-source-object-missing`, `hdk-source-tree`, `hdk-source-unexpected-type`); (c) every tracked file of the directory, the builder included, read raw from the working tree, must equal its verified blob (`hdk-source-blob`), with no missing file (`hdk-source-missing`), no untracked non-ignored file (`hdk-source-untracked`), no link or other file type, at most 256 files, each ≤ 1 MiB and ≤ 8 MiB in total (`hdk-source-limit`); (d) any skip-worktree or assume-unchanged index flag in the directory refuses (`hdk-source-index-flags`). All refusals use `HDK_SOURCE_DIRTY` with the stated reason. The published roster sources are the verified blob bytes. Additional usage refusals: `HDK_USAGE builder-location` (builder not inside its repository at the expected relative path) and `HDK_USAGE path-encoding` (a path argument that is not valid UTF-8; nothing is written). The builder must be run with `python3 -I` (isolated mode) so that no file beside it is imported before these checks. Recorded residuals: the `git` binary is taken from `PATH`; a `.git` file may redirect to another repository (the published bytes then equal that repository's verified commit, which `platformRevision` names); files hidden by ignore rules, including untracked ignore files in the working tree, are not inspected (published bytes are unaffected); an operator deliberately subverting their own repository or toolchain beyond these checks is out of scope.
7. Platform descriptions: the bundle's `platform.repl`/`platform-no-irq.repl` SHA-256 must equal `build-receipt.templates[...].sha256` **and** the builder constants `sha256:0b8057bddd1778191e0760dd9bce8eef2f6673f9a760ff4bcc2d60e3f0bfbd10` / `sha256:cd07d01804212c6998a43751d9f6a0fa966198967da42e3968c67966ab73981e` (`HDK_PLATFORM_UNREVIEWED`).
8. Notices: parse the committed `LICENSE-NOTICES.md` with the §6.4 grammar (`HDK_NOTICES_INVALID`).
9. Model ABI (§6.3) (`HDK_MODEL_ABI`).
10. Copy the roster into a fresh sibling `<output>.tmp-<16 hex>` (files 0444, dirs 0555), write `hdk-manifest.json = C(manifest)`, fsync, `rename` to `--output`; write the trust candidate (§5) with `O_EXCL`.

### 6.3 Model ABI algorithm (stdlib)
Parse `libVtop.so` as ELF64 little-endian: require `e_type == 3`, `e_machine == 62`, no `PT_INTERP`; read the `PT_DYNAMIC` segment entries; map `DT_STRTAB` virtual address to file offset through the `PT_LOAD` that contains it; collect `DT_NEEDED` strings; require no `DT_RPATH`/`DT_RUNPATH`; require each name in {`libc.so.6`, `libm.so.6`, `libdl.so.2`, `libpthread.so.0`, `librt.so.1`, `libstdc++.so.6`, `libgcc_s.so.1`, `ld-linux-x86-64.so.2`}; `needed = sorted(set(names))`. Studio's comparison (enrollment check 6): `manifest.modelAbi == {"os":"Linux","architecture":"x86_64","elfClass":64,"elfMachine":62,"elfType":3,"interpreter":None,"needed":sorted(installation.check_model(model_bytes)["needed"]),"searchPaths":[]}`.

### 6.4 `LICENSE-NOTICES.md` grammar (parsed by the builder)
UTF-8, LF. Exactly four sections, in this order, each starting with a line `## <component>` followed immediately by a line `License: <SPDX expression>` (pattern of `hdk-manifest.schema.json` `license`), then free text:

| # | `<component>` (exact) | `License:` value | Source read at DX-T003 |
| --- | --- | --- | --- |
| 1 | `Renode IntegrationLibrary` | `MIT` | `$RENODE_ROOT/licenses/renode-license` |
| 2 | `renode-verilator-integration` | `MIT` | `$RVI_ROOT/LICENSE` |
| 3 | `Verilator runtime` | `LGPL-3.0-only OR Artistic-2.0` | expression: SPDX header of `share/verilator/include/verilated.h` in the pinned Verilator 5.032 installation; texts: the Verilator 5.032 source tree's `LICENSE` (LGPL-3.0, 7 652 bytes, SHA-256 `e3a994d82e644b03a792a930f574002658412f62407f5fee083f2555c5f23118`) followed by one line `----` and its `Artistic` (Artistic-2.0, 9 073 bytes, SHA-256 `4cabb00406b10ab960d3ebb5c14e5042cf54d2b970cc4047588aa28c703525fe`) |
| 4 | `X-Verse reference RTL and firmware` | `Apache-2.0` | platform `LICENSE` |

Any deviation → `HDK_NOTICES_INVALID` (step 8). The free text of each section is the full license text copied byte for byte from the named source file(s) (LF line endings), so the release is self-contained; the four texts total ≈ 30 KiB (Renode 1 424 B, renode-verilator-integration 1 089 B, Verilator 16 730 B incl. separator (erratum E-2), platform `LICENSE` 11 357 B), within the 64 KiB notices cap. The LGPL-3.0 text incorporates the GPL-3.0 by reference; the GPL-3.0 text is not in the Verilator 5.032 source tree and is not shipped (stated limitation in `docs/README.md`). T3-12 verifies every section's text against its sources (paths from `RENODE_ROOT`, `RVI_ROOT`, `VERILATOR_SRC`, the platform repository). If a source file does not state the expected license, DX-T003 stops and records the discrepancy (no guessing).

## 7. Enrollment checks in Studio (`hdk.py::enroll_hdk`), in order
`DEV/__init__.install_from_launcher(data_root, *, renode_root, hdk_root, hdk_trust, policy_path, launcher_instance_id, report=None)` (`renode_root` = the value of `--dx-renode-root`) runs, first failure wins: (a) policy load and validation (`dev-policy.schema.json` codes), (b) the checks below via `hdk.enroll_hdk(data_root, hdk_root, hdk_trust, policy, renode_root) -> HdkEnrollment`, (c) socket base selection (`debug-session.md` §5), (d) runtime-root creation (`runtime-roots.md` §2). `HdkEnrollment` = `identity: HdkIdentity`, `staged_directory`, `installation_digest`, `implementation_digest`, `installation_record()`, `verify_current()`.
1. Trust file regular, ≤ 1 MiB, strict JSON, schema-valid (`DX_HDK_TRUST_INVALID`); real path not inside the HDK root (`DX_HDK_TRUST_INSIDE_HDK`).
2. Layout (§2) and role caps (`DX_HDK_LAYOUT`, `DX_HDK_LIMIT`).
3. Manifest strict, canonical, schema-valid (`DX_HDK_MANIFEST_INVALID`, `DX_HDK_MANIFEST_NONCANONICAL`). The schema constrains the platform-description entries by path and digest *format* only; their reviewed values are check 8's rule.
4. Trust entry selection and equal `hdkId`/`version` (`DX_HDK_UNTRUSTED`).
5. Roster file sizes/digests equal the manifest (`DX_HDK_FILE_MISMATCH`); model digest equals trust `modelSha256` (`DX_HDK_MODEL_MISMATCH`).
6. Model ABI (§6.3) (`DX_HDK_ABI_MISMATCH`).
7. `runtime_closure(<--dx-renode-root>)` digest, `renode` entry and `RENODE_ARCHIVE_SHA256` equal trust runtime; `check_apphost` passes (`DX_HDK_RUNTIME_MISMATCH`).
8. `platform/platform.repl` and `platform/platform-no-irq.repl` SHA-256 equal `reference_contract.PLATFORM_DIGESTS` (`DX_HDK_PLATFORM_UNREVIEWED`).
9. Provenance binding: `H(provenance/build-receipt.json bytes) == manifest.derivedFrom.buildReceiptDigest`; `build-receipt.artifacts.model.sha256 ==` the model digest; `build-receipt.templates["platform.repl"|"platform-no-irq.repl"].sha256 ==` the two platform-description digests (`DX_HDK_PROVENANCE_MISMATCH`).
10. Policy `allowedHdks` contains `{hdkId, version, manifestDigest}` (`DX_HDK_NOT_ALLOWED`).
11. Copy roster + manifest into `<data-root>/provider-installations/renode.verilator.dev/<manifest hex>/` (exclusive; if it exists, re-verify). Staged files are re-hashed in `ip-prepare`/`cpu-prepare` of every session.
12. Create (or verify) `<data-root>/dx/` (0700), `dx/inbox/` (0700), `dx/firmware/` (0700): real directories owned by euid with mode 0700 (`DX_INBOX_UNSAFE` otherwise). The CLI never creates them; without an enrolled dev lane, admission refuses `DX_UNAVAILABLE`.

Any refusal → `UnavailableProvider("renode.verilator.dev", <code>)`; formal lane unaffected.
