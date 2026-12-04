# EGM DX cycle 1 round 2 — Implementation Readiness Goldfish report

Persona: `egm-implementation-readiness` (Mode: REVIEW). Standard: `implementation-readiness-standard.md` (Zero-Decision Rule).
Target: frozen `reviews/DX/cycle-1/round-2/target/` (platform 025 design, contracts, schemas, IDE templates, `implementation-files.json`, `tasks.md`, `acceptance.md`, `traceability.json`, `sources.md`; Studio 003 allocation). No `egm/` directory was read.
Scope: can DX-T003..DX-T011 be built exactly as written, with no design decision left to the implementer?

## Bindings checked against the read-only bases (no finding)

- **Allowlist.** `tasks.md` file lists match `implementation-files.json` for every task: 17 platform paths and 62 Studio paths. No task names a file outside the allowlist, except the cases recorded in findings I-03 and I-11.
- **Reused formal helpers (Studio `d2f11311`).** All exist in the stated modules: `installation.{InstallationError, read_file, read_member, parse_elf, arm_attributes, check_model, check_apphost, runtime_closure, implementation_files, bytes_digest, object_digest, canonical_bytes, strict_json, host_path, directory, RENODE_ARCHIVE_SHA256}`, `execution.{closed_child_environment(child_env, trace_mode, run_id, nonce), create_child_env_directory, verify_child_env_directory, render_template(template, values), ControlReader(run_root, secret), TerminalIntent, RunFailure(code, reason), DIRECT_OPTIONS}` and `evidence.studio_baseline`.
  - `render_template` uses `%%TOKEN%%`, the path grammar and the value grammar exactly as `debug-session.md` §6.1 states.
- **Studio integration points.** These match the plan:
  - `validate_installed_binding` takes a 5-argument `readiness`; `run_metadata` keys are merged into the run record.
  - `install_hardware_verification(app, runs)` is called at `api/app.py:859`.
  - `profiles/__init__.py` has the `sources`, `names`, `kind`, maturity and limitation expressions.
  - `xdl/__init__.py` has the `profile_schema_paths` construction and `PLATFORM_REVISION`.
  - `xdl/examples.py` registers `rtl_cosim.example()`.
  - The `boundary` middleware has the exemption at line 222 and exactly the quoted 401/403 messages.
  - `host/recovery.py` has `TRANSIENT`.
  - `scripts/generate_contracts.py` writes `packages/contracts/{openapi.json,api.ts}`.
  - `npm run test:e2e` exists, and Playwright specs spawn their own launcher.
- **Maestro SDK codes.** Every code in `debug-session.md` §10.5 exists. `MPX-RUNTIME-EXITED` and `MPX-RUNTIME-UNKNOWN` are built dynamically as `'MPX-RUNTIME-' + result.upper()`. `FixedProcessInstallation` and `InstallationFile` behave as stated (argv ≤ 64, executable must be pinned, `env=dict(environment)`).
- **HDK builder equalities on `m0-final` and its trust candidate.** All hold:
  - `bundleManifestDigest`, `buildReceiptDigest`, `verificationReceiptDigest = H(C(verification))` and `sourceRevision` match.
  - `H(C(tools)) == toolIdentityDigest == approvedToolIdentityDigest`.
  - The `renode` file entry is present, and `archiveSha256` equals the builder constant.
- **Reference ELF and model facts.**
  - Reference ELF: sha256 `0945be9e…43ef`, entry `0x5d`, one LOAD of `0x278` bytes. This matches E-01.
  - `libVtop.so` NEEDED is {libm.so.6, libc.so.6, ld-linux-x86-64.so.2}, so PH-12 (adding `librt.so.1`) is a genuine mismatch.
- **Cortex-Debug 1.12.1 `package.json`.** It accepts every attach property used in `launch.json.template`.
- **GDB 15.2.90.** It accepts `set mem inaccessible-by-default on` and the three `mem … rw` regions. `x/1wx 0x40000010` then reports "Cannot access memory".

## Findings

### DXC1R2-I-01 — Blocker — DX-T004 and DX-T006 cannot finish in the stated order, because they need `--local-client`, which only DX-T005 adds
- **Location:**
  - `tasks.md` DX-T004 tests, line 70 (FP-01: "a session-scoped fixture that starts the launcher with formal + `--dx-*` + `--local-client` flags").
  - DX-T004 done condition, line 72, and `design.md` §13 ("FP-01/02 … tests pass").
  - `contracts/debug-session.md` §9 NS-17 ("started by the test as a subprocess with `--dx-*` and `--local-client`"), which is a DX-T006 test.
  - Order in `tasks.md` and Studio 003: DX-T004 → DX-T006 → DX-T005.
- **Evidence:**
  - DX-T004 step 12 adds only `--dx-*` flags.
  - `--local-client`, `--local-client-ttl` and `--local-client-max-sessions` are created in DX-T005 (`design.md` §7.6 route table; `local-client-credential.md` §3; `implementation-files.json` gives the launcher `--local-client` reason to DX-T005).
  - At DX-T004 and DX-T006 time, the launcher therefore rejects `--local-client` with an argparse usage error (exit 2). FP-01 and NS-17 cannot pass, so neither task can reach "all listed tests pass".
  - FP-01 also sets `DX_ENROLLED=1`, and no code, test or contract reads that variable. Its purpose is undefined.
- **Recommendation:** Do one of the following:
  - Remove `--local-client` from the FP-01 and NS-17 fixtures, and use the bootstrap login for the NS-17 relaunch status/preflight calls.
  - Or move FP-01 and NS-17 completion into DX-T005 or DX-T009, and update the done conditions in `tasks.md`, `design.md` §13 and `acceptance.md` DX-AC01/DX-AC11.

  Either way, define or delete `DX_ENROLLED`.

### DXC1R2-I-02 — Major — Studio needs JSON Schemas at run time and in tests, but no allowlisted Studio location holds them
- **Location:**
  - `tasks.md` DX-T004 step 5: "`load_policy` … schema via `jsonschema`".
  - `contracts/hdk.md` §7: check 1 "trust … schema-valid", check 3 "manifest … schema-valid".
  - DX-T004 step 11: "closed Pydantic models mirroring the schemas".
  - `contracts/cli.md` §7 CL-11: "valid against `cli-output.schema.json` (registry loading `debug-readiness.schema.json`)".
- **Evidence:**
  - `dev-policy.schema.json`, `hdk-trust.schema.json`, `hdk-manifest.schema.json`, `debug-readiness.schema.json` and `cli-output.schema.json` exist only under `xverse-platform/specs/025-virtual-silicon-dx/contracts/`.
  - The platform wheel force-includes only `xdl/profiles` and `xdl/schemas/v1alpha1` (platform `pyproject.toml`), so only the development profile schema reaches Studio.
  - No Studio allowlist entry holds a schema copy.
  - The test environment variables (`tasks.md` line 7) give no path to the platform contracts.
  - The implementer must choose one of these: embed schema text as Python literals (in which module, and with what drift test?), add new JSON package-data files (not allowlisted, so an amendment is needed), or read from a platform checkout (no variable is defined for it).
- **Recommendation:**
  - Name the exact Studio file for each schema. One option is `providers/renode_verilator_dev/schemas/{dev-policy,hdk-trust,hdk-manifest}.schema.json` as byte copies, with a byte-equality test, added to `implementation-files.json`.
  - Decide how Studio tests locate `cli-output.schema.json` and `debug-readiness.schema.json`: a byte copy under `tests/fixtures/…`, or a named `PLATFORM_WT` variable.

### DXC1R2-I-03 — Major — FP-02 is either a tautology or always fails, because the formal installation preimage contains a host binding of the data root
- **Location:** `tasks.md` DX-T004 step 0 (line 49) and FP-02 (line 70); `acceptance.md` DX-AC01 ("differs … only through `implementationDigest`").
- **Evidence:**
  - Studio `installation.installation_preimage` includes `hostBindingDigest`.
  - `installation.host_binding` hashes the data-root path, `st_dev`, `st_ino` and uid, plus the bundle, Renode and trust paths.
  - Step 0 enrolls into a *temporary* data root, which is not retained. FP-02 recomputes later in another root, so `hostBindingDigest` differs and the equality fails.
  - If FP-02 instead reuses the recorded preimage and substitutes the recorded `implementationDigest`, the check proves nothing.
  - The steps also do not say how the step-0 script and FP-02 read the private `Enrollment._preimage` ("Host paths and preimages never leave it"), or what `anchor` to pass to `enroll(anchor, …)`.
- **Recommendation:**
  - Specify a retained data-root path for step 0, and require FP-02 to reuse that same root and the same bundle, Renode and trust paths.
  - Make FP-02 a field-by-field comparison of the recorded and current preimages (all equal except `implementationDigest`), plus the digest equality after substitution.
  - Name the exact accessor (`enrollment._preimage`) and the anchor construction (the launcher's owned-root helper).

### DXC1R2-I-04 — Major — MM-03 refers to `struct ip_regs`, which no specified source defines, so MM-04's `refusedMmio ≥ 3` cannot be reached
- **Location:** `contracts/debug-session.md` §8 MM-03 and MM-04 (lines 168–169); `tasks.md` DX-T003 content for `xverse_ref_ip.h` ("`#define`s … and the mailbox typedef — no code") and `ip_driver.h/.c` (functions only).
- **Evidence:**
  - None of the DX-T003 sources declares `struct ip_regs`. GCC also omits unused struct types from DWARF unless they are used, or unless `-fno-eliminate-unused-debug-types` is set.
  - `-var-create v * "*(struct ip_regs*)0x40000000"` therefore fails at type lookup ("No struct type named ip_regs."), and no memory packet is sent.
  - In MM-04 (regions disabled), only MM-01 (`m40000010,4`) and MM-02 (`m40000000,10`) reach the forwarder. That gives `refusedMmio == 2` against the required ≥ 3, and MM-03 never exercises "expand".
- **Recommendation:** Add an exact `struct ip_regs { volatile uint32_t id, a, b, control, status, result, pending; };` to `xverse_ref_ip.h`, and require at least one use in `ip_driver.c` (for example a typed base pointer) so the type is in the probe ELF's DWARF. Alternatively, change MM-03 to a stimulus that needs no custom type, for example `-var-create v * "*(unsigned(*)[7])0x40000000"`.

### DXC1R2-I-05 — Major — `licenseNotices` derivation needs a `LICENSE-NOTICES.md` section grammar that is never defined
- **Location:** `contracts/hdk.md` §3 `licenseNotices` (line 50); `tasks.md` DX-T003 `LICENSE-NOTICES.md` bullet (line 30).
- **Evidence:**
  - The builder must emit "one entry per section … `{component, license, …}` in file order", and the schema caps component at 128 characters and requires an SPDX-like `license` pattern.
  - Nothing says what a section is (`##` heading?), where `component` comes from (the heading text?), or how `license` is written and extracted (a `License:` line?).
  - The Verilator "distribution" whose license must be read has no path (`RVI_ROOT`? the toolchain directory?).
  - Builder parsing and file authoring therefore need two matching design decisions. The manifest digest, and every downstream trust and policy pin, depends on them.
- **Recommendation:** Fix the grammar. For example: each section starts with `## <component>` (printable ASCII ≤ 128); its first following line is exactly `License: <SPDX expression>`; there are exactly four sections, in the listed order, with the exact component strings. Give the source path for each license file, and state the expected SPDX value for Verilator (for example `LGPL-3.0-only OR Artistic-2.0`).

### DXC1R2-I-06 — Major — The dev `hostBindingDigest` preimage and `HdkEnrollment.verify_current()` are not defined
- **Location:** `design.md` §7.2 (line 236): the preimage lists `"hostBindingDigest"`. `tasks.md` DX-T004 step 6 (line 55).
- **Evidence:**
  - The formal `host_binding` object has a closed schema (`xverse.rtl-host-binding/1.0`, with data-root identity and three paths).
  - For the dev lane, no schemaVersion, member set or path set is given: should `hdkRoot`, `hdkTrust`, `policyPath`, `renodeRoot` and `bwrapPath` be included? Yet `installationDigest` is a pinned identity that appears in the descriptor, `ready.json`, provenance and PH-04.
  - `verify_current()` has no specified checks, return value or failure codes, although DX-T006 cpu-prepare and preflight rely on it.
- **Recommendation:** Define the dev host-binding object exactly, for example `{"schemaVersion":"xverse.rtl-dev-host-binding/1.0","os","architecture","dataDirectory":{…},"hdkRoot","hdkTrust","policy","renodeRoot","bwrap"}`. Define `verify_current()` as an ordered list of re-checks with codes, for example `hdk.md` §7 checks 2, 3, 5–8 and the bwrap digest, mapped to `RTL_DEV_INSTALLATION_CHANGED`.

### DXC1R2-I-07 — Major — The `rtl_dev` blueprint's `example()`, `static_resources()` and `apply_dev_tuple()` contents are left to the implementer
- **Location:** `tasks.md` DX-T004 step 3 (line 52): "functions as `rtl_cosim.py` … plus `apply_dev_tuple(resources, firmware, model, hdk, irq_connected, session)`".
- **Evidence:**
  - `rtl_cosim.example()` returns a dict with fixed `description`, `scope`, `hardwareVerification`, `profileRefs`, `expectedObservations` and `limitations`. The plan gives none of the dev equivalents: no texts, no `developerSession`/`hardwareVerification` key, and no `profileRefs` (which `xverse_studio` registry namespace and version?).
  - `static_resources()` must choose which tokens stay unresolved. The formal blueprint pre-fills case tokens; for the dev blueprint, should `IRQ_CONNECTED`, `SESSION_KIND` and `SESSION` be pre-filled?
  - For `apply_dev_tuple`, the argument shapes, the validation (URI/digest agreement as in `artifact_values`?), the touched leaves and the return value are unstated.
  - These values reach the OI-3 parametrized tests (`test_project_import`, `test_model_roundtrip`), DP-01/DP-02, and the frontend `declaresDeveloperProfile`.
- **Recommendation:** Give `example()` as a literal dict and list the static token defaults. Specify `apply_dev_tuple`'s parameter types, checks, the leaves it writes (`dev-xdl.md` §3 table) and its return value, mirroring `apply_enrolled_build` explicitly.

### DXC1R2-I-08 — Major — DX-T011 edits an HDK roster file after the M1-DX evidence was bound to that HDK
- **Location:** `tasks.md` DX-T011, line 119 ("modify `HDK:README.md` (links)"); `contracts/hdk.md` §4 (`docs/README.md` is a roster file copied from `examples/rtl-cosim/virtual-hdk/m55-apb3/README.md`).
- **Evidence:**
  - Any change to that README changes `files[].sha256`, so `hdkManifestDigest` changes, and so do the trust candidate, `policy.allowedHdks` and the dev `installationDigest`.
  - After DX-T011, rebuilding "HDK 1.0.0" from the accepted commit gives a different manifest digest than the HDK all DX-T009 evidence used: the same `hdkId`/`version` names two different releases.
  - DX-T011's done condition requires no HDK rebuild or re-verification.
- **Recommendation:** Do one of the following:
  - Put the DX-T011 links in a non-roster file, such as the sample-workspace README or the Studio guide.
  - Or require a version bump (`--hdk-version 1.0.1`), an HDK rebuild and a re-run of the affected dev cases in DX-T011.

### DXC1R2-I-09 — Major — DX-AC16c's firmware-store-full clause maps to no test
- **Location:** `acceptance.md` DX-AC16c (line 24): "fill the firmware store to its cap with 3 test ELFs (policy `maxAdmittedFirmware=3`) … `DX_FIRMWARE_STORE_FULL`, then prune frees an entry". It is mapped to "FR-01…FR-07, OW-01, LC-17, CL-17".
- **Evidence:**
  - FR-01..FR-07 (`elf-admission.md` §5) cover selection, protection, staleness, removal, inbox ageing, retry and run retirement. None admits up to `maxAdmittedFirmware` and expects A8's 409 `DX_FIRMWARE_STORE_FULL`.
  - E-01..E-19 do not either.
  - The A8 refusal and its "then prune frees an entry" recovery are therefore untested, and the acceptance case cannot be shown PASS from the listed tests.
- **Recommendation:** Add FR-08: policy `maxAdmittedFirmware=3`; three distinct ELFs are admitted; a fourth gets 409 `DX_FIRMWARE_STORE_FULL` with the store unchanged; plan and apply with `keepNewest=0`; the fourth then gets 201. A `maxStoreBytes` variant is optional. Map DX-AC16c to it.

### DXC1R2-I-10 — Major — The `result-invalid` reason-code mapping covers only two markers
- **Location:** `contracts/debug-session.md` §6.2 (line 101: "Wrong identity, unknown field … or non-increasing `sequence` → intent `result-invalid`") and §7.2 (line 141: `result-invalid` → `DX_READY_INVALID` or `DX_OBSERVATION_INVALID`).
- **Evidence:**
  - An invalid `attach.json` (bad identity, non-increasing `sequence`, oversize) also yields `result-invalid`, but no code is assigned to it.
  - The closed `reasonCodes` enum in `debug-readiness.schema.json` has no `DX_ATTACH_INVALID`.
  - "Markers present before launch → `RTL_DEV_SOURCE_CHANGED`" has no stop-reason or state mapping either.
  - `classify_dev` is specified as total, so the implementer must invent the mapping.
- **Recommendation:** Either add `DX_ATTACH_INVALID` to the enum and to §7.2, or state that attach-marker failures map to `DX_OBSERVATION_INVALID`. State that pre-launch markers are a `cpu-start` refusal (`RunFailure`, run `failed`, no stopReason) or give their row.

### DXC1R2-I-11 — Major — DX-T008's backend step "complete … UI-facing fields" and its test extension are undefined
- **Location:** `tasks.md` DX-T008, line 97 ("complete `DEV:evidence.py` and `SP:api/dx.py` UI-facing fields; extend `S:tests/integration/test_dx_evidence.py`").
- **Evidence:**
  - The projection (`debug-readiness.schema.json`, `additionalProperties:false`) is complete after DX-T004 and DX-T006.
  - The panel's extra data (refused-MMIO count, remaining dev-root capacity) already comes from `dx-session` and `GET /api/v1/dx/status`.
  - No field, route change or test case ID is named for DX-T008's backend edits or for the `test_dx_evidence.py` extension. Adding projection fields would also break the closed schema and CL-11.
- **Recommendation:** List the exact backend changes, or state "none". Add explicit test IDs (for example EV-07 …) with inputs and expected values, or remove those files from DX-T008.

### DXC1R2-I-12 — Nit — The OI-3 test edits could be listed now instead of deferred
- **Location:** `tasks.md` DX-T004 step 13 (line 62).
- **Evidence:** The base `d2f11311` is already readable. The concrete edits are knowable now, for example:
  - `tests/contract/test_profiles.py:19` changes `== 7` to `== 8`.
  - `test_model_roundtrip.py` and `test_project_import.py` are parametrized over `examples()` and need no assertion edit unless per-example expectations exist.
  - `scripts/check_platform_compatibility.py` has a profile inventory around lines 77–95.
- **Recommendation:** List each assertion and its new value. Keep "re-measure after rebase" only as a verification step.

### DXC1R2-I-13 — Nit — `test_dev_elf_lma_vma_data` (DX-T004) is a dangling test reference
- **Location:** `contracts/elf-admission.md` §3, line 80.
- **Evidence:** DX-T004 lists E-01…E-19 only. A native run is impossible before DX-T006, and NS-16 "closes E-20".
- **Recommendation:** Replace the name with NS-16 / E-20 (DX-T006).

### DXC1R2-I-14 — Nit — Some identifiers and outputs are only implied
- **Evidence and recommendations:**
  - **URI rules.** `hdkUri` (`urn:xverse:virtual-hdk:<hdkId>:<version>`) and `modelUri` (`urn:xverse:artifact:sha256:<model hex>`) are only implied by the `dxStatus` patterns. State both rules.
  - **Evidence fields.** The projection's `evidence.sourceId` and `evidence.status` have no row in `evidence-dev.md` §4. `dx-provenance.json` `launchDigest`, `generatedScriptDigest` and `hdk.derivedFrom` have no source rule (`FixedProcessInstallation.installation_digest`? the `xverse.rtl-dev-generated-scripts/1.0` digest?).
  - **Repository root.** It is unstated how `build_hdk.py` finds the repository root for `git rev-parse` and `git status`. Recommend `Path(__file__).resolve().parents[4]`, checked with `git -C <root> rev-parse --show-toplevel`.
  - **Sample targets.** It is unstated whether the sample `firmware-*` targets are in `ALL`.

### DXC1R2-I-15 — Nit — Several refusal codes have no test case
- **Evidence:**
  - `DX_HDK_TRUST_INVALID` and `DX_HDK_MANIFEST_INVALID` (`hdk.md` §7).
  - `DX_SANDBOX_MISSING` and `DX_SANDBOX_CHANGED` at enrollment (the policy schema description; IS-08 tests only the runtime path).
  - `DX_INBOX_UNSAFE` reasons `MISSING`, `OWNER`, `LINK_COUNT` and `SIZE` (E-13 and E-14 cover only `LINK` and `MODE`).
  - Launcher `parser.error` messages for `--local-client-ttl` and `--local-client-max-sessions` (range and "requires `--local-client`") are not given verbatim.
- **Recommendation:** Add PH-16..PH-19, E-21..E-24 and launcher messages, or record these as accepted untested paths.

### DXC1R2-I-16 — Nit — Test harness details are left open
- **Evidence:**
  - **Proxy (CL-06, CL-19).** These need a "test proxy" between the CLI and Studio. Because of the exact `Host` and `Origin` checks and the credential `baseUrl`/`host`, the proxy must rewrite headers and the credential file must point at the proxy. Neither is stated.
  - **Fault binding (CL-08).** It is not said how the "in-test fault binding" is installed behind a real HTTP server.
  - **Missing `config.json` (DX-T005 CL tests).** These need a `.xverse-dx/config.json` (`workspaceConfig` requires `armToolchainDir` and `buildTaskLabel`), but only `ide-init` (DX-T007) writes it. The fixture construction is not stated.
  - **JU-11.** It is listed in `test_dx_junit.py`, but marked "live". It is unclear whether it is an automated pytest case.
  - **Readiness before the owner exists (DP-03).** DP-03 expects preflight `ready` while the owner is absent. The `ownership` fact status at that point is not stated (the formal precedent uses `unknown`, "not-installed").
- **Recommendation:** One sentence per item fixes each.

## Counts

| Severity | Count | IDs |
| --- | --- | --- |
| Blocker | 1 | I-01 |
| Major | 10 | I-02 … I-11 |
| Nit | 5 | I-12 … I-16 |

**Total: 16** — Blocker 1, Major 10, Nit 5.
