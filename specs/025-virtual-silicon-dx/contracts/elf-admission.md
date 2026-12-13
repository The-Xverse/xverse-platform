# Contract — developer ELF staging and admission

Status: PLANNED. Requirements: DX-FR-003, DX-FR-010, DX-FR-011, DX-FR-014. Tasks: DX-T004 (backend `SDX/provider/firmware.py`, routes in `SDX/api.py`), DX-T005 (CLI side in `SDX/cli/workspace.py`). Acceptance: DX-AC03, DX-AC12, DX-AC13, DX-AC16c.

## 1. Principals and trust

- **Developer (same local user)** builds the ELF with their own toolchain and runs `xverse-dx`. The CLI's workspace checks are convenience, not security.
- **Backend** is the only component that decides admission. It trusts nothing in the HTTP body except as a claim to be checked against bytes it reads itself.
- **Operator** bounds admission through the dev policy (`firmware.*`, `allowedHdks`).

No ELF is ever executed by the backend; admission only parses bytes. No HTTP body contains a host path or ELF bytes.

## 2. Staging protocol

### 2.1 CLI side (`SDX/cli/workspace.py::stage_elf`)
1. Resolve `--elf` (default `config.json.elfPath` relative to the workspace) with `os.path.realpath`; refuse unless it is inside the workspace real path (`DX_ELF_OUTSIDE_WORKSPACE`, exit 2) and is a regular file (`DX_ELF_NOT_REGULAR`, exit 2).
2. Read it fully (≤ 16 MiB + 1, else `DX_ELF_TOO_LARGE`, exit 3), compute SHA-256 `<hex>`.
3. Inbox `<data-root>/dx/inbox/` (created by dev enrollment, `hdk.md` §7 check 12; the CLI never creates it) must be a real directory owned by euid with mode 0700 (`DX_INBOX_UNSAFE`, exit 4). Write `<hex>.elf.tmp-<16 random hex>` with `os.open(O_WRONLY|O_CREAT|O_EXCL|O_NOFOLLOW|O_CLOEXEC, 0o600)`, write all bytes, `fsync`, then `os.rename` to `<hex>.elf`; if `<hex>.elf` already exists, remove the temporary file and continue (same name ⇒ claimed same bytes; the backend re-checks).
4. Call the admission route (§2.2). On any non-2xx answer **and on any transport failure or timeout** the CLI unlinks `<hex>.elf` if it still exists and its `(st_dev, st_ino)` equals the file it renamed (a later successful admission of the same digest will have unlinked it already; a file written by another invocation has a different inode and is left alone).
5. Source facts (optional, a claim only): if the workspace is a Git work tree, `commit` = `git rev-parse HEAD` and `dirty` = whether `git status --porcelain` is non-empty, `dirtyDiffDigest` = `sha256:` of `git diff --binary HEAD` bytes (≤ 16 MiB, else null). Otherwise all three are `null`. `git` is executed with a fixed argv and `GIT_OPTIONAL_LOCKS=0`; failure gives `null`s.

### 2.2 Route `POST /api/v1/dx/firmware-admissions`
Headers: existing session cookie, CSRF, exact Origin, `Idempotency-Key` (1–128 chars, required; `Store.idempotent` scope `local-operator:POST /dx/firmware-admissions`).
Body (closed Pydantic model, extra forbidden):
```json
{"sha256": "sha256:<64 hex>", "sizeBytes": 31400, "hdkId": "m55-apb3-reference-hdk", "hdkVersion": "1.0.0",
 "source": {"commit": "<40 hex>|null", "dirty": true, "dirtyDiffDigest": "sha256:<64 hex>|null"}}
```
Processing order (first failure wins; no partial state is left except as stated):

| Step | Check | Refusal |
| --- | --- | --- |
| A1 | Dev provider enrolled and available | 409 `DX_UNAVAILABLE` |
| A2 | `{hdkId, hdkVersion}` equals the enrolled HDK and is in `policy.allowedHdks` | 422 `DX_HDK_NOT_ALLOWED` |
| A3 | `1 ≤ sizeBytes ≤ policy.firmware.maxElfBytes` | 413 `DX_FIRMWARE_TOO_LARGE` |
| A4 | Inbox holds ≤ 8 regular files | 409 `DX_INBOX_FULL` |
| A5 | Open `<hex>.elf` from the inbox directory descriptor with `O_RDONLY|O_NOFOLLOW|O_CLOEXEC|O_NONBLOCK`; `fstat`: `S_ISREG`, `st_uid == geteuid()`, `st_mode & 0o077 == 0`, `st_nlink == 1`, `st_size == sizeBytes` | 409 `DX_INBOX_UNSAFE` (`details.reason` ∈ `MISSING`,`LINK`,`NOT_REGULAR`,`OWNER`,`MODE`,`LINK_COUNT`,`SIZE`) |
| A6 | Read `sizeBytes` bytes, then one more read must return 0 bytes; SHA-256 equals `sha256` | 409 `DX_FIRMWARE_DIGEST_MISMATCH` |
| A7 | ELF rules R1–R14 (§3) on the bytes read in A6 | 422 `DX_ELF_REJECTED`, `details.rule` = rule ID |
| A8 | Store capacity: existing entries < `maxAdmittedFirmware` and total + size ≤ `maxStoreBytes`, unless the digest already exists | 409 `DX_FIRMWARE_STORE_FULL` |
| A9 | Store: `<data-root>/dx/firmware/<hex>/` created with mode 0700 exclusively; `firmware.elf` written exclusively with mode 0400 from the A6 bytes, fsynced. If the directory exists, read the existing file (no-follow, ≤ size) and require equal SHA-256, else 409 `DX_FIRMWARE_STORE_CORRUPT` | as stated |
| A10 | `fstat` the still-open inbox descriptor and `lstat` the name: if `(st_dev, st_ino)` match, unlink the name; otherwise leave it (never delete a file it did not read) | — |
| A11 | inside the route's `Store.idempotent(principal, route, key, payload, fn)` transaction: `store.get("dxFirmwareAdmission", id, db)`; if absent `store.put("dxFirmwareAdmission", "fwa-<first 32 hex>", record, db)` — always with the transaction's `db` (a nested `store.tx()` would deadlock) | — |

Response 201 (new) or 200 (digest already admitted; the existing record is returned unchanged, `source` of the new request is ignored and not merged):
```json
{"schemaVersion": "xverse.dx-firmware-admission/1.0", "admissionId": "fwa-<32 hex>",
 "firmwareUri": "urn:xverse:dev-firmware:sha256:<hex>", "firmwareSha256": "sha256:<hex>", "sizeBytes": 31400,
 "hdk": {"hdkId": "...", "version": "1.0.0", "manifestDigest": "sha256:..."}, "policyDigest": "sha256:...",
 "elf": {"entry": 93, "eFlags": 83886592, "floatAbi": "soft", "loads": [{"paddr": 0, "vaddr": 0, "filesz": 632, "memsz": 632, "flags": "RX"}],
         "initialSp": 536936448, "resetVector": 93, "attributes": {"cpuName": "cortex-m55", "cpuArch": 21, "profile": "M"}},
 "source": {"commit": null, "dirty": null, "dirtyDiffDigest": null}, "admittedAt": "2026-11-28T10:00:00.000Z"}
```
`GET /api/v1/dx/firmware-admissions/{admissionId}` returns the same record plus `"current": {"integrity": "valid"|"invalid"|"missing"}` (store copy re-hashed on each GET; ≤ 16 MiB read).

### 2.3 TOCTOU argument
The inbox name is opened once (A5) and only that descriptor is read (A6). Every later consumer reads the store copy: `fw-prepare` re-hashes it while copying into run staging; `FixedProcessInstallation.verify()` re-hashes the staged copy immediately before `Popen`. A writer racing the inbox can only cause A5/A6 refusals; it cannot change admitted or launched bytes. The store directory is 0700 and the file 0400; the same user could still `chmod` and edit it, which the two later re-hashes detect (`RTL_DEV_SOURCE_CHANGED`).

## 3. ELF rules (closed; all must hold)

Constants from the reference contract: ROM = `[0x00000000, 0x00010000)`; RAM_USER = `[0x20000010, 0x20010000)`; MAILBOX = `[0x20000000, 0x20000010)`; everything else (including the IP aperture `0x40000000–0x400000ff` and the System Control Space at `0xE0000000`) is forbidden for loads. The parser is new code in `firmware.py` (the formal `installation.parse_elf` drops `p_paddr`/`p_flags`); `installation.arm_attributes(data, installation.parse_elf(data, "DX_ELF"))` is reused for build attributes.

| Rule | Check |
| --- | --- |
| R1 | `len ≥ 52`; `e_ident[0:4] == b"\x7fELF"`, `EI_CLASS == 1` (ELF32), `EI_DATA == 1` (little-endian), `EI_VERSION == 1`. |
| R2 | `e_type == 2` (ET_EXEC), `e_machine == 40` (EM_ARM), `e_version == 1`, `e_ehsize == 52`. |
| R3 | `(e_flags & 0xFF000000) == 0x05000000` (EABI v5). Record `floatAbi` = `soft` if `e_flags & 0x200`, `hard` if `e_flags & 0x400`, else `unspecified` (recorded, not gating). |
| R4 | `e_phentsize == 32`, `1 ≤ e_phnum ≤ 16`, program header table inside the file; `e_shnum ≤ 256`, `e_shentsize == 40` when `e_shnum > 0`, section table inside the file. |
| R5 | Every `p_type` ∈ {0 PT_NULL, 1 PT_LOAD, 4 PT_NOTE, 6 PT_PHDR, 0x70000001 PT_ARM_EXIDX, 0x6474e551 PT_GNU_STACK}. In particular no PT_DYNAMIC (2), PT_INTERP (3), PT_TLS (7). |
| R6 | For each PT_LOAD: `p_offset + p_filesz ≤ len`, `p_filesz ≤ p_memsz`, all values < 2³², and `p_paddr + p_filesz ≤ 2³²`, `p_vaddr + p_memsz ≤ 2³²`. At least one PT_LOAD has `p_filesz > 0`. |
| R7 | Load ranges: for each PT_LOAD with `p_filesz > 0`, `[p_paddr, p_paddr+p_filesz)` ⊆ ROM or ⊆ RAM_USER; for each PT_LOAD with `p_memsz > 0`, `[p_vaddr, p_vaddr+p_memsz)` ⊆ ROM or ⊆ RAM_USER. |
| R8 | No two physical load ranges (R7, filesz) overlap; no two virtual ranges (memsz) overlap. |
| R9 | No load range (physical or virtual) intersects MAILBOX (covered by R7, reported separately as rule R9 for diagnostics when the intersection is with MAILBOX). |
| R10 | Every PT_LOAD with `PF_X` has both ranges ⊆ ROM. |
| R11 | Vector words read from the physical image (the PT_LOAD whose physical range contains `[0x0,0x8)`): `initialSp` (word 0) satisfies `0x20000010 < initialSp ≤ 0x20010000` and `initialSp % 8 == 0`. |
| R12 | `resetVector` (word 1) is odd, and `resetVector & ~1` lies inside the physical range of a PT_LOAD with `PF_X` and `p_filesz > 0`. |
| R13 | `(e_entry & ~1) == (resetVector & ~1)`. |
| R14 | Exactly one `SHT_ARM_ATTRIBUTES` section, ≤ 64 KiB, and file-scope attributes `Tag_CPU_name` (5) equals `cortex-m55` case-insensitively, `Tag_CPU_arch` (6) == 21 (v8.1-M.main), `Tag_CPU_arch_profile` (7) == `'M'`. Vector words 2–16 present in the image (addresses `0x08`–`0x43`) are each `0` or odd with `& ~1` inside an executable ROM load range. |

Rejected by design (limitation): executable code in RAM — R10 refuses any `PF_X` segment outside ROM, so `.ramfunc`-style RAM execution is unsupported in 025. Not checked (stated as limitation): instruction validity, use of FPU/MVE/TrustZone, stack sufficiency, debug-info correctness. Renode `LoadELF` is assumed to load `p_filesz` bytes at `p_paddr` (parameter `useVirtualAddress` exists in the pinned `Infrastructure.dll`; default inferred false); because R7–R10 hold for both address kinds, either loader behavior stays inside admitted memory. NS-16 (DX-T006, closes E-20) runs the LMA≠VMA `.data` probe ELF natively.

## 4. Test cases (DX-T004 `tests/contract/test_dx_elf_admission.py`; fixtures derived at test time from the M0 reference ELF and the DX-T003 sample build)

| Case | Input | Expected |
| --- | --- | --- |
| E-01 | Qualified reference `firmware.elf`. Historical SHA-256 `0945be9e…43ef`. Apply the [public E-38 firmware verification](../egm/amendments/public-e38-reference-firmware.md) to source-built public fixtures. | 201; `elf.entry == 93`, one load `{paddr:0,vaddr:0,filesz:632,memsz:632,flags:"RX"}`, `initialSp == 0x20010000`, `resetVector == 0x5d`, `floatAbi == "soft"` |
| E-02 | Same bytes again, new Idempotency-Key | 200, identical record, store unchanged |
| E-03 | Sample variant 1 and variant 2 builds | Two 201s, different `firmwareSha256` |
| E-04 | Byte 4 set to 2 (ELF64) | 422 `R1` |
| E-05 | `e_machine` = 62 | 422 `R2` |
| E-06 | `e_flags` EABI = 4 | 422 `R3` |
| E-07 | PT_LOAD paddr moved to `0x40000000` | 422 `R7` |
| E-08 | A PT_LOAD virtual range covering `0x20000000–0x20000003` | 422 `R9` |
| E-09 | Two overlapping ROM loads | 422 `R8` |
| E-10 | Reset vector made even | 422 `R12` |
| E-11 | Initial SP `0x20020000` | 422 `R11` |
| E-12 | `.ARM.attributes` CPU name `cortex-m4` | 422 `R14` |
| E-13 | Inbox file is a symlink to a valid ELF | 409 `DX_INBOX_UNSAFE` reason `LINK`; target untouched |
| E-14 | Inbox file mode 0644 | 409 `DX_INBOX_UNSAFE` reason `MODE` |
| E-15 | Declared sha differs from bytes (one byte flipped after naming) | 409 `DX_FIRMWARE_DIGEST_MISMATCH`; store unchanged |
| E-16 | `sizeBytes` = policy max + 1 | 413 `DX_FIRMWARE_TOO_LARGE` |
| E-17 | Ninth inbox file | 409 `DX_INBOX_FULL` |
| E-18 | Store copy modified after admission, then preflight | preflight blocked `RTL_DEV_FIRMWARE_UNKNOWN`; `GET …/firmware-admissions/{id}` `current.integrity == "invalid"` |
| E-19 | HTTP body with an extra field `path` | 422 `REQUEST_INVALID` |
| E-20 | LMA≠VMA `.data` sample (probe build) | 201 here; native run in NS-16 (DX-T006) |
| E-21 | inbox file absent at A5 | 409 `DX_INBOX_UNSAFE` reason `MISSING` |
| E-22 | inbox file owner differs from the euid (pytest `monkeypatch.setattr(firmware.os, "geteuid", lambda: os.geteuid() + 1)`; no product hook) | reason `OWNER` |
| E-23 | inbox file hard-linked twice | reason `LINK_COUNT` |
| E-24 | `sizeBytes` one less than the file | reason `SIZE` |

## 5. Firmware store and inbox maintenance (plan / apply)

Modelled on Studio's existing retention service (`retention/service.py`: plan with a state fingerprint and 300 s expiry, idempotent apply, tombstones), but separate from it because that service knows only Studio records and the Studio run/project directories (its apply removes the retired run's Studio directory with `shutil.rmtree`) and cannot be extended without editing the formal inventory (`design.md` D-DX17, D-DX20). Dev **run records** are retired with the existing service (`POST /api/v1/retention/plans {"runIds":[…]}` then apply): the run record and its Studio run directory (report, state, journal) are removed; the dev Argus sources and staging remnants under `<RR>` and the Maestro claim are kept (history projection then returns 404 for that run).

`POST /api/v1/dx/firmware-retention/plans` body (extra forbidden): `{"select": "unreferenced", "keepNewest": 0..64, "includeInbox": true|false}` or `{"select": "explicit", "admissionIds": [1..128 ids], "includeInbox": false}`. Response 201 `xverse.dx-firmware-retention-plan/1.0`: `{planId: "dxfrp-<uuid>", fingerprint: H(C(state)), expiresAt, removals: [{admissionId, sha256, sizeBytes}], protected: [{admissionId, reasons:[…]}], inboxRemovals: [{name, sizeBytes}], orphanStore: [{sha256}], counts:{eligible, protected, bytes}}` where `state` = sorted list of all `dxFirmwareAdmission` records + per-record references + inbox listing `(name, size, mtime_ns)`.
Protection reasons (an admission is never removed if any holds): `ACTIVE_RUN` (frozen snapshot of a run in an active state), `PENDING_SESSION` (the dev owner's current admission), `PROJECT_REFERENCE` (current Deployment or Scenario of any project names its digest), `KEEP_NEWEST` (among the `keepNewest` most recent `admittedAt`). Terminal runs do **not** protect bytes: their history keeps the digest; reruns are disabled for the dev lane. Inbox entries are removable when their name is not `<hex>.elf` of an admission in progress (held in memory by the route) and their `mtime` is more than 600 s old.
`POST /api/v1/dx/firmware-retention/plans/{planId}/apply` body `{"fingerprint"}` + Idempotency-Key (all record writes inside the `Store.idempotent` transaction pass its `db`; byte removals happen after the transaction commits): recompute the state; differing fingerprint or expired plan → 409 `DX_RETENTION_PLAN_STALE`; otherwise for each removal write tombstone `dxFirmwareTombstone:<admissionId>` `{admissionId, sha256, sizeBytes, planId, retiredAt}`, delete the admission record, then remove `<data-root>/dx/firmware/<hex>/firmware.elf` and its directory (no-follow); unlink selected inbox files by `(st_dev, st_ino)` captured at plan time. Response 202 `{planId, outcomes:[{admissionId|name, status: "removed"|"failed", reason}]}`. A failed byte removal after the record deletion leaves the tombstone with `bytesRemaining: true`; the next plan lists such directories in an additional `orphanStore: [{sha256}]` array and its apply removes them. `GET /api/v1/dx/firmware-retention/plans/{planId}` returns the stored plan. Re-admitting a retired digest creates a fresh record.

Tests (`tests/contract/test_dx_firmware_retention.py`; FR-01…FR-06 and FR-08 in DX-T004, FR-07 in DX-T006 because it needs a dev evidence source). FR-02 runs at DX-T004 with a test-only binding object registered for `renode.verilator.dev` in `installed_providers` of an in-process app (its `prepare_backend_task` returns a `BackendTask` that blocks on a `threading.Event` until the test releases it), so a dev run stays `running`; no product hook. FR-01 unreferenced selection with `keepNewest=1` over three admissions (one referenced by the project) removes exactly one; FR-02 an admission frozen in an active run is `protected` `ACTIVE_RUN`; FR-03 apply with a changed state → 409 `DX_RETENTION_PLAN_STALE`; FR-04 apply removes bytes and record, history `GET /api/v1/dx/runs/{runId}/session` of a terminal run that used it still shows the digest; FR-05 inbox leftover older than 600 s is removed, a fresh one is kept; FR-06 identical apply retry (same key) returns the same outcome; FR-07 the existing retention service retires a terminal dev run record; the dev projection then returns 404 and `<RR>/<runId>.dx.argus` still exists; FR-08 policy `maxAdmittedFirmware=3`: three distinct ELFs admitted; a fourth → 409 `DX_FIRMWARE_STORE_FULL`, store unchanged; plan with `keepNewest=0` (no project references) + apply; the fourth then → 201.
