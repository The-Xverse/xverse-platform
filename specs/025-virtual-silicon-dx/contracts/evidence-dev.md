# Contract — developer-lane evidence, the `xverse.dx-session/1.0` projection and generic run surfaces

Status: PLANNED. Requirements: DX-FR-009, DX-FR-011, DX-FR-001. Tasks: DX-T004 (projection route, `project_session`, status route), DX-T006 (writer, live state, owner and root fields), DX-T008 (UI only; no backend change). Acceptance: DX-AC05, DX-AC12, DX-AC13, DX-AC14. Schema: [`debug-readiness.schema.json`](debug-readiness.schema.json).

## 1. Sources
`<RR>` = `<data-root>/platform-runtime/renode.verilator.dev/<runtimeRootName>` — the per-launch root of the run (`runtime-roots.md`).

| Source | Location | Writer | ID |
| --- | --- | --- | --- |
| Lifecycle | `<RR>/service/<runId>.argus` | public Maestro service only | `lc-<h>` |
| Developer observation | `<RR>/<runId>.dx.argus` | `DevEvidenceWriter` via public `EvidenceStore.open_run` / `EvidenceRun.append_event` / `record_artifact` / `finalize` | `dx-<h>` |

`h` = first 32 hex of SHA-256 over UTF-8 `runId`. The run record stores `dxRuntimeRootName` (from `run_metadata`) so history finds the source after the operator switches roots. No private Maestro writer is used.

## 2. Retained files (`record_artifact`)

| File | Content | Max |
| --- | --- | --- |
| `dx-observation.json` | verified `observation.json` bytes, unchanged | 4 KiB |
| `dx-session-log.txt` | the session script's bounded diagnostic log (`debug-session.md` §6.2) | 64 KiB |
| `dx-provenance.json` | `xverse.dx-provenance/1.0`: `{runId, snapshotId, planDigest, inputSemanticDigest, installationDigest, implementationDigest, policyDigest, runtimeRootName, firmware:{admissionId, sha256, sizeBytes, source}, hdk:{hdkId, version, manifestDigest, modelSha256, derivedFrom}, runtime:{renodeVersion, archiveSha256, apphostSha256, closureDigest}, sandbox:{bwrapSha256}, generatedScriptDigest, launchDigest, sessionLogDigest, sessionKind, sessionParameters, mmioPolicy, studioBaseline, clocks:{host:{domain:"host-monotonic-elapsed", unit:"ns", origin:"backend-task-entry", readyNs, endNs}, virtual:{requestedNs|null, observed:false}, rtl:{configuredHz:1000000, observed:false}}, debuggerCommandStream:"not-captured", limitations}` | 64 KiB |

Field sources: `generatedScriptDigest` = `H(C(xverse.rtl-dev-generated-scripts/1.0 manifest of run.resc, session.py))` frozen at `cpu-prepare`; `launchDigest` = `FixedProcessInstallation.installation_digest` of the launch; `hdk.derivedFrom` = the enrolled manifest's `derivedFrom`; `policyDigest`/`hdkTrustBytesDigest` = values frozen in the run's effective configuration. No absolute path, socket path, secret, ELF/model/script bytes are retained. `studioBaseline` is computed with the existing `providers.renode_verilator.evidence.studio_baseline()` (pure; imported unchanged).

## 3. Events (≤ 120 provider events + 8 reserved)
Extension namespace `io.xverse.dx.session` 1.0; stages in order: `initialized`; `attach-observed` (`{state, sequence, rejected, refusedMmio, unsupported, observedElapsedNs}`, at most 64; afterwards `run-finalized` carries `attachEventsTruncated: true` — a limitation, not an integrity failure); `stop-observed` (`{stopReason, observedElapsedNs}`); `run-finalized` (`{cleanup, reasonCodes}`).

## 4. Projection rules (`GET /api/v1/dx/runs/{runId}/session`)
`evidence.py::project_session(run, snapshot, admission, live, retained)`; `live` = `binding.dx_session_state(runId)` (None when not owned by the current backend), `retained` = `read_retained(data_root, run)`.

| Field | Rule |
| --- | --- |
| `state` | Studio run record (`runs.read`). |
| `cleanup` | Provider truth first: `live.cleanup` while the current backend owns the run; else the retained `run-finalized.cleanup` (`released`/`failed`/`unknown`); else mapped from the run record: `not_started`→`not_started`, `in_progress`→`in-progress`, `complete`→`not-acquired` (Studio wrote `complete` for a dispatch refused before any dev acquisition; no dev evidence exists), `failed`→`failed`, `unknown`→`unknown`. CLI handling: `released` and `not-acquired` are settled (nothing left to clean; `not-acquired` with state `failed` exits 4 `DX_SESSION_FAILED`); `in-progress` and `not_started` keep waiting; `failed`/`unknown` exit 5. |
| `ownerGeneration`, `runtimeRootName` | Run record `dxOwnerGeneration`, `dxRuntimeRootName`. |
| `firmware`, `hdk` | Frozen snapshot + `dxFirmwareAdmission` record (or its tombstone after firmware retention). |
| `readiness.status` | `live.readiness` while active; terminal: `ended` if the run was ever ready (an `initialized` event exists), else `failed` with the first reason code. |
| `debug.requested` | `attach-allowed` (debug) / `none` (run). |
| `debug.observed` | run → `not-applicable`; debug → `live.attach_state` while active (`not-started` before ready, `listening` after ready); terminal → last `attach-observed` state, or `closed` if none. |
| `debug.rejectedConnections`, `debug.refusedMmioReads`, `debug.unsupportedPackets` | live counters, else last retained event values, else 0. |
| `debug.mmioPolicy` | `not-applicable` (run) or the frozen `session.mmioDebuggerReads`. |
| `debug.attach` | non-null only while `readiness == ready` and `observed == listening`. |
| `lease` | `budgetSeconds` from the frozen session; `remainingSeconds` live, null when terminal; `attachTimeoutSeconds` (debug) or null. |
| `stopReason`, `reasonCodes` | live while stopping; terminal from `run-finalized` (plus `DX_EVIDENCE_INVALID` if integrity fails); for a run refused at dispatch (run reason `PROVIDER_TASK_PREPARATION_FAILED`) the dev code from the binding's `dispatch_refusals` (current launch) or `DX_DISPATCH_REFUSED` (earlier launch); for a run whose root was pruned, `DX_RUNTIME_ROOT_PRUNED`. |
| `observation` | `observed` when `dx-observation.json` matches its recorded digest; `integrity-invalid` if it differs; `unavailable` when terminal without one; `pending` while active; `mmio: "not-read"`. |
| `assessment` | always `not_assessed` / `not_assessed`. |
| `evidence.sourceId` | `dx-<h>` (h = first 32 hex of SHA-256 of the run ID) once the writer opened the source, else `null`. |
| `evidence.status` | `pending` while active; `complete` after `run-finalized` was finalized; `incomplete` when terminal without finalization. |
| `evidence.integrity` | `unavailable` when the run's root is absent or listed in `dx/pruned-roots.json`; otherwise `valid` iff `EvidenceStore.read_run` succeeds and artifacts re-hash equal; `invalid` on mismatch; `unavailable` when absent. |
| `limitations` | descriptor limitations + for debug "Commands issued through GDB were not captured; observations reflect state after any developer changes." |

Errors of the route: unknown run ID → 404 `NOT_FOUND` (existing problem shape); run of another provider → 422 `DX_SESSION_UNSUPPORTED`; run retired by the retention service → 404 `NOT_FOUND`; dev provider not installed (formal-only launch) → projection still served from the record and retained files (history), with `live` None. The CLI maps 404 → exit 3 with `DX_SESSION_UNSUPPORTED` only when the server sent that code, else `NOT_FOUND` (exit 3).

Before DX-T006 exists, `live` is always None and only requested/terminal-from-record fields are filled (e.g. a dispatch refused before acquisition shows `readiness failed`). Historical reads touch only the Store and retained files; they work with the dev lane disabled and Renode/HDK absent.

## 5. Generic run surfaces (dispositions)

| Surface (existing) | Dev-run behavior | Verified by |
| --- | --- | --- |
| `GET /api/v1/runs/{id}/hardware-result` | 404 (provider check) | EV-04 |
| Future formal comparison (024 STV-T008) | admits only `renode.verilator` | 024 tests |
| `/api/v1/runs/{id}/evaluations`, `/assessment-support` | unsupported: the dev binding implements no `assessment_context` | XS-01 |
| Campaigns | refused: the dev binding implements no `campaign_documents` | XS-02 |
| `POST /api/v1/comparisons` (generic journal comparison) | existing behavior, unchanged: the per-side `identity` blocks carry no provider or lane field; the lane is visible only in `configuration[field == "providerIdentity"]` (the snapshot's provider descriptor, incl. `providerId` and `evidenceScope`); no firmware verdict or case assessment is produced for a dev side. A cross-lane comparison is therefore readable but not labelled in the identity block — documented limitation; the DX panel shows the lane badge and the CLI does not offer comparisons. | XS-03 asserts exactly this: for a formal-vs-dev comparison, `configuration` contains `providerIdentity` with `status "different"` and the dev side's `providerId == "renode.verilator.dev"`, `evidenceScope == "exploratory_developer"`; the response contains no `firmwareVerdict`/`caseAssessment` key for the dev side; no formal code is changed |
| Annotations | allowed (generic) | — |
| Retention (`/api/v1/retention/plans`) | retires the dev run record and its Studio run directory; `<RR>` sources kept (FR-07) | FR-07 |
| Capability digest | dev descriptor static (`debug-session.md` §2); a dev fence or failed session never makes a formal preflight stale; formal snapshots under `xverse-studio-dx` with the dev lane differ in `capabilityDigest` from those under `xverse-studio` (stated residual, `design.md` §2.3) | XS-06, XS-07 |
| Reruns | disabled (`reruns_enabled = False`) | XS-04 |
| Run export (`POST /api/v1/runs/{runId}/exports` → 202 operation, then `GET /api/v1/exports/{operationId}`; existing) | `report.json.evidenceScope` = the run record's `evidenceScope` (`exploratory_developer`, from the dev descriptor); the bundle contains only the Studio journal, snapshot and run record — dev Argus sources, ELF and model bytes are not included (existing behavior) | XS-05 |

XS-07: record a formal preflight's `capabilityDigest` under (a) `xverse-studio`, (b) `xverse-studio-dx` without `--dx-*`, (c) `xverse-studio-dx` with the dev lane, (d) as (c) after a dev policy edit and restart, (e) as (c) after an HDK change and restart → (a) = (b); (c) = (d) = (e); (a) ≠ (c); the generic comparison of a formal run from (a) with one from (c) shows `capabilityDigest` different and every formal configuration field otherwise equal.

Tests XS-01..XS-07 live in `tests/integration/test_dx_formal_preservation.py`. Neither the dev provider nor the CLI writes any `xverse.hardware-result/1.0`, `xverse.hardware-capture/1.0` or formal trust/receipt object.

## 6. `GET /api/v1/dx/status` (`xverse.dx-status/1.0`, `cli-output.schema.json` `$defs/dxStatus`)
Served by `SDX/api.py` from cached state and read-only file reads (no SDK call, no file hashing, no construction of the formal owner). Field names are those of the schema.

| Field | Source | Without dev provider (no `--dx-*`) / before DX-T006 |
| --- | --- | --- |
| `available`, `unavailableCode` | dev binding present and not an `UnavailableProvider` / its `code` | `false`, `DX_NOT_CONFIGURED` or the enrollment code |
| `installationDigest`, `implementationDigest`, `ownerGeneration` | dev enrollment; `launcherInstanceId` | `null` |
| `runtimeRoot` | `{name, createdAt}` of this launch's root; `roots: {count, keep}` from a directory listing and the policy | `null` |
| `hdk` | `{hdkId, version, manifestDigest, modelSha256, hdkUri, modelUri}` (`hdkUri = urn:xverse:virtual-hdk:<hdkId>:<version>`, `modelUri = urn:xverse:artifact:sha256:<model hex>`) | `null` |
| `policy` | loaded policy limits, `runEnabled`, `debugEnabled`, `allowMmioDebuggerReads`, `runtimeRootsKeep`, `bwrapPath` (the sandbox binary sessions use) | `null` |
| `socketBase` | chosen at enrollment (`debug-session.md` §5) | `null` |
| `sandbox` | bwrap status measured at enrollment (`valid`/`missing`/`changed`) | `null` |
| `activeSessionRunId` | `DevOwner` active run | `null` |
| `devClaims` | `DevOwner.capacity()` `{used, remaining, maximum:128}` | `null` before DX-T006 |
| `ownerState` | `available` / `fenced` (with `ownerCode`) | `null` before DX-T006 |
| `pauseQualification` | `DEV/qualification.PAUSE_QUALIFICATION` | `null` |
| `strandedRuns` | runs (any provider) in state `unknown` (store read) | computed regardless |
| `formalClaims`, `formalPriorClaimsAtLaunch` | read-only count of entries in `<data-root>/platform-runtime/renode.verilator/owner-claims.json` now / at launcher start (file format pinned by CN-06; absent file → 0); `formalPriorClaimsAtLaunch > 0` means the formal lane on this root is fenced for this launch (024 rule) | same |
| `formalDataRoot` | `disposable` with `--formal-disposable-root`, else `retained` | same |
| `firmwareStore` | `{entries, bytes, maxEntries, maxBytes, inboxFiles}` | `null` |
| `localClient` | `{enabled, credentialDirectory, browserSignIn}` (directory path only) | same |
