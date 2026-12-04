# Contract — headless formal regression and JUnit projection (DX4)

Status: PLANNED. Requirement: DX-FR-012. Task: DX-T010 (`SDX/cli/junit.py`, `test` in `SDX/cli/main.py`). Acceptance: DX-AC15, DX-AC16f. Depends on original 024 M2 being delivered; it uses only M1 routes. **Independent of the developer lane:** it needs `xverse-studio-dx` launched with the formal flags (`--renode-root`, `--rtl-reference-bundle`, `--rtl-trust-record`), `--local-client` and `--formal-disposable-root` on a fresh data root (no `--dx-*`). The CLI addresses it with `--data-dir <that root>`. The 024 M2 dependency is a scheduling gate (`design.md` §2.2).

## 0. Preconditions, capacity and CI pattern
**Order of checks (exact):** (1) disposable root; (2) project: `--project ID` as given, else the headless reuse-or-create of §0.1 steps 1–4; (3) one formal preflight of that project (§0.1 step 5 is this preflight): readiness and capacity as below. **Every refusal in (1)–(3) writes the JUnit file** with both cases `<skipped message="NOT_RUN: <code>"/>` and exits with the code's exit (`cli.md` §3.1) — except usage errors (exit 2) and an existing output path.

**Disposable root (first check).** `GET /api/v1/dx/status` must report `formalDataRoot == "disposable"`, which only a launcher started with `--formal-disposable-root` reports; otherwise `test` starts nothing, writes the JUnit file with both cases `<skipped message="NOT_RUN: DX_TEST_ROOT_NOT_DISPOSABLE"/>` and exits 3 `DX_TEST_ROOT_NOT_DISPOSABLE` (stderr: "xverse-dx test consumes formal claims; after the next Studio restart this data root's formal lane is fenced until a formal retirement surface exists (FU-1). Run it only against a disposable data root started with --formal-disposable-root."). Consequence stated for the operator: each invocation consumes up to two of the root's 128 formal claims, and after any restart of that launcher the formal lane on that root refuses runs (`PRIOR_CLAIMS_NOT_RETIRED`); the root is meant to be discarded after the job.

The formal provider's service root holds at most 128 claims for the life of a data root (024; no rotation) and the formal owner fences after any restart until predecessor claims are retired (no formal retirement surface exists in 025, FU-1). In step (3) the CLI runs one formal preflight of the project (`POST /api/v1/projects/{projectId}/preflights` `{"revision": <current>, "providerId": "renode.verilator"}`) and reads the formal readiness facts: unless `resources.status == "available"`, `ownership.status == "available"` and `resources.facts.executionCapacity.remaining ≥ 2`, it starts nothing, writes the JUnit file with both cases `<skipped message="NOT_RUN: <code>"/>` and exits 4 — `DX_TEST_FORMAL_UNAVAILABLE` (blocked or fenced; capacity is then **not** trusted, because a fenced formal owner reports its default capacity) or `DX_TEST_FORMAL_CAPACITY` (available but fewer than 2 claims). An invocation consumes **at most** two formal claims: each case uses a stable start key `dx-test-<16-hex invocation nonce>-<caseId>` reused on transport retries; a start that claimed and then failed still consumed its claim. `test` is therefore meant for a freshly launched data root; the supported CI pattern is a fresh disposable Studio data root per job (formal enrollment + `--local-client` via `xverse-studio-dx`). Side effect control: the CLI records the project's Scenario case leaves before the first case and restores them in a `finally` block with one revision-checked PUT (412 → re-read once; if the leaves were changed by someone else meanwhile, leave them and warn on stderr).

### 0.1 Headless formal project (when `--project` is omitted; only on a disposable root)
When `--project` is omitted, after check (1) the CLI uses only public Studio routes — the same ones the browser panel uses:
1. `GET /api/v1/projects` (all pages): a project named exactly `xverse-dx formal regression` is reused (its suitability is proven by the preflight of step 5); more than one → exit 3 `DX_FORMAL_PROJECT_AMBIGUOUS`.
2. Otherwise `POST /api/v1/projects {"name": "xverse-dx formal regression", "blueprintRef": "m55-rtl-reference"}` → 201 (documents with all six artifact tokens unresolved, case `poll-and-irq`).
3. `GET /api/v1/providers` → descriptor of `renode.verilator` → `hardwareVerification.enrolledBuilds` (CN-06): exactly one build, or the one whose `enrollmentId` equals `--enrollment-id`; none → exit 4 `DX_FORMAL_PROJECT_UNAVAILABLE`; several without `--enrollment-id` → exit 3 `DX_FORMAL_PROJECT_AMBIGUOUS`.
4. For each project document containing a JSON string leaf exactly equal to `{{FIRMWARE_URI}}`, `{{FIRMWARE_DIGEST}}`, `{{MODEL_URI}}`, `{{MODEL_DIGEST}}`, `{{BUILD_RECEIPT_URI}}` or `{{BUILD_RECEIPT_DIGEST}}`: replace each such leaf by the build's `firmwareArtifact.uri/sha256`, `modelArtifact.uri/sha256`, `buildReceipt.uri/sha256` (whole-leaf typed replacement, never text replacement), serialize as `json.dumps(value, indent=2, ensure_ascii=False, allow_nan=False) + "\n"` (the blueprint's `serialize`), and `PUT /api/v1/projects/{id}/documents/{documentId}` `{"format":"json","content":…}` with `If-Match`, chaining revisions (Deployment, then Scenario).
5. = check (3): the formal preflight must be `ready` (and pass the capacity rule); otherwise the refusal of §0 (JUnit file with skipped cases, exit per `cli.md` §3.2).
JU-17 checks that the resulting documents equal `rtl_cosim.documents()` with the same substitution (computed in the test with the Studio module) and that preflight is ready.

## 1. Suite

`reference-formal` = two required cases, in this order: `poll-and-irq` (expected outcome `firmware-pass`) and `irq-disconnected` (expected outcome `missing-irq-failure`). No other suite exists in 1.0. Dev sessions are never part of a suite and never exported to JUnit.

## 2. Execution per case (`xverse-dx test --suite reference-formal --junit PATH [--project ID]`)

The project must be a formal `m55-rtl-reference` project with an applied enrolled tuple. For each case: (1) `GET` the project, then one Scenario `PUT …/documents/{documentId}` with `If-Match` that changes exactly three leaves — `spec.initialConditions.caseId` and `extensions["io.xverse.verification.rtl"].caseId` to the case ID, and `extensions["io.xverse.verification.rtl"].irq.connected` to `true` (`poll-and-irq`) or `false` (`irq-disconnected`), the same values 024 `rtl_cosim.case_values` produces; the Deployment is not touched; a 412 is retried once under the `prepare` rule of `cli.md` §5; (2) `POST …/preflights` with `providerId: "renode.verilator"`; (3) `POST /api/v1/runs` with the stable case key (§0), retried once with the same key on a transport error; (4) poll `GET /api/v1/runs/{runId}` every 250 ms until `state ∈ {stopped, failed}`, ≤ 90 s; (5) `GET /api/v1/runs/{runId}/hardware-result`. Cases run sequentially (one active formal run per installation).

## 3. Outcome mapping (first matching row wins)

| # | Condition | JUnit element | `type` attribute |
| --- | --- | --- | --- |
| 1 | Preflight not `ready`, start refused, or the case was not started for any reason | `<skipped message="NOT_RUN: <code>"/>` where `<code>` is the first `diagnostics[].code` of the blocked preflight, or the `Problem.code` of the refused start, or `DX_TEST_NOT_STARTED` | — |
| 2 | Run not terminal within 90 s, or hardware-result request failed | `<error>` | `DX_TEST_INCOMPLETE` (timeout), `HARDWARE_RESULT_<HTTP status>` (404/409/422/5xx), `HARDWARE_RESULT_TRANSPORT` (no HTTP response); E-35: `RUN_READ_<HTTP status>` when reading the run's state fails with an HTTP error (401 after the credential re-read, 404, 409, 5xx); E-36: `RUN_READ_ERROR` and `HARDWARE_RESULT_ERROR` when the CLI fails without any HTTP answer for that request (identity proof, credential file; the CLI code is in the message); `RESULT_MISMATCH` when the hardware result names another case or run than the one started |
| 3 | `execution.cleanup != "released"` | `<error>` | `CLEANUP_<value upper>` (E-36: when the value is not an identifier of at most 48 letters, digits, `_` or `-`, `CLEANUP_INVALID`; every `type` attribute is at most 64 characters) |
| 4 | Any `sources[i].integrity != "valid"` or `sources[i].assessedStatus != "complete"`, or not exactly two sources (lifecycle and hardware-verification; E-35) | `<error>` | `EVIDENCE_INCOMPLETE` |
| 5 | `caseAssessment ∈ {"indeterminate", "error"}` | `<error>` | `CASE_ASSESSMENT_<value upper>` |
| 6 | `caseAssessment == "fail"` | `<failure>` | `CASE_ASSESSMENT_FAIL` |
| 7 | `caseAssessment == "pass"` | (no child element: passed) | — |

A deliberate expected-negative (`irq-disconnected`, `firmwareVerdict: "fail"`, `caseAssessment: "pass"`) maps to row 7 (passed) and keeps `firmwareVerdict=fail` as a property. A missing case is never reported as passed.

Properties per testcase (`<properties><property name=… value=…/>`), sorted by name: `caseAssessment`, `caseId`, `cleanup`, `evidenceScope` (`firmware_rtl_reference`), `expectedOutcome`, `firmwareDigest`, `firmwareVerdict`, `installationDigest`, `modelDigest`, `planDigest`, `runId`, `snapshotId`. Missing values (row 1) are omitted.

## 4. XML form (deterministic)

```xml
<?xml version="1.0" encoding="UTF-8"?>
<testsuites name="xverse-dx" tests="2" failures="F" errors="E" skipped="S">
  <testsuite name="xverse-dx.reference-formal" tests="2" failures="F" errors="E" skipped="S">
    <testcase classname="xverse-dx.reference-formal" name="poll-and-irq">…</testcase>
    <testcase classname="xverse-dx.reference-formal" name="irq-disconnected">…</testcase>
  </testsuite>
</testsuites>
```

Generated with `xml.etree.ElementTree` with attributes inserted in the order shown, text escaped by the library, UTF-8, LF line endings, two-space indentation (`ElementTree.indent`), no `time` or `timestamp` attributes (host timing is not a test fact), final newline. Messages ≤ 512 characters. Whole file ≤ 64 KiB (E-36: never by raising; when the escaped document is larger, property values and messages are truncated to 256, 128, 64, 32 and 16 characters in turn until it fits). Written to `PATH` with `O_CREAT|O_EXCL` (exists → exit 2 `DX_OUTPUT_EXISTS`). E-35: every attribute value is reduced to XML 1.0 characters (control characters other than tab, LF and CR, lone surrogates, U+FFFE and U+FFFF become U+FFFD) and every message, the skipped `NOT_RUN: <code>` included, is bounded to 512 characters; a skipped code is a server code only when it matches `^[A-Z][A-Z0-9_]{0,63}$` (otherwise `PREFLIGHT_BLOCKED` or `DX_TEST_NOT_STARTED`).

## 5. Exit code

0 if both cases passed; 1 if ≥ 1 failure and no error/skipped; 4 (`DX_TEST_INCOMPLETE`) if any error or skipped; early refusals of §0 exit with their own code (3 or 4). The JUnit file is written in every situation except usage errors (exit 2) and an existing output path. E-35 (1): a case that could not be completed for any reason after the output path was checked is still reported (row 1 before its start, row 2 after it); the file is written in every outcome after that check, including a cancellation (then the unfinished cases are `NOT_RUN: DX_CANCELLED` and the exit is 5) and an unexpected error (`NOT_RUN: DX_INTERNAL_ERROR`, exit 4); E-36: this includes an unexpected error in steps (1)-(3) (a skipped suite, `NOT_RUN: DX_INTERNAL_ERROR`, exit 4), a cancellation before any case (both cases `NOT_RUN: DX_CANCELLED`, exit 5), an unexpected error or a signal during the leaves restore, and a signal during the report's own write; the restore and the write form one critical section and the file is written once.

E-36a (DX11-R1-01): once the output path has passed its check, stop signals are recorded through restoration and the single report write. Case execution honours a recorded stop at the next case or API-call boundary. A request already in flight can finish under its existing timeout. A signal received during settlement is re-delivered after the write attempt.

## 6. Tests (`tests/contract/test_dx_junit.py`, pure mapping over closed `HardwareResult` fixtures + one CLI end-to-end with a fake run service)

| Case | Input | Expected |
| --- | --- | --- |
| JU-01 | Positive case `caseAssessment pass`, cleanup released, sources valid/complete | passed; exit 0 with JU-02 |
| JU-02 | Expected-negative: `firmwareVerdict fail`, `caseAssessment pass` | passed; property `firmwareVerdict=fail` |
| JU-03 | `caseAssessment fail` | `<failure type="CASE_ASSESSMENT_FAIL">`; exit 1 |
| JU-04 | `caseAssessment indeterminate` | `<error type="CASE_ASSESSMENT_INDETERMINATE">`; exit 4 |
| JU-05 | cleanup `unknown` with assessment pass | `<error type="CLEANUP_UNKNOWN">`; exit 4 |
| JU-06 | lifecycle source integrity `invalid` | `<error type="EVIDENCE_INCOMPLETE">`; exit 4 |
| JU-07 | preflight blocked | `<skipped message="NOT_RUN: PROVIDER_UNAVAILABLE"/>`; exit 4; never counted as passed |
| JU-08 | hardware-result 404 | `<error type="HARDWARE_RESULT_404">` |
| JU-09 | Same inputs twice | byte-identical XML |
| JU-10 | Property value with `<&"` | escaped; file parses |
| JU-12 | remaining formal capacity 1 (owner available) | no run started; exit 4 `DX_TEST_FORMAL_CAPACITY`; JUnit file with both cases skipped `NOT_RUN: DX_TEST_FORMAL_CAPACITY` |
| JU-14 | formal owner fenced (`PRIOR_CLAIMS_NOT_RETIRED` after a restart) | no run started; exit 4 `DX_TEST_FORMAL_UNAVAILABLE`; JUnit file with both cases skipped |
| JU-17 | fresh disposable root, no `--project` | project created via public routes; documents equal the blueprint substitution; preflight ready; both cases run |
| JU-16 | launcher without `--formal-disposable-root` | no run started; exit 3 `DX_TEST_ROOT_NOT_DISPOSABLE`; JUnit file with both cases skipped; stderr states the fence consequence |
| JU-15 | project on `poll-and-irq` before `test` | after `test`, the Scenario case leaves equal the original values |
| JU-13 | transport error on the first `POST /runs` of a case | retry with the same key; exactly one run for that case |
| JU-11 (live, DX-AC15; implemented in `test_dx_junit.py` as a native test marked by requiring `RTL_BUNDLE`/`RENODE_ROOT`, failing if absent) | Real formal suite on the candidate | `tests="2" failures="0" errors="0" skipped="0"`; `irq-disconnected` has `firmwareVerdict=fail`, `caseAssessment=pass` |
