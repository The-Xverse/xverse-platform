# EGM design — Firmware-driven RTL verification in X-Verse and Studio

**Feature:** platform024 / Studio002. **Design version:** 1.0-review-candidate-5. **Date:** 2026-11-27.
**Disposition:** implementation plan, not implemented capability, acceptance, or Palladium equivalence.
**Owner of requirements and architecture:** this document in `xverse-platform`.
**Companion:** `xverse-studio/specs/002-hardware-verification-workbench` allocates Studio work without duplicating platform requirements.

## 1. Purpose, user, and success

The user develops intellectual-property hardware blocks (IPs) for a new system-on-chip (SoC). Their current test executes hardware-abstraction-layer (HAL) firmware on an Arm Cortex-M55 microcontroller represented in Cadence Palladium; the firmware reads and writes the IP and checks its behavior. The requested product direction is an open-source firmware-plus-RTL verification lane in X-Verse, with **X-Verse Studio included in the first functional milestone**. The latest instruction requests an Elephant–Goldfish Model (EGM) package for subsequent implementation in Codex.

Deliver a Linux reference lane in which Studio selects canonical XDL inputs and enrolled build artifacts, preflights the real tools, starts a native Renode process through the public Maestro service, runs an M55 firmware ELF against a Verilator model built from actual SystemVerilog, and shows separately the firmware verdict, test-case assessment, lifecycle, cleanup, and evidence integrity. The first demonstration must include both successful firmware and a deliberately disconnected interrupt detected by the same firmware. A graphical mock or a Python behavioral replacement of the RTL does not satisfy this goal.

The initial build remains an explicit native command using the supplied fixed reference recipe. Studio displays its receipt and selects its immutable outputs; it does not become a general build server. This bounds the first delivery while retaining the firmware-to-RTL loop the user needs. M3a adds public GPIO and UART under separately reviewed contracts; M3b replaces these artifacts with the user target after its bus, memory map, interrupts, and firmware requirements are supplied. It must not silently pretend that the reference map is the user's SoC.

**Success of this plan** means a fresh Codex session can implement milestones M0–M2 with the contracts, file boundaries, and tests below. **Success of the implementation** additionally requires actual browser/backend/native execution evidence on the assembled revisions. **Success for the user's own IP** is a separate M3b gate requiring the input packet in §14. None of these establishes that an open-source workstation reproduces all Palladium features, capacity, debug, or throughput.

### Vocabulary

- **RTL:** register-transfer-level hardware description; here actual SystemVerilog compiled by Verilator into a native model.
- **Renode:** software platform that executes the firmware using a modeled Cortex-M55 and provides memory/peripheral integration.
- **ELF:** executable firmware image, including its load addresses and entry/vector information.
- **APB3:** the peripheral bus used by the bounded reference bridge; its accepted subset is defined below.
- **MMIO:** memory-mapped input/output accesses; **IRQ:** interrupt request; **NVIC:** the Cortex-M interrupt controller.
- **DUT:** design under test, the RTL IP. **W1C:** writing a one clears the selected pending bit.
- **XDL:** X-Verse's canonical executable model, with Component, System, Deployment, Scenario, and Profile resources. There is no sixth “IP” resource.
- **Maestro:** lifecycle and resource-ownership service; **Argus:** immutable recorded evidence; **X-COM:** communication subsystem, not an APB adapter.
- **Provider:** explicitly installed host integration with declared capabilities. A descriptor is not an execution permit.
- **Preflight:** side-effect-free validation and current admission checks before a run. Static validity, readiness, execution authority, and runtime success are different facts.
- **Frozen inputs:** exact source bytes, semantic/plan identities, artifacts, schemas, installation, and provider revision selected for a run.
- **Elephant:** context-rich author of this design. **Goldfish:** reviewer that receives the written scope and selected sources, without the parent conversation.

## 2. Baselines, authority, and prior evidence

| Item | Exact pin | How it is used |
| --- | --- | --- |
| Platform/SDK candidate | `7e6f91e385f836f0f0e944b8c830aee930f5c771` on `studio/autoverse-sdk-build-fixes` | Base of new platform024 implementation; includes public Maestro execution/recovery APIs. |
| Studio candidate | `00569aaef5bf5a52de5199cd6ffa947656af7989` on `feat/autoverse-reproduction-guide` | Base of additive Studio002; its dependency and compatibility pins select the SDK above. |
| Executed reference fixture source | `70ca4217a417bd67c3a6d84a8010319c40812266` | Exact firmware/RTL/runner source that supports the retained standalone result. |
| Reference branch documentation head | `da919e73a9f5e87201cfa568461cbc78cfb9121e` | Adds sanitized evidence and traceability without changing those fixture sources. |
| Reference branch base | `7fab6a290c3731533c2b88517158055c768b9d4e` | Required prerequisite for the portable reference Git bundle; not the new SDK baseline. |
| EGM upstream | `google/elephant-goldfish-model@46933754e63c0424daa9c270d7e0734245d79560` | Personas, standards, and fresh-context review guidance used for this plan. |

These are selected candidate branches, not a statement that either remote main accepts the new work. Platform022 is already `maestro-public-execution` and023 is `maestro-released-recovery` at SDK7e6; the old reference branch's `022-m55-rtl-cosim` belongs to its earlier main baseline. **Never transplant that old spec directory over SDK022.** M0 ports only the enumerated reference assets and records provenance under024. Studio001 and its T001–T100 remain intact; new Studio tasks use `STV-` identifiers.

The authorized work now is preparation of the EGM plan and portable branches. The later Codex implementation prompt authorizes M0–M2 on isolated feature branches when the user submits it. Main acceptance, merge, publication, and real hardware access remain separate. The latest user request adds this hardware verification target; it does not retroactively close Studio001 Autoverse obligations. Autoverse is the existing automotive demonstration/provider workflow; its prior obligations are recorded in xverse-studio/specs/001-industry-agnostic-studio/spec.md and that feature's linked implementation/acceptance documents.

Studio's Windows requirements remain recorded, but ADR-0069 contains a still-active user hold on **all Windows implementation, tests, provisioning, packaging, and acceptance**. This plan preserves that lane as frozen/NOT_RUN. The paired public Maestro runtime and Studio Argus capture are themselves Linux-only. Do not run even portable Windows-policy tests under this plan or claim Windows compatibility from Linux results.

The platform candidate does not contain the `.specify` constitution/commands referenced by AGENTS. Record that absence in M0; use the existing checked-in specifications, ADR-0020 work-product rules and this additive plan. Do not fabricate a missing constitution or overwrite Studio001's official workflow. Studio does contain its constitution and generic Spec Kit command instructions. For new Studio002 operations select that feature explicitly; do not regenerate001 through its default helper setting.

### What has actually run

On the reference source70ca421, live run `20261127T041658Z-e10d1bc8` built the firmware and native RTL library, passed six RTL behavioral scenarios in one CTest entry, and passed two Robot integration cases: normal IRQ and disconnected IRQ. Ten runner tests passed; four static XDL resources validated. These are separate types of evidence. The retained supplemental Python/XDL logs do not preserve their exact original argv/exit metadata; those metadata fields are explicitly unavailable, not reconstructed. The live all-command record does preserve its commands and statuses.

The reference has **not** run through Studio or public Maestro, does not consume its illustrative XDL, and has not used the user's actual HAL/IP or Palladium. The new direct-process capture protocol in §7 is a design requiring M0 validation, not a re-description of the Robot run. Existing code review of the prototype is not represented as fresh-context EGM review of this plan.

## 3. Architecture and decisions

```mermaid
flowchart TD
  A["Studio: author and inspect XDL"] --> B["Native Studio provider"]
  B --> C["Public Maestro lifecycle"]
  C --> D["Owned Renode process"]
  D --> E["M55 firmware and native RTL model"]
  C --> F["Maestro Argus source"]
  B --> G["Hardware Argus source"]
  F --> H["Studio results and frozen inputs"]
  G --> H
  I["Imported external test evidence"] --> H
```

The RTL library is loaded inside the Renode process. The firmware/RTL bus and IRQ exchange stays in the Renode–Verilator native bridge; no HTTP request, browser frame, or X-COM queue carries individual APB transfers. The frontend never schedules simulation clocks. The backend maps the authored XDL to public Maestro types and owns one original service instance for its lifetime.

**D01 — Reuse the paired baselines.** Current Studio already accepts `installed_providers` in `create_app` and `Runs`, validates installed bindings, and supports backend-owned tasks. Add a provider; do not rewrite generic provider dispatch based on the obsolete5e19 branch.

**D02 — Place specialization at extension boundaries.** Put the generic RTL-verification Profile schema and portable reference fixture in platform024. Put Studio enrollment, provider implementation, UI, and typed evidence presentation in Studio002. Keep M55 register constants in the reference blueprint/fixture, not shared Maestro, X-COM, or editor logic. Shared views dispatch by admitted contract/capability, not by an industry name.

**D03 — Use one child during a Studio run.** Launch the pinned portable Renode ELF apphost directly using `FixedProcessInstallation`, retain its original `OwnedChild`, and load the Verilator library in that process. Do not launch `run.py`, `renode-test`, Robot, a shell, or a compiler as a Studio child. Those tools have different descendant ownership requirements. The existing standalone runner remains an explicit host build/test recipe outside the Studio lifecycle contract.

**D04 — Keep two evidence sources.** Public Maestro owns its original lifecycle Argus store and exposes no general artifact-ingestion method. Create a separate provider-owned store using public Argus APIs for hardware capture and artifacts, sharing run/plan identity and an explicit source role. Never access Maestro's private writer, append hardware observations to a closed lifecycle stream, or label APB facts as native X-COM messages.

**D05 — Keep initial execution narrow.** M0–M2 admit only the owned `m55-apb3-reference-v1` contract. Real-IP activation requires M3 facts and an additive admitted contract. “Change ELF” in the UI cannot quietly unlock arbitrary software or a different SoC.

**D06 — Keep builds explicit.** The supplied native reference CLI builds and validates tool-bound artifacts. Studio enrolls the resulting bundle with host consent already expressed through its startup configuration. Studio may show a build-required diagnostic and documented command, but M0–M2 add no build-from-browser endpoint or arbitrary compiler-flag editor.

**D07 — Preserve clock meaning.** IP clock cycles, Renode virtual time, and host monotonic time are separate domains. No measured CPU clock, full-SoC cycle equivalence, wall-clock performance target, or cross-simulator time mapping is inferred.

### Alternatives considered

| Alternative | Decision and reason |
| --- | --- |
| SystemC/TLM model of the IP | Useful future fast functional model, but would require a separate model and would not execute the existing RTL. It cannot provide the first fixture's RTL evidence by itself. |
| Verilator with host-compiled HAL tests | Useful unit lane, but would not execute the Arm firmware image, exception/startup path, and NVIC interaction required here. Keep standalone RTL tests as complementary evidence. |
| Full M55 CPU RTL plus the IP in Verilator | Potential later option if a permitted CPU RTL implementation is supplied; substantially different speed, integration, and licensing inputs. None is supplied in this task. |
| QEMU plus a new custom RTL bridge | Viable architecture, but a new bus/IRQ synchronization bridge would be needed for this selected scope; the bounded Renode/Verilator reference already has execution evidence. No universal assertion about QEMU support is made. |
| FPGA prototyping | Can improve capacity/speed but adds boards, synthesis, constraints, debug and deployment work. It is a future provider, not a software-only first increment. |
| New standalone web application | Rejected because Studio already owns authoring, preflight, runs and evidence; a second app would duplicate these contracts and miss the explicit user request. |
| Renode Robot XML-RPC listener in the app | The inspected1.17 Linux server binds all interfaces without the app's authentication boundary. Use the fixed no-listener script below; retain Robot for the isolated test harness. |
| Pretend this is an entire Palladium replacement | Rejected: no evidence supports equivalent capacity, speed, signal semantics, debug, commercial IP ecosystem, or signoff coverage. The scope is the user's firmware-driven functional test lane. |

## 4. Requirements and acceptance allocation

All `RV-FR-*` below are **planned** for this feature unless a narrower prior-evidence statement in §2 says otherwise. Test IDs are defined in §12; task IDs in §11. A completed plan does not mark a runtime requirement implemented.

| ID | Required behavior | Tasks | Verification |
| --- | --- | --- | --- |
| RV-FR-001 | Preserve exact paired baselines, source provenance, and separate024/002 numbering. | RV-T001, RV-T002 | RV-AC01 |
| RV-FR-002 | XDL remains canonical; unknown executable fields/profile versions block execution. | RV-T003, STV-T001 | RV-AC02, RV-AC03 |
| RV-FR-003 | Register reference ELF/model metadata inertly and verify actual enrolled bytes before start. | RV-T004, STV-T002 | RV-AC04, RV-AC05 |
| RV-FR-004 | Execute actual M55 reference firmware against the native RTL model. | STV-T003, STV-T004 | RV-AC06 |
| RV-FR-005 | Preserve the exact APB/MMIO/reset/IRQ contract; reject unsupported semantics. | RV-T003, STV-T003 | RV-AC03, RV-AC07 |
| RV-FR-006 | Show and run the reference through Studio in the first functional milestone. | STV-T001, STV-T005 | RV-AC08 |
| RV-FR-007 | Enforce preflight expiry, immutable inputs, installation identity, idempotency and capacity in backend. | STV-T002, STV-T003 | RV-AC05, RV-AC09 |
| RV-FR-008 | Own the native child and bound start/run/stop; lost ownership stays unknown and fences reuse. | STV-T004 | RV-AC10, RV-AC11 |
| RV-FR-009 | Retain original lifecycle and hardware evidence as separate public Argus sources. | STV-T006 | RV-AC12, RV-AC13 |
| RV-FR-010 | Distinguish firmware verdict, expected-negative assessment, process/lifecycle state, cleanup and integrity. | STV-T006, STV-T005 | RV-AC06, RV-AC08, RV-AC14 |
| RV-FR-011 | Preserve original clocks and label unsupported timing comparisons. | STV-T006, STV-T008 | RV-AC15 |
| RV-FR-012 | Bound and identify retained captures, diagnostics, and optional VCD traces. | RV-T005, STV-T007 | RV-AC16, RV-AC17 |
| RV-FR-013 | Read retained results without tools/activation; re-execution uses a new run and fresh admission. | STV-T006, STV-T009 | RV-AC18 |
| RV-FR-014 | Import normalized external test evidence inertly with original-byte identity and provenance. | STV-T008 | RV-AC19, RV-AC20 |
| RV-FR-015 | Compare only admitted functional cases with compatible inputs; missing data is indeterminate. | STV-T008 | RV-AC21 |
| RV-FR-016 | Preserve Studio001/Autoverse behavior, Linux core contracts, and frozen Windows obligations. | RV-T001, STV-T010 | RV-AC22 |
| RV-FR-017 | Preserve private source/path boundaries and no executable imported metadata. | STV-T002, STV-T007, STV-T008 | RV-AC04, RV-AC17, RV-AC20 |
| RV-FR-018 | Keep exact-candidate traceability, review, failures, limitations and explicit acceptance. | RV-T006, STV-T010 | RV-AC23 |
| RV-FR-019 | Block unsupported real-IP admission with a concrete intake packet; do not invent target facts. | RV-T007 | RV-AC24 |

## 5. Canonical model and closed profile contract

Create Profile namespace `io.xverse.verification.rtl`, version `1.0.0`, schema ID `https://xverse.io/profiles/rtl-verification/v1/schema.json`, contract reference `urn:xverse:verification:m55-apb3-reference:v1`. New provider ID is `renode.verilator`; provider contract version is `1.0`, initial implementation version `0.1.0`, maturity `prototype`, evidence scope `firmware_rtl_reference`. Schema registration is explicit in the platform validator invocation and Studio `XDLAdapter`/`ProfileRegistry`; selection alone never installs code.

The extension lives on the selected Scenario at `extensions.io.xverse.verification.rtl`. All objects reject unknown keys; preserve unknown content for editing but do not execute it. Required fields:

| Field | Type and admitted value |
| --- | --- |
| `version` | string, exactly `1.0` |
| `contractRef` | exactly the reference contract URI above |
| `providerId` | exactly `renode.verilator` |
| `firmwareArtifact` | portable URN plus `sha256:<64 lowercase hex>` of ELF bytes |
| `modelArtifact` | portable URN plus SHA-256 of native library bytes |
| `buildReceiptDigest` | SHA-256 of canonical build receipt bytes |
| `fixtureIdentity` | exactly `m55-apb3-reference-v1` |
| `caseId` | `poll-and-irq` or `irq-disconnected` |
| `cpu` | `{model: cortex-m55, endian: little, performanceMips: 100}` |
| `memory` | ROM base0,size65536; RAM base536870912,size65536; mailbox base536870912,size16 |
| `bus` | `{kind: apb3, base: 1073741824, size: 256, dataBits: 32, addressBits: 8, alignment: 4, waitStates: false, errorResponse: false}` |
| `clock` | `{ipHz: 1000000, resetPolarity: active-high, assertedResetCycles: 1, releasedResetCycles: 1}` |
| `irq` | `{modelLine: 0, nvicLine: 0, connected: true}` for positive; connected:false only for the owned negative case |
| `execution` | `{virtualDurationNs: 110000000, wallTimeoutSeconds: 30, startupTimeoutSeconds: 10, cleanupTimeoutSeconds: 5}` |
| `trace` | M1: `{format: none}`. M2: none or `{format: vcd, maxBytes: 8388608, maxCycles: 110000, signalSet: reference-public-v1}` |

The pinned IntegrationLibrary `src/buses/apb3.cpp::APB3::reset` drives active-high reset for one complete tick, then releases it for one tick; the copied standalone fixture uses that same sequence. M0 verifies this source-derived contract on the assembled integration. No other reset/clock values are admitted in M0–M2.

Use ordinary XDL Component/System/Deployment/Scenario/Profile resources. System contains logical `firmware`, `cpu`, and `ip` identities; the Deployment binds the supported simulated realization and process target to the installed provider. The authored relations describe bus/IRQ semantics under the profile; do not invent X-COM communication flows for APB. The provider owns one native acquisition even though multiple logical identities are visible. Each of the three compiled logical units has prepare/start/ready phases, as required by public plan_lifecycle. Firmware/IP phases manage immutable staged file bindings; only the CPU start phase acquires a native process. The exact nine-phase graph is in §7 and the runtime contract. Any fourth runtime unit, other provider target, or arbitrary added executable element is rejected by the finite mapper.

The complete admitted resource set and substitution grammar are in contracts/reference-xdl.md and contracts/reference-xdl/. Use those concrete documents rather than the old illustrative XDL; there are exactly six resources across the existing five kinds, including the mandatory io.xverse.experiment0.1.0 Profile, scenario-intent and explicit seed alongside the RTL Profile. One process target binds exactly cpu, firmware and ip. Compile the actual selected source bytes through the public XDL compiler. Construct `CanonicalSubmission`, `ExperimentSelection`, `SchemaPin`, `TargetBinding`, and `InspectionHost`. `prepare_effective_configuration` must compare the selected graph and every executable field against this contract, include all accepted values in canonical effective bytes, and return `EffectiveConfiguration`; it cannot silently ignore a field the UI allows. `prepare_execution` and `plan_lifecycle` produce the immutable plan. GUI and CLI for the same original bytes must produce equal semantic and plan digests. Presentation/layout stays outside those identities.

## 6. Artifacts, build, and enrollment

M0 ports these source files from70ca421: `rtl/top.sv`; `firmware/startup.c`, `firmware/main.c`, `firmware/link.ld`; `sim/renode_adapter.cpp`, `sim/rtl_test.cpp`; `CMakeLists.txt`; `platform.repl`; `run.py`; `dependencies.json`; `tests/firmware.robot`, `tests/test_runner.py`; and the existing README/XDL reference files. Keep their byte hashes in `reference-provenance.json`; any integration edits create a successor source identity and require affected verification. Move old spec references to024 documentation without importing old022 spec history into SDK022.

Add an explicit `qualify` operation before packaging: it executes the fixed current-build checks and emits the closed verification receipt described in contracts/verification-receipt.md and verification-receipt.schema.json. Its original canonical object is embedded in build-receipt.json.verification; the independent trust verificationReceiptDigest hashes that object, with no ninth bundle file or circular self-hash. Package selects an explicit `--verification-receipt` path and rejects stale identities, missing artifacts or incomplete qualification; it cannot infer success from the old runner result.json. This is M0 native qualification, not a circular requirement to finish Studio M1 first. Add a `package` subcommand to the reference CLI. It accepts a successful current build receipt, verifies source/tool/artifact hashes again, and copies ELF and native library into a newly created output directory; it never downloads dependencies or overwrites an existing package. All build/test/package commands explicitly pass --build-dir build/rtl-verification to match the generated-output allowlist. Output fixed files: `build-receipt.json`, `firmware.elf`, `libVtop.so`, `platform.repl`, plus owned script templates and a `bundle-manifest.json`. Manifest has schemaVersion1.0, contractRef, sourceRevision, per-file path/byte-size/SHA-256, and a canonical build identity. Its digest is calculated without a self-hash field. The receipt records tool executable hashes/versions, helper revision, IntegrationLibrary hash, generated compatibility source hash, command/exit metadata and limits. Paths in portable metadata are relative POSIX names, no traversal, links, devices or absolute paths. Dependency packages are referenced, not redistributed.

Pinned proven tool family: Renode1.17.0, Verilator5.032, Arm GCC14.2.1, host GCC/G++14.2.0, CMake3.31.6, helper repository antmicro/renode-verilator-integration at commit `c9692ca32c8c160e0c268bd0f5207359cee1626d`. Renode archive SHA-256 is `4ba7c68b59e2447f188ef4b4b112fcccd2802582c460beedceb63b84e5605a5f`. IntegrationLibrary is the Renode-shipped C++ bus/communication library used by the native bridge; the helper repository supplies integration examples and build logic. The retained build narrowly patches a copied IntegrationLibrary source under an exact original-file hash; installed tools remain unchanged. Record this compatibility edit and its hashes rather than calling the upstream distribution unmodified. Robot6.1 is for the standalone integration test, not a Studio runtime dependency.

Studio's existing Python3.13.13/uv0.12.17/Node24.22.1/Playwright1.64.1 pins are distinct from the proof's Python3.12.14 environment. M0 records actual resolved versions and verifies the assembled candidate; neither package version0.4.0 nor matching Git pins alone proves runtime compatibility.

Add native launcher arguments `--renode-root PATH` and `--rtl-reference-bundle PATH`; they must appear together. Enrollment is explicit host configuration, not an HTTP path selector. Verify Linux x86_64, apphost and native dependencies, package format, every file hash, expected firmware/library identity, and no unsafe filesystem aliases. Copy the small admitted bundle into a private content-addressed installation under the Studio data root; atomically publish only after validation. Fixed filenames and tool roots are supplied by host code, never by imported XDL. The enrollment digest includes all executable and script bytes, Renode library closure, build receipt, provider implementation and host identity. Reject a different uploaded ELF/library even if its metadata claims the reference identity. M0–M2 are a reference-only allowlist, not a general code sandbox.

Independent enrollment authority is specified in contracts/trust-record.md: the host launcher binds a separate operator-selected trust file to exact clean build/receipt/tool/artifact hashes and the complete Renode runtime closure. A self-consistent bundle cannot authorize itself; M0/M2 successors require distinct reviewed build entries. Catalog uses existing `firmware`, `model`, and `data` kinds. Artifact registration and private local bindings remain declarations until enrollment matches the exact bytes. The UI can select among enrolled immutable reference artifacts and inspect source provenance; it cannot convert an inert URN into a host execution path. No proprietary HAL, IP source, license credentials, or host absolute path is committed or exported automatically.

The concrete pre-run projection and first-project authoring path are specified in contracts/enrollment-authoring.md and enrollment.schema.json. The existing provider descriptor exposes at most four actual enrolled build tuples, a stable installationDigest and enrollmentSetDigest; unbound trust entries are not inventory. The current single-bundle launcher normally exposes one entry. The static `m55-rtl-reference` blueprint starts with explicit unresolved artifact tokens, so it remains inspectable without enrollment. The hardware panel retrieves real verified tuples through existing provider/capability reads and original receipt/provenance through the narrowly bounded read-only endpoint in §10. Apply uses existing document PUTs in Deployment-then-Scenario order with revision/ETag chaining. These are per-document atomic saves, not a two-document transaction: mixed, interrupted, stale or forged tuples fail backend admission, and explicit reload/reconciliation recovers an incomplete save. No generic project/edit API rewrite or self-authorizing catalog entry is introduced.

## 7. Native lifecycle, capture, and cancellation

Implement `RenodeVerilatorProvider` with the current installed-binding shape: `descriptor`, `readiness`, `controls`, `installation`, `prepare_backend_task`, `run_metadata`, `close_backend_owner`, and `platform_evidence_binding`. `prepare_backend_task(root)` returns the existing `BackendTask`; it calls a persistent provider owner that retains one `PublicExecutionService`, original native handle and source context. Do not subclass the automotive adapter or copy its vehicle semantics.

The public graph must cover all three selected units. Use these phases and only the CPU-start acquisition owns Renode:

| Phase | Unit / operation | Dependencies | Effect |
| --- | --- | --- | --- |
| fw-prepare | firmware / prepare | none | Verify/copy admitted ELF into owned staging |
| fw-start | firmware / start | fw-prepare | Activate the immutable ELF binding, no process |
| ip-prepare | ip / prepare | none | Verify/copy admitted native model |
| ip-start | ip / start | ip-prepare | Activate model/bridge binding, no process |
| cpu-prepare | cpu / prepare | fw-start, ip-start | Prepare scripts/nonce and bind staged files |
| cpu-start | cpu / start | cpu-prepare | Launch and retain the direct Renode child |
| cpu-ready | cpu / ready | cpu-start | Verify ready marker, not firmware outcome |
| fw-ready | firmware / ready | fw-start, cpu-ready | Verify ready marker's exact ELF binding |
| ip-ready | ip / ready | ip-start, cpu-ready | Verify ready marker's exact model binding |

The owner creates a single startup deadline at backend-task entry: host monotonic now plus10seconds. Each callback checks the earlier of that deadline and RuntimeContext.deadline; the phase declarations retain a10second maximum but never renew the aggregate budget. The service's30second timer is separate. Hash/copy loops check the aggregate deadline between bounded chunks; blocking public calls are checked on return and an overrun fails startup. These are cooperative budgets, not an OS hard-real-time guarantee. Binding start means an admitted file is available to the coupled runtime, not that another processor or IP process was launched. Cleanup runs reverse attempted acquisition order, releases CPU child before its staging and dependent bindings, and reports original ownership uncertainty. A pure ready phase creates no resource.

Advertised controls are start, stop, cancel; no pause, step, reset, reverse execution, checkpoint, live register writes, or arbitrary GDB exposure. One active run per installation and one unresolved run per service. Preflight retains the existing60-second TTL and invalidates on any input/provider/schema/artifact/enrollment change. A repeated idempotency key with identical frozen request returns the same run; changed request conflicts. Failure to receive an acknowledgement does not authorize a second start.

The stable provider installationDigest binds enrollment/runtime closure and fixed templates; it excludes per-run paths/nonces. A generated FixedProcessInstallation has a separate dynamic launchDigest, retained with the run and never compared to a prior preflight installationDigest. Actual generated-script identity is retained separately. The host-bound `HostExecutionPermit` contains the exact preparation/lifecycle/runtime binding, environment and approval reference. It is created by trusted backend admission from the explicitly enrolled installation and authenticated start operation, never by a project field. Use public APIs only. Lifecycle: `prepare` verifies and stages bounded files; `start` acquires the direct child and transfers any <=4096-byte frozen configuration; `ready` confirms the expected owned process/capture initialization, separately from firmware PASS. On completion, collect result, stop/release the original child, close hardware evidence and report terminal status. Cleanup follows reverse acquisition order and retains uncertain outcomes.

Fixed command shape: absolute enrolled Renode ELF apphost with `--disable-xwt --plain -P -1 --hide-log --hide-analyzers` and an absolute backend-owned `run.resc`. No Robot/monitor network listener, host networking bridge, GUI or browser-provided script is enabled. The fixed script creates the machine, loads the owned platform, sets `ip SimulationFilePathLinux @<staged-library>`, loads `<staged-ELF>`, runs0.1 seconds, captures fields, runs a further0.01 seconds, captures again, writes the bounded result, then waits for the owner to initiate cleanup before quitting. Generate script path tokens only from private controlled staging names; reject an installation path incompatible with the pinned Renode parser rather than attempting shell quoting. Public raw project text never enters the script.

Before the first RunFor, the fixed script atomically publishes ready.json (<=4KiB) after the platform, library and ELF are loaded. Required fields are schemaVersion=xverse.hardware-ready/1.0, runId, snapshotId, captureNonce, planDigest, inputSemanticDigest, installationDigest, firmwareDigest and modelDigest. captureNonce is16 random backend-generated bytes encoded as32 hex characters. The shared10second startup budget includes preparation and child acquisition, as defined above. The backend verifies this exact initialization witness; missing/malformed ready or early exit without it fails startup. If the child is observed exited before accepted owner stop intent, initialization/capture may remain historical facts, but startup/runtime fails as an unexpected exit. A ready marker never proves current liveness or firmware PASS. Cancellation remains cancellation even if a marker appears afterward.

Every snapshot reads these seven unsigned32-bit words; all are mandatory in both phases:

| Field | Address | Meaning |
| --- | --- | --- |
| verdictWord | 0x20000000 | Firmware mailbox verdict |
| irqCount | 0x20000004 | ISR completion count |
| mailboxResult | 0x20000008 | Result last copied by firmware |
| stage | 0x2000000c | Firmware test stage |
| ipStatus | 0x40000010 | RTL BUSY/DONE register |
| ipResult | 0x40000014 | RTL result register |
| pending | 0x40000018 | RTL interrupt-pending register |

The separately retained design-only static probe compiled/inspected/planned all four case/trace combinations of the exact six-resource templates at SDK7e6 using synthetic identities and an echo-only provider. This proves static graph compatibility only; the production finite mapper, host enrollment and native Studio path remain unimplemented. M0 checks this address table against the ported firmware and RTL before qualifying direct capture. The closed capture schema is contracts/capture.schema.json; exact data/HTTP behavior is contracts/runtime-and-evidence.md. Capture has runId, snapshotId and the fresh captureNonce; stale files cannot match a successor run.

Capture uses in-process Renode Python and `monitor.Machine.SystemBus.ReadDoubleWord` at all seven addresses in the table below. Write one <=16KiB JSON object to backend-owned `capture.json.tmp`, flush/close, then atomically rename to `capture.json`; no stdout parser is used because `FixedProcessInstallation` discards stdout/stderr. Include exactly two snapshots, schemaVersion1.0, runId, planDigest, inputSemanticDigest, contractRef, caseId, artifact/installation digests, requestedVirtualTimeNs and raw unsigned32-bit values. Script code, addresses, virtual durations, filename and permitted identifier grammar are installed constants or typed backend-generated data. M0 must exercise this new no-listener recipe and check that it emits actual memory reads. If it cannot do so, record the exact blocker and repair the recipe before M1; do not substitute constants, Robot output, or a Python model.

`FixedProcessInstallation`/`OwnedChild` supports original-child pidfd ownership, not process groups. This design therefore admits only the direct Renode apphost with no spawned runtime children. Test that property during admission and runtime qualification. Stop/cancel calls public Maestro stop with the current state version; its provider cleanup uses the original child handle and a5-second deadline. A process ignoring SIGTERM produces cleanup `unknown`, not “released”; the provider fences further runs. Do not add kill-by-name, reconstructed PID/group signals or silent SIGKILL fallbacks. A lost backend owner cannot recover signaling authority from a recorded PID. Preserve the original root; public released-claim recovery is allowed only for records the existing023 contract can verify. Unknown cleanup requires explicit host maintenance and remains a failed acceptance test for the expected normal-stop path.

**Finite completion through the current public API.** The SDK has no public child exit-code accessor. Keep `processExitCode:null` and `exitCodeAvailability:unsupported-by-public-handle`; retain observed childState separately. Do not inspect `_process`, invent an exit code, or alter Maestro to disguise an exited process as running. An exit observed before selected owner stop intent is `RTL_PROCESS_EXITED_UNEXPECTEDLY` and lifecycle failure, even if a valid capture was published. Capture/firmware facts remain visible.

After atomic capture publication, the fixed in-process script waits at10ms host intervals for a backend-owned `stop.json` with the exact runId and nonce, with a30second monotonic watchdog checked around RunFor and during waits. That script check cannot preempt a blocked native call; the service timer and original-handle stop handle it, or retain unknown ownership. It does not run more simulated time. Only cleanup writes that marker; watchdog expiration quits and is an unexpected-exit failure. The single owner observation loop checks capture, freezes verified bytes, then checks the original child state. An already-exited child goes through public observe and failed cleanup. Only latest-observed running allows a short locked completion_requested intent followed by public stop on the original service; terminal intent suppresses further owner observe calls. Cancellation wins if its owner intent was already selected. Release after stop intent proves released ownership, not an exit cause/code or the exact unobserved instant of exit. The child therefore remains alive during normal completion until service cleanup. Cleanup publishes the marker, permits at most1second of cooperative exit within the existing5second cleanup deadline, then calls original `OwnedChild.stop(deadline)` to release even an already-exited handle. If cooperative exit has not occurred, that same public call uses SIGTERM. No signal escalation or private process access is added. Stop during RunFor uses this path too; inability to release remains unknown and fenced. Artifact finalization follows settled cleanup; an exit observed before stop intent after capture is explicitly tested as failure; exit timing/cause not observed by the public API remains unknown.

**Control boundary.** Current Studio authenticates/accepts a command and later publishes a signed command.json; no acceptance timestamp or synchronous provider hook exists. Reuse that asynchronous channel. A separate provider supervisor polls and verifies it at most50ms apart, selects the first owner terminal intent under a short lock and sets the owner Event. Only a user intent already selected at that owner boundary wins capture-driven completion. A command accepted by HTTP but delivered after normal completion may settle as RUN_TERMINAL_BEFORE_COMMAND through existing Studio reconciliation. Do not claim that database acceptance and native completion are atomic.

The cooperative stop budget is5seconds from verified provider receipt/intent selection; it includes version retries and cleanup after that point. Acceptance-to-publication latency is not exposed by the existing envelope and is not included or reported as zero. A strict HTTP-acceptance deadline would need a future generic hook; no such hook or runs/service.py change is part of v1. The detailed contract fixes signature checking, duplicate handling, late-operation reconciliation, commandResults, deadlines and race tests. Measure provider receipt-to-release and, separately, client request-to-terminal latency in their own clock domains.

Owner locks cover short state changes only, never blocking service start/observe/stop or file IO. Callback loops check the selected owner Event at most50ms apart, allowing the supervisor to invoke public stop during synchronous startup. RuntimeContext has no cancellation accessor. Cleanup uses the earlier of the owner deadline and SDK callback deadline, without budget renewal. A blocked OS/public call cannot be promised hard real-time termination; overrun is failure/unknown, not release. Preserve the selected terminal reason if a later marker or command arrives.

Whole-run wall timeout30seconds is independent of the fixed0.11-second virtual observation. Cancellation leaves firmwareVerdict unknown unless verified observations already exist; it never changes known failure to PASS. Missing capture is `RTL_RESULT_MISSING`, malformed/over-limit capture is `RTL_RESULT_INVALID`. Public process return codes are unavailable in this lane; build/test CLI command exit statuses remain separately recorded. Startup, runtime, firmware assessment, cleanup and integrity fields remain independently visible.

## 8. Hardware behavior, clocks, and results

Reference registers: ID0x58565254; operand A/B; START and IRQ-enable control; BUSY/DONE status; result; pending interrupt cleared by W1C. The computation snapshots operands on START, ignores START while busy, completes after eight subsequent RTL rising edges, and gives completion precedence over simultaneous W1C. The initial firmware checks wraparound addition0xffffffff+2=1, then interrupt-driven addition0x12345678+0x11111111=0x23456789.

Positive expected observations after the two requested intervals: mailbox verdict0x600d600d, IRQ count1, stage8, mailboxResult0x23456789, ipResult0x23456789, ipStatus2, pending0. Disconnected-IRQ negative expectations: verdict0xbad00008, IRQ count0, stage6, mailboxResult1, ipResult0x23456789, ipStatus2, pending1. The mailbox still contains the earlier polling result1 because failure occurs before the second result is copied from the IP. These negative expectations follow from the source; M0 must verify the newly added second negative observation interval. A negative test has `firmwareVerdict: fail` and `caseAssessment: pass` only when the specified failure signature is fully observed. Unexpected failure signatures fail the test. This distinction must be visible in the UI, exported record and test assertions.

A full run result uses schema `xverse.hardware-result/1.0` and contains:

- runId, snapshotId, provider/contract versions, planDigest and inputSemanticDigest as different fields;
- original source IDs for Maestro lifecycle and provider hardware evidence, capture/file digests, current integrity and completeness;
- caseId, expectedOutcome, firmwareVerdict(`pass|fail|unknown`), caseAssessment(`pass|fail|indeterminate|error`), raw mailbox observations and reason codes;
- execution state from Maestro, observed child state, explicitly unavailable process exit code, cleanup(`released|failed|unknown`), and terminal/error reason;
- exact source/build/tool/firmware/model/installation identities, with private paths omitted;
- clocks, trace status and explicit limitations.

Verdict reducer precedence: an invalid/unavailable original capture gives `indeterminate` (or `error` for decoding failure), never PASS; a complete mismatching expected observation gives `fail`; exact observations give `pass` for that case. Runtime/cleanup/integrity problems keep delivery acceptance failed even if the last complete firmware observation was PASS. Preserve that observed PASS as a fact, not a global green badge. UI summary presents separate columns rather than collapsing the fields into one boolean.

`requestedVirtualTimeNs` records the cumulative durations requested through the two fixed `RunFor` commands (100000000 and110000000), not a freshly sampled virtual clock or a mapping to RTL cycles. Do not name it an observed timestamp. A source clock reading is absent until the pinned API explicitly supplies one; host observation time and requested virtual duration remain separate. Hardware trace ticks are integer rising-edge counts at1MHz, with local origin/reset semantics recorded. Host times measure acquisition/operation duration only. No CPU IPC/microarchitectural timing, MVE/TrustZone coverage, bus wait/error responses, byte/halfword accesses, arbitrary DMA, cache coherence, multiple clocks, CDC, analog behavior, four-state X/Z propagation, or full SoC signoff is admitted by this reference. Unsupported requested modes produce a preflight diagnostic rather than a renamed approximation.

## 9. Argus, traces, and immutable readback

Keep the original Maestro source at its existing public-service location. Open a second provider-owned Argus root `<runId>.hardware.argus` using public `EvidenceStore`/`EvidenceRun` APIs and the same run ID/compiled plan identity. Assign distinct bounded source IDs lc-<h> and hw-<h>, where h is the first32 lowercase hexadecimal characters of SHA-256 over UTF8 runId and source roles `lifecycle`/`hardware-verification`. The manifest and snapshot retain both `planDigest` and `inputSemanticDigest`; do not conflate Studio input semantics with Argus's compiled-plan identity field.

The provider hardware writer records raw capture file identity and a bounded event describing available capture/artifact state, then finalizes only after the source bytes are settled. `record_artifact` indexes a file already safely placed inside that evidence root; it does not create or validate a VCD. Use `EvidenceStore.read_run` and `read_records` plus the manifest's original artifact digests for readback. A typed Studio reader interprets only `xverse.hardware-result/1.0` under this admitted provider/contract. Do not teach the generic reference JSONL reader to accept arbitrary hardware formats or fabricate native X-COM envelopes.

Add a read-only `/api/v1/runs/{runId}/hardware-result` projection. The existing `/platform` path continues to show Maestro lifecycle evidence through `PlatformEvidenceBinding`; the hardware projection is explicitly a second source with its own integrity. Historical readback uses frozen binding/provenance and retained files, not today's installed simulator. If tools are removed, historical evidence remains readable; if files change, retain original report and show invalid/unavailable current integrity. Restart may read results without re-enrolling or reactivating artifacts.

M1 records `capture.json` plus immutable `provenance.json` under the hardware Argus source. The closed provenance contract in contracts/provenance.schema.json retains provider/version/implementation identity, portable build/source receipts, installed tool closure identity and declared/observed clocks. HardwareResult references and projects these retained original bytes; removal of the installation cannot erase historical provenance. Its clock projection distinguishes configured1MHz IP and100MIPS CPU model from observed host elapsed time and requested virtual intervals. No waveform is promised in M1. M2 adds Verilator VCD for a fixed public signal set (clock/reset, APB address/control/data, IRQ, busy/done/result). Trace is opt-in and disabled by default. Bound it to8MiB and110000 rising edges; stop writing before exceeding either limit and record truncation/reason/last captured tick. Use the pinned VerilatedVcdFile virtual write sink through VerilatedVcdC to enforce the byte bound before a write; do not merely truncate a large file afterward. Trace origin is local model construction, cycle0 before the first rising edge, and reset edges are included. Count every model rising edge including initial asserted/released reset ticks; this is not a mapping from requested virtual duration. Record domain, origin, reset inclusion and tick meaning, and null for an unavailable observed tick. HAL capture continues if optional waveform fills; a requested waveform's coverage is partial, and waveform-dependent claims remain indeterminate. All trace callbacks must be bounded and checked; the implementation measures whether they affect wall throughput without claiming unchanged simulation performance.

The M2 fixed script closes tracing after the second snapshot through reference-wrapper sideband write offset0xfc/value0x58565443. The trace-enabled adapter intercepts this exact pair before APB::write without advancing RTL; it is not a DUT register or firmware oracle. Trace-off behavior and other reserved writes stay unchanged. Trusted environment/config/status, exact signal set and bounded sink protocol are specified in contracts/runtime-and-evidence.md. The Studio viewer shows trace metadata, coverage and a download link; no VCD execution, embedded HTML, external tool launch or full waveform editor is required. GET `/api/v1/runs/{runId}/hardware-artifacts/{artifactId}` resolves a fixed manifest entry under the owned evidence root, rechecks its digest and streams at most8MiB with attachment content disposition and a fixed media type. IDs never become arbitrary filesystem selectors. Project/evidence exports exclude firmware/native code/private source by default. Download of an explicitly selected safe waveform is a distinct user action.

Hardware run results and import/comparison views <=64KiB, capture<=16KiB, provider event stream<=128events and1MiB, metadata artifacts<=1.25MiB aggregate, and optional VCD<=8MiB separately, external evidence<=4MiB raw and one canonical case with two phases. One active run; at most128 durable execution claims per public service root (including completed runs),128 retained external imports and128 comparisons per data root. Preflight and start recheck remaining claim capacity and refuse the129th claim as RTL_RUN_ROOT_FULL. Restart/recovery does not restore capacity. No automatic deletion or rotation bypasses that cap; future archival needs a separate reviewed ownership/history contract. The UI reports remaining execution capacity separately from active-run capacity. Refuse new import at the cap without deleting older evidence. Existing workspace retention remains explicit; the new collections/files must be included in backup/restore and protected while a run owns them. No new SQL tables: use existing `Store` records with versioned kinds `hardwareEvidenceImport` and `hardwareComparison`; hardware run projections are derived, not a second authoritative run database.

## 10. Studio workflow, APIs, and comparison

### First functional flow (M1)

1. User opens existing Studio and selects **M55 + RTL reference** from its catalog. The static blueprint creates ordinary JSON XDL plus the RTL-verification Profile, fixed reference contract and explicit unresolved artifact tokens. Without enrollment it stays inspectable and cannot pass execution admission.
2. The hardware panel reads the actual enrolled inventory from the existing capabilities projection. **Apply enrolled build** previews one complete firmware/model/receipt tuple, case and trace choice, then saves the two affected source documents with current revisions as specified in contracts/enrollment-authoring.md. It shows verified original receipt/provenance, M55 identity, memory map, IRQ0, clock, and two case choices before a run. Unsupported fields are read-only with a reason; unknown profile content and unsaved source drafts are preserved.
3. Preflight shows model validity, provider availability/host, artifact identity, runtime ownership/capacity, expected clocks, and evidence capability separately. Missing enrollment gives a concrete “Enroll the reference bundle on this host” diagnostic and documented native command.
4. Start uses existing preflight/run APIs and controls. The panel shows startup/running state and virtual observation budget; closing the browser does not own or stop the process.
5. Results show expected outcome, firmware outcome, case assessment, register values, IRQ count, stage, cleanup and source integrity. An expected failure displays **“Expected IRQ failure detected”**, with the firmware FAIL still visible.
6. Frozen inputs and original evidence remain selectable after completion/reload. Stop/cancel is accessible by keyboard and uses backend enforcement; a lost SSE connection recovers through existing resync without duplicate execution.

Use existing `DeploymentComposer`, `PreflightReview`, `RunControls`, `ResultsView`, `FrozenInputs`, `PlatformViews` and comparison workspace. Add focused hardware panels wired through admitted contract capabilities; do not fork shared navigation into a second application. Display reference limitations beside readiness/results, not as implementation jargon in the normal action labels.

### Additive endpoints

Existing `/api/v1/projects/{projectId}/preflights`, `/runs`, command/operations/events/resync and frozen-input flows remain authoritative. Only add:

| Route | Semantics |
| --- | --- |
| GET `/api/v1/providers/renode.verilator/enrollments/{enrollmentId}/artifacts/{artifactKind}?enrollmentSetDigest=<Digest>` | M1: read only the original enrolled build receipt or source provenance, exact bounded base64 JSON envelope; no executable artifact, trust file or host path. Closed descriptor/response contract in enrollment-authoring.md. |
| GET `/api/v1/runs/{runId}/hardware-result` | Read-only verified hardware projection,64KiB maximum; unsupported provider404, invalid source409, unsupported schema422. |
| GET `/api/v1/runs/{runId}/hardware-artifacts/{artifactId}` | Bounded verified attachment; no arbitrary path, MIME or code preview. |
| POST `/api/v1/hardware-evidence/imports` | M2: inert bounded external JSON+original bytes import; idempotency key required. |
| GET `/api/v1/hardware-evidence/imports` and `/{bundleId}` | Paginated retained source metadata and current integrity; never execution. |
| POST `/api/v1/hardware-comparisons` | M2: compare one run and one external source under the functional contract below; idempotency key required. |
| GET `/api/v1/hardware-comparisons/{comparisonId}` | Recheck both source identities/integrity before deriving the immutable comparison view. |

Use existing authentication/CSRF/origin/host checks, `Problem` diagnostics, `Store.idempotent`, bounded request models, generated OpenAPI/TypeScript contracts, and cursor conventions. Do not put simulator commands, host paths or permits in HTTP bodies. API schema uses strict extra-forbidden objects, canonical digest strings, bounded names, and decimal-string ticks to avoid JavaScript precision loss. Store retains original normalized request and hash; subsequent source corruption downgrades availability and cannot rewrite history. Enrollment original-member responses have their own1,400,000-byte envelope bound; the64KiB hardware-result/import/comparison-view bound does not truncate that endpoint.

### External Palladium evidence and functional comparison (M2)

There is no supplied Palladium export file or known vendor report grammar. Therefore the admitted importer accepts **only an explicit normalized JSON adapter report with original bytes**, not a claim to understand every Palladium log. Input has `schemaVersion: xverse.external-hardware-result/1.0`, producer `palladium` or `other`, original filename (basename only), rawBase64<=4MiB decoded, rawSha256, normalization description/version, user-supplied tool/configuration identity, HAL/RTL/build/configuration/test-case identities, and the two fixed phase records. Each import has exactly one canonical caseId and exactly two phase records (after-run and after-settle) for that same case. Its report-level functionalConfigDigest includes that case and IRQ configuration. Renamed or multi-case imports are rejected; separate reports represent the two reference cases. Each record contains caseId, explicit phase, the seven raw unsigned32-bit fields or null, firmwareVerdict, completeness, clock and unknowns. The admitted expected signature and caseAssessment are derived from the fixed reference oracle, never supplied as an override by the report. Require original bytes and recompute their SHA; the normalizer's semantic mapping is an explicit supplied assertion unless a separately verified adapter is installed. UI labels it **“Imported, user-normalized evidence”**. File integrity does not attest that Palladium produced the data or that a manually supplied mapping is correct.

Comparison is exact equality only for admitted unsigned32-bit functional fields (`ipResult`, `mailboxResult`, `ipStatus`, `irqCount`, `stage`, `pending`, `verdictWord`) and firmware outcome. The external field is named firmwareVerdict (pass/fail/unknown), never a generic outcome or expected-negative caseAssessment. An unknown firmware verdict produces indeterminate comparison; equal expected-negative signatures compare equal while firmware failure remains visible on both sides. A mapping names runCaseId, externalCaseId and phase (after-run or after-settle); each selected field comes from that exact phase. There is no result alias or implicit latest-snapshot choice. Require a selected explicit case mapping, matching firmware/RTL/config/test identities, reset/bus/IRQ conditions, complete source coverage and verified byte integrity. Distinct toolchain/model artifacts are recorded, not required byte-equal across simulators; compare a declared RTL source identity and firmware ELF identity instead. Missing/unknown compatibility facts yield indeterminate. Confirmed incompatible identities/conditions yield incompatible only when original source integrity is valid. A missing value is never zero, wildcard or match. A compatible field mismatch yields `different`; all selected fields matching yields `equal-for-selected-functional-fields`, with the user-normalization qualification retained. No cross-clock timing, throughput, cycle parity, unobserved event order, or blanket Palladium equivalence is computed. VCD is an artifact, not the comparison oracle.

Comparison decision order is normative:

| Condition, in precedence order | Result |
| --- | --- |
| Malformed request, unsupported schema/field or selected timing comparison | Reject422; no comparison record |
| Invalid/unavailable source integrity, missing identity or required selected observation, or incomplete coverage | Retain indeterminate with reason codes |
| Verified explicit mismatch of contract, case identity, firmware ELF, RTL closure, or functional CPU/bus/reset/IRQ/clock configuration | Retain incompatible |
| Compatible complete sources with any selected scalar or firmware outcome difference | Retain different |
| Compatible complete sources with all selected scalars and firmware outcome equal | Retain equal-for-selected-functional-fields |

Different observed clock domains, units or origins do not block a value-only functional comparison; timing remains not-evaluated. A different configured IP frequency is a functional-configuration mismatch and therefore incompatible. There is no cross-simulator alignment, and normalized source authenticity remains a user-supplied assertion even when values match.

The closed durable record/API projection and concrete synthetic examples are in contracts/comparison-result.md and comparison-result.schema.json. The generic Studio numeric comparison admission remains unchanged; add this typed hardware comparison branch rather than relabeling the provider as `studio.reference`. Tests use clearly named synthetic external fixtures and prove parser/comparison behavior only. Live comparison to the user's Palladium run remains NOT_RUN until real evidence is supplied and its normalization reviewed under M3.

The import's closed request, immutable original record, private storage wrapper, current detail/POST view and bounded list page are defined in contracts/import-result.md and import-result.schema.json. Original values remain under `record`; current source integrity and availability are recomputed under `current`, including identical idempotent retries. The comparison reads original pins from that record and current admission from that projection. It must not mistake a previously valid POST response for current source integrity.

## 11. Detailed Implementation Plan

### Milestones and stable checkpoints

| Milestone | Deliverable and exit condition | Model guidance |
| --- | --- | --- |
| M0 — reconcile and prove | Isolated paired branches, fixture port, build/package receipt, no-listener direct Renode capture verified; no Studio execution claim yet. | Astra/high for source/ownership design; Sol/high for bounded port and checks. |
| M1 — Studio vertical slice | Actual browser→backend→public Maestro→Renode+RTL→Argus→browser positive and negative cases, stop/readback, exact evidence. Studio is mandatory here. | Sol/high for file-scoped tasks; Astra/high for lifecycle/evidence review. |
| M2 — diagnostic and comparison tools | Bounded optional VCD, immutable artifacts, inert external import, typed functional comparison, frozen rerun and retained regression checks. | Sol/high; escalate only unresolved timing/ownership/contract issues. |
| M3 — public then user IP/HAL | M3a admits public GPIO then UART from the source-inspected annex; M3b admits the user target and selected Palladium comparison. Each needs its own contract; only M3b is blocked on private target inputs. | Astra/high for bus/IRQ/ABI differences, then Sol/high implementation. |

No token prices, speed benchmarks, or model switches are implied by these recommendations. Terra is appropriate for browser visual/interaction review after functional evidence exists; Luna can check bounded document consistency, not decide lifecycle or bus correctness.

### Task ownership and order

Dependencies are strict; `[P]` tasks may run in parallel only with disjoint file ownership. All implementation tasks start unchecked. A milestone ends with a source candidate, affected tests, separate read-only review, repairs as a successor candidate, and repeated affected verification. User acceptance is required before main integration, not after every routine file edit.

| Task | Exact work and owner | Depends on | Done means |
| --- | --- | --- | --- |
| RV-T001 | Platform owner inventories paired pins/rules/locks, isolates branches, records missing constitution and frozen Windows lane. | — | RV-AC01 plus documented baseline regression commands. |
| RV-T002 | Platform owner ports enumerated reference files, renames references to024, captures original/successor hashes and reproduces standalone tests. | RV-T001 | Existing6RTL+2firmware cases on successor, no old022 collision. |
| RV-T003 | Platform owner freezes schema/blueprint contract and source-derived reset/IRQ constants; Studio owner registers same schema. | RV-T002 | RV-AC02/03/07; no unresolved executable field. |
| RV-T004 | Platform owner adds package receipt and direct no-listener capture templates; qualifies the direct apphost with exact current outputs. | RV-T003 | RV-AC04/06 and direct-child admission proof. |
| STV-T001 [P] | Studio owner adds blueprint/profile binding and hardware configuration panel using the canonical schema. | RV-T003 | Static workflow, semantic-equivalent edit/source behavior; not live acceptance. |
| STV-T002 | Studio provider owner adds host enrollment, hash/ISA/artifact readiness and launcher options. | RV-T004 | RV-AC04/05/09. |
| STV-T003 | Studio provider owner maps frozen XDL to public preparation/lifecycle/host permit and installs descriptor. | STV-T002 | Public preparation and stale/admission failure tests. |
| STV-T004 | Studio provider owner implements persistent backend owner, native dispatch/observe/cleanup and source capture. | STV-T003 | RV-AC06/10/11 on actual Renode. |
| STV-T006 | Evidence owner implements separate public hardware Argus writer/reader and result reducer/API. | STV-T003; runtime verification after STV-T004 | RV-AC12/13/14/15. |
| STV-T005 | UI owner integrates real start/stop/results/frozen inputs and live browser tests. | STV-T001, STV-T004, STV-T006 | RV-AC08; M1 cannot close without this task. |
| RV-T005 [P] | Platform owner adds opt-in bounded VCD and updated package identity; default reference still trace-off. | M1 | RV-AC16. |
| STV-T007 | Evidence/UI owner adds safe artifact download and trace coverage panel, backup/retention support. | RV-T005 | RV-AC17/18. |
| STV-T008 [P] | Evidence/UI owner adds normalized external import and typed functional comparison/API/panel. | M1 | RV-AC19/20/21, labeled synthetic tests. |
| STV-T009 | Studio provider owner enables frozen rerun only after new-id/fresh-admission/ownership rules pass. | M1 | RV-AC18; no reuse of execution permit or child handle. |
| STV-T010 | Review/QA owner verifies affected Linux/Autoverse regressions and real browser candidate, updates002 traceability. | STV-T007/08/09 | RV-AC22/23 with no Windows execution. |
| RV-T006 | Platform owner assembles exact-pair evidence/review/maintenance handoff and requests user acceptance of that candidate. | STV-T010 | RV-AC23; no self-acceptance or auto-merge. |
| RV-T007 | Target owner admits public GPIO/UART via M3a annex, then obtains private intake packet for M3b and reviews each additive contract/allowlist. | M2; user inputs only for M3b | RV-AC24; no public or private target activates under the reference-only profile. |

### File boundary and logic allocation

`implementation-files.json` is the exact M0–M2 code/test allowlist. It enumerates repository-relative paths, action, task, and reason; no production directory glob authorizes adjacent refactoring. The only variable-name globs are generated evidence/build outputs. The current deliverable changes specification/design files only.

Platform modifications are confined to the reference example, a new `xdl/profiles/rtl-verification-v1.schema.json`, its profile README/tests, and024 records. No changes to generic Maestro runtime/process ownership, X-COM core or existing022/023 are designed. If public APIs cannot support the admitted contract, stop that affected task with the exact missing API; amend/review the architecture before adding platform internals.

Studio additions use `providers/renode_verilator/{__init__,adapter,installation,enrollment,preparation,owner,execution,evidence}.py`; `blueprints/rtl_cosim.py`; `hardware_verification/{__init__,models,reader,exchange,comparison}.py`; `api/hardware_verification.py`; focused hardware frontend panels/styles and the named tests. Modifications to launcher, XDL schema registry, profile registry, blueprint discovery, generic capability-aware view registration, generated contracts and backup/retention inventories are explicitly enumerated. Existing generic run control dispatch should need no domain-specific conditional. File changes outside the allowlist require a recorded plan amendment and affected review before implementation, not opportunistic cleanup.

Commit by stable milestone/task. Each commit records requirements/tests affected, source pin and meaningful limitations. Do not commit private bundles, generated native binaries, build caches, actual user HAL/IP, or absolute host installation paths. Product dependencies stay pinned to the implementation SDK candidate; update the existing pyproject/lock/compatibility/PLATFORM_REVISION together only when the successor SDK includes the profile/fixture required by Studio, and record its exact SHA in evidence.

## 12. Verification and evidence requirements

| Case | Required proof |
| --- | --- |
| RV-AC01 | Correct pair/branch/feature inventory; baseline user changes preserved; original reference hash manifest; no022 collision. |
| RV-AC02 | Same authored XDL bytes compile identically from UI/CLI; layout-only edit does not change executable identity. |
| RV-AC03 | Unknown fields/profile version, extra runtime element, different bus width/wait/error mode, clock/reset or arbitrary command/path are rejected before launch. |
| RV-AC04 | Registration/import alone creates no process or downloads; wrong/truncated/symlinked/mutated bundle rejected; wrong ELF/model hash cannot enroll. Descriptor exposes only actual independently admitted tuples; pre-run receipt/provenance reads preserve original verified bytes and refuse executable/host-path reads. |
| RV-AC05 | Artifact/tool/profile/provider mutation after preflight invalidates start; expired TTL rejects; static validity alone cannot start. No-enrollment, stale-set, mixed/forged tuple and unsupported per-build trace selection refuse before native acquisition. |
| RV-AC06 | Real direct Renode positive capture has both stable PASS snapshots; disconnected IRQ gives expected FAIL signature with real RTL result and pending IRQ; no synthesized observations. |
| RV-AC07 | Retained RTL tests cover reset, read-only/invalid access, wraparound, operand snapshot, busy START and W1C/completion ordering; only supported32-bit aligned accesses admitted. |
| RV-AC08 | Actual browser creates the inspectable unresolved blueprint, applies a verified complete tuple, inspects original receipts, preflights, starts, observes both cases, stops, reloads retained result and keyboard-operates controls. Verify Deployment/Scenario revision chaining, draft preservation, partial-save/reload recovery, concurrent-tab conflicts and late responses; screenshot alone is insufficient. |
| RV-AC09 | One active run, cumulative claim128 accepted/129 refused without root rotation, duplicate identical start idempotent, changed body conflicts, lost acknowledgement/reconnect does not start again. |
| RV-AC10 | Normal completion keeps child alive until public stop; stop/cancel before/after readiness releases the actual child within the cooperative budget. Measure verified provider receipt-to-release and separately client request-to-terminal; test delayed command publication after HTTP acceptance, delayed readiness, capture/observe/stop races and unexpected exit immediately after capture. Timeout/unknown cannot PASS; no runtime descendants/listeners remain. |
| RV-AC11 | Missing pidfd, live backend/dead task, lost owner, SIGTERM-ignoring child, missing cleanup and stale recovery stay unknown/fenced; no signal-by-PID/name. |
| RV-AC12 | Two actual public Argus sources share correct run/plan but retain distinct source IDs; exact hardware annotations use no unresolved correlation/causation and finalize/read as complete; separate input semantic digest survives UI/export. |
| RV-AC13 | Tampered capture/manifest/artifact, truncated event stream and missing source downgrade integrity; no private Maestro writer imported. |
| RV-AC14 | Unexpected child exit, unavailable public exit code, missing result, malformed JSON, known firmware failure, unexpected negative signature and cleanup-unknown remain distinct and never global PASS. |
| RV-AC15 | Requested virtual durations, measured IP cycles and host clocks display distinct semantics/units/origins; missing mapping prevents timing comparison; large ticks preserve exact decimal strings. |
| RV-AC16 | VCD off by default; real bounded trace with selected signals; byte/cycle cap yields explicit partial coverage without fabricated samples. |
| RV-AC17 | Artifact path traversal/symlink/over-limit/type spoofing rejected; hash rechecked; private source/code/path not exported; backup/restore includes new retained records. |
| RV-AC18 | Tools absent but original completed evidence readable; replay inert; rerun creates new ID/current permit and rejects changed/missing original artifacts. |
| RV-AC19 | Synthetic normalized external report and original bytes retained; raw hash validated; UI preserves user-normalized provenance and producer assertion. |
| RV-AC20 | Oversize/malformed/unknown-version/duplicate-key/nonfinite/traversal imports reject; import does not execute code; missing normalized semantics stays unsupported. Closed storage/detail/list shapes preserve immutable original assessment and recompute current integrity on GET and identical idempotent retry, including missing/changed files and corrupt records. |
| RV-AC21 | Equal selected fields, differing field, mismatched case/firmware/RTL/config, missing value, incomplete evidence and different configured clock, differing observed clock domains, unknown firmware verdict and the equal expected-negative case give the exact statuses in §10. |
| RV-AC22 | Run only the exact node selection/exclusions in contracts/linux-regression-selection.md. Affected existing Linux provider/preflight/ownership/evidence/comparison/Autoverse contract suites remain passing at the exact pair; current live Autoverse evidence required only for touched integration behavior and available authorized environment; absence stays NOT_RUN. No Windows work. |
| RV-AC23 | Candidate SHAs, dirty state, exact argv/environment/tool identities/exit status/logs/hashes, review findings and repair verification retained; user accepts exact pair before merge. |
| RV-AC24 | Actual-IP packet completeness checked, unsupported bus/ISA/features diagnosed, new target remains blocked until its contract and real tests exist. |

Run the selected existing tests named in `sources.md` plus the new files in the allowlist. Do not blanket-run a suite that includes frozen Windows policy tests; select documented Linux cases explicitly. Use the pinned environment's repository commands for pytest, contract generation, TypeScript check/build and Playwright. Record actual argv in the evidence receipt rather than inventing a pass from this task list. A missing tool, unavailable live environment, skip, mock or screenshot is NOT_RUN/blocked, not acceptance. Tests must exercise real semantics and failure boundaries, not merely mirror implementation branches.

Evidence manifest schema1.0 must include repository SHAs and dirty diff digest; requirement/task/case IDs; invocation argument array, working-directory role, allowed nonsecret environment identity, tool version/executable hashes, timestamps, timeout/cancel status, exit status, stdout/stderr file digests and source/artifact hashes; browser test trace and actual run IDs; reviewer findings and disposition. Portable copies replace host prefixes under a documented transformation and retain both original and sanitized hashes. A docs-only successor may reference the executed source hash only after proving code/source unchanged; it is not a new execution.

## 13. Risks, compatibility, maintenance, and rollout

The primary risk is validating a convenient surrogate instead of the user's actual hardware path. Mitigate by keeping reference and real-IP gates separate, preserving the negative IRQ test, requiring actual RTL/native execution, and mapping each accepted parameter to the effective runtime. Instruction-set model coverage and firmware startup/memory assumptions remain target facts for M3, not assumptions from the CPU name.

The second risk is turning a working command-line prototype into an unowned process hierarchy. The single-apphost design avoids that change; public pidfd behavior and unknown cleanup remain explicit. If the admitted Renode build launches a helper process, the direct-child gate fails and this design needs a reviewed containment extension before Studio activation. Do not reuse the standalone runner's process-group mechanism as if Maestro already supports it.

The third risk is misleading evidence: late failures, expected-negative PASS presentation, cross-clock plots and imported result authenticity. The two-time capture, separate result axes, dual Argus sources, bounded readers and qualified normalized comparisons address these independently. No current UI field is promoted from “recorded” to “assessed” merely because a process ended.

Profile/API changes are additive. Existing projects/providers/evidence schemas remain readable; unsupported new profile content remains unresolved in an older Studio. No implicit database migration is required for generic Store records, but backup/restore/retention inventories and format version checks must include the new owned roots. Update generated API contracts with their current script, never hand-edit types to conceal server/client mismatch. Do not relax existing comparison admission or authentication to admit the new source.

Rollout uses an opt-in native launcher enrollment; without it the blueprint is inspectable but its provider unavailable with remediation. Rollback disables that enrollment and returns Studio to its original capabilities while preserving completed evidence. Refuse rollback/shutdown cleanup claims when an owned run remains unresolved. Removing provider code cannot delete historical facts or grant permission to retire unknown claims. New package versions create new installation identity; historical reader support is versioned independently of current execution admission.

No schedule, speedup, maximum DUT gate count, full ISA support, or platform parity is promised. M0 measures actual build/run behavior on the user's selected host; future capacity work starts from those measurements. Freeze optional additions when the M0–M2 contract is satisfied; do not grow a waveform editor, FPGA service, cloud scheduler, LLM runtime agent, or alternate configuration DSL as part of this implementation.

### REF-002 disposition

REF-002 is the System Architectural Design Specification (SADS), identified as `XVerse_System_Architecture_Design_v0.1.docx` in SDK `docs/architecture/REFERENCE_REGISTER.md`. Its public allocation index is `docs/architecture/SADS_REQUIREMENTS_TRACEABILITY.md`, with machine-readable register `docs/architecture/sads-requirements-traceability.json`; `sources.md` §7/SRC-07 records the document identity and unavailable normative-text status. That register at SDK7e6 supplies identifiers and owners, not the normative requirement text. The referenced DOCX has not been supplied here; source hash is recorded in `sources.md`. Relevant allocation families include modeling0031–0055, orchestration0056–0115 (0104/0105 absent), runtime0116–0138, Studio0159–0178, observability0179–0197, results0198–0215, security0216–0235, extensibility0236–0250, time0251–0264 and recovery0265–0279. Each existing allocation remains allocated to its existing owner; per-ID applicability/satisfaction for this feature remains `needs_clarification` until the normative text is inspected. XVE-SYS-0044 retains its existing unresolved status. No range or source inspection is claimed satisfied by this plan or reference run.

## 14. Public-IP admission, real-IP intake and M3 stop conditions

M0–M2 proceed using the owned reference. The user asked whether open RTL projects can validate the solution. M3a therefore admits public PULP GPIO first and UART next, as specified in public-rtl-validation.md, before M3b uses the user target. Source inspection is available for these public candidates, but their integration has not run; M3a requires its own reviewed bus/reset/IRQ/source-closure contract and write allowlist. It is not silently admitted by the reference-only profile. Only M3b requires the user's actual artifacts:

| Needed input | Why it changes the admitted contract |
| --- | --- |
| Bus/protocol, revision, data/address width, wait/error/burst behavior | APB3 reference cannot establish AHB/AXI/AXI-Lite/DMA support. |
| RTL top, ordered source closure, includes/defines, clocks/resets and dependencies | Verilator model build and signal/bus wrapper must match the actual IP; source licenses remain with the user. |
| Base address/aperture, registers, interrupt wiring/polarity/acknowledgement | HAL access and exception behavior depend on the actual SoC map. |
| Firmware ELF and permitted startup/linker/HAL/test sources | Loading/reference mailbox assumptions may differ; no recompile-as-host substitution. |
| Required M55 ISA/security/vector/FPU/TCM/cache features | A CPU model name is insufficient proof of a needed feature. |
| Test case IDs, expected values/event order and timeouts | Defines the actual functional oracle; test harness changes must be explicit. |
| Selected Palladium result files, exact test/configuration/source identities | Enables reviewed normalization and comparison of the same experiment. |

If a supplied target exactly matches the admitted reference contract and its source/artifact identities are separately reviewed, M3b may define a new named fixture contract without changing generic Studio. Otherwise document the mismatch and propose a bounded v2 adapter contract. Do not infer values from a screenshot or invent a board description. No remaining M3b uncertainty blocks preparing or implementing the reference Studio lane or inspecting public targets. M3a source facts do not establish runtime pass or extend the M0–M2 implementation-ready scope.

## 15. EGM review and Codex handoff

This package uses a **configured EGM review loop**, not a claim that all interactive upstream draft checkpoints or the five-stage default review were executed. Author the complete reviewable design, then run fresh-context comprehension, design-critic and implementation-readiness reviewers against immutable document hashes. Use official upstream personas/standards at the pinned EGM revision and host `fork_turns: none`. The comprehension reviewer receives this document alone plus its persona; other reviewers receive the exact selected baseline/source list. They do not receive prior conversation, private author reasoning, or remembered answers that the document must supply.

Reviewers are read-only with respect to the design and production code. They write findings with stable IDs, severity Blocker/Major/Nit, scope, evidence and repair recommendation. Store their original reports before repairs. Missing required reads or failed reviewer execution is incomplete, not clean; retry once, then report the blocker. A clean round has no unsettled Blocker/Major. Seek two consecutive clean rounds with fresh reviewers, at most five total; do not call a one-pass review convergence. At the cap, deliver the unresolved list and ready subset explicitly. Shared files and host instruction injection remain possible; fresh conversation context is verified by the native spawn setting, not a claim of filesystem/memory isolation.

`START_HERE.md` and `CODEX_PROMPT.md` are the entry points. They instruct Codex to read this design, the exact baselines/rules, contracts, allowlist, tasks, acceptance and review status; create isolated implementation branches; execute M0–M2 in dependency order; maintain bidirectional traceability; and retain user acceptance before main integration. The EGM method is a design/review workflow, not an AI dependency inside X-Verse runtime. No plugin installation is required merely to read the plan; native EGM review requires the real persona bundle and fresh subagent support, not simulated reviewers.
