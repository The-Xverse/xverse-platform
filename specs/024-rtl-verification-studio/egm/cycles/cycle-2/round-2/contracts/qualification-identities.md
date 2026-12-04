# Native qualification identities — planned v1

**Status: PLANNED / NOT_RUN.** Introduced after review cycle 1; the current independent review disposition is recorded in `../egm/review-status.md`. This contract closes G5-I-002 for RV-T004's two direct native qualification cases. It defines the values occupying the existing ready/capture identity fields before `qualify` launches either case. It adds no SDK dependency, Studio prerequisite, production path or package member. The fixed implementation allowlist remains 84 paths and the package remains eight members. [qualification-identity-examples.json](qualification-identity-examples.json) supplies complete synthetic preimages and mutations; [verification-receipt-examples.json](verification-receipt-examples.json) retains the resulting original ready/capture bytes.

## 1. Authority and acyclic order

These are **native test-context identities**. A native `planDigest` is not an authoritative compiled XDL/Maestro plan digest, `inputSemanticDigest` is not the digest of a Studio snapshot, and native `installationDigest` is neither the later stable enrolled-provider identity nor `FixedProcessInstallation.installation_digest`. Native `runId` and `snapshotId` identify this qualifier's local evidence. They do not identify a Studio run or snapshot and confer no execution permit.

The native harness reuses `xverse.hardware-ready/1.0` and `capture.schema.json` only as a typed protocol shape for the fixed in-process script. Those embedded objects are qualification witnesses inside a build receipt. Do not submit them as a run's hardware Argus source, call `EvidenceStore.open_run(plan=...)` with the native plan, or admit them as evidence of M1 ownership, enrollment, preflight, runtime acquisition or browser acceptance. Later Studio execution derives its own identities through its public XDL/Maestro path and retains its own original capture. Native qualification and later Studio execution may have equal functional values while retaining different identity domains.

The dependency order is finite: build and measure `verification.inputs`; freeze the fixed recipe and case; generate qualificationId and nonce; derive the identities below; render the fixed native files; launch and observe; retain original ready/capture bytes; complete `verification`; package; independently select trust; enroll Studio. The identities contain **no** verification receipt digest, outer build receipt digest, bundle manifest digest, trust/enrollment selection, Studio snapshot, XDL plan, execution permit, output observation, command result, generated absolute path or later capture digest. Nothing is derived from its own result. Build inputs are rechecked after qualification and at packaging; their availability does not require that the containing build receipt already exists.

## 2. Exact canonical function and admitted inputs

Let `C(o)` be the UTF-8 bytes of JSON with sorted object keys, compact separators, `ensure_ascii=false`, `allow_nan=false`, preserved array order, no BOM and no trailing newline. This is the canonical operation in [verification-receipt.md](verification-receipt.md), implementable in the existing native runner with the Python standard library. Let `H(o) = "sha256:" + SHA256(C(o)).hexdigest()`. Every object defined below is **closed to the displayed fields**, including its nested constants. Every `schemaVersion` is both an exact version and a hash-domain separator. Unknown versions, keys, coercions, duplicate keys and nonfinite values fail; integer fields accept integer JSON syntax only, not booleans or floats.

`I` is the complete, validated `verification.inputs` object, with exactly sourceRevision, dirtyDiffDigest, sourceFilesDigest, toolIdentityDigest, helperRevision, integrationSourceDigest, compatibilitySourceDigest, renodeClosureDigest, firmwareDigest, modelDigest, rtlTestDigest, templateDigest and traceCapability. Its prelaunch values are measured from the selected clean build, tools, helper, runtime and templates using the exact preimages in [verification-receipt.md](verification-receipt.md) and [build-receipt.md](build-receipt.md). Copying all thirteen fields intentionally binds this test context to the entire qualification build, including the executed RTL test binary. A receipt must not substitute a self-chosen subset or an opaque external identity.

`Q` is `verification.qualificationId`, matching `^[0-9]{8}T[0-9]{6}Z-[a-f0-9]{8}$`, with a valid UTC timestamp component. Before native execution the qualifier generates the UTC timestamp plus four random bytes for the suffix and exclusively creates its evidence directory under the selected locked build root. Existing directories or output files are never adopted. A timestamp is an identifier, not proof of elapsed time or recency.

For each direct case, `N` is sixteen fresh cryptographically random bytes encoded as exactly 32 lowercase hex characters. Generate it in the qualifier before rendering/launch, retain the expected value in memory, and reject/regenerate a collision with any nonce already used by that qualification invocation **before** launch. The two direct cases must have distinct nonces. Do not accept a caller nonce, read a nonce from an existing marker as the launch expectation, or reuse a nonce on a failed-case retry. A retry belongs to a fresh qualification invocation. The later readers can check syntax, cross-field equality and distinctness; they cannot prove historical randomness or independently reconstruct native process liveness. Those are facts produced by the approved qualifier and retained in the independently selected receipt.

## 3. Fixed recipe and case constants

`R` is exactly this object. The order of each array is significant. These values describe the existing fixed M55/APB3 reference recipe; the four actual template byte hashes are separately bound by `I.templateDigest`. A change to these constants requires a reviewed recipe/version successor, not a caller override.

```json
{
  "schemaVersion": "xverse.native-qualification-recipe/1.0",
  "contractRef": "urn:xverse:verification:m55-apb3-reference:v1",
  "cpu": {"model":"cortex-m55","endian":"little","performanceMips":100},
  "memory": {
    "rom":{"base":0,"size":65536},
    "ram":{"base":536870912,"size":65536},
    "mailbox":{"base":536870912,"size":16}
  },
  "bus": {"kind":"apb3","base":1073741824,"size":256,"dataBits":32,"addressBits":8,"alignment":4,"waitStates":false,"errorResponse":false},
  "clock": {"ipHz":1000000,"resetPolarity":"active-high","assertedResetCycles":1,"releasedResetCycles":1},
  "irq": {"modelLine":0,"nvicLine":0},
  "phases": [
    {"phase":"after-run","runForDecimalSeconds":"0.1","requestedVirtualTimeNs":100000000},
    {"phase":"after-settle","runForDecimalSeconds":"0.01","requestedVirtualTimeNs":110000000}
  ],
  "reads": [
    {"name":"verdictWord","address":536870912},
    {"name":"irqCount","address":536870916},
    {"name":"mailboxResult","address":536870920},
    {"name":"stage","address":536870924},
    {"name":"ipStatus","address":1073741840},
    {"name":"ipResult","address":1073741844},
    {"name":"pending","address":1073741848}
  ],
  "captureLifecycle": {"stopSchemaVersion":"xverse.hardware-stop/1.0","pollIntervalMs":10,"ownerWatchdogSeconds":30,"normalStopMaximumNs":"1000000000"},
  "trace": {"maxBytes":8388608,"maxCycles":110000,"signalSet":"reference-public-v1","closeWhen":"vcd-after-second-snapshot-last-read","closeAddress":1073742076,"closeWidthBits":32,"closeValue":1482052675}
}
```

The requested durations are cumulative labels; the second `RunFor` advances another 0.01 seconds. Reads use the existing unsigned 32-bit `ReadDoubleWord` recipe. The trace close is the existing wrapper sideband at address `0x400000fc`, value `0x58565443`, only for vcd. With none it is not performed. No clock equivalence, trace completeness or native execution is inferred from these constants.

`K` is exactly one of the following closed objects, selected by the direct case. `traceMode` below equals the selected `I.traceCapability`; the trace-disabled-equivalence regression inside the separate trace test group is not either direct witness.

| Case | Exact K |
| --- | --- |
| poll-and-irq | `{"caseId":"poll-and-irq","platformTemplate":"platform.repl","irqConnected":true}` |
| irq-disconnected | `{"caseId":"irq-disconnected","platformTemplate":"platform-no-irq.repl","irqConnected":false}` |

## 4. Exact preimages and field assignments

Construct the following objects in order. Identifiers such as `I` and `R` below denote inserted JSON values, not strings or hashes unless explicitly stated. Do not include the variable names, an extra wrapper, filesystem path, timestamp, nonce or discriminator in a preimage unless the object displays it.

```text
installationPreimage = {
  "schemaVersion": "xverse.native-qualification-installation/1.0",
  "inputs": I
}
installationDigest = H(installationPreimage)

inputSemanticPreimage = {
  "schemaVersion": "xverse.native-qualification-input/1.0",
  "installationDigest": installationDigest,
  "recipe": R,
  "case": K,
  "traceMode": I.traceCapability
}
inputSemanticDigest = H(inputSemanticPreimage)

planPreimage = {
  "schemaVersion": "xverse.native-qualification-plan/1.0",
  "inputSemanticDigest": inputSemanticDigest,
  "qualificationId": Q,
  "captureNonce": N
}
planDigest = H(planPreimage)

runPreimage = {
  "schemaVersion": "xverse.native-qualification-run/1.0",
  "qualificationId": Q,
  "caseId": K.caseId,
  "captureNonce": N,
  "planDigest": planDigest
}
runId = "nq-run-" + SHA256(C(runPreimage)).hexdigest()

snapshotPreimage = {
  "schemaVersion": "xverse.native-qualification-snapshot/1.0",
  "runId": runId,
  "planDigest": planDigest
}
snapshotId = "nq-snapshot-" + SHA256(C(snapshotPreimage)).hexdigest()
```

The SHA-256 hex in run/snapshot IDs is the complete 64 lowercase hex characters, with no `sha256:` prefix and no truncation. The resulting lengths are 71 and 76 characters, within the existing 128-character wire bounds. `snapshotId` identifies the entire two-phase observation set, not a separate sampled instant. Both cases share an installationDigest when `I` is identical; case, nonce and qualificationId still prevent cross-case/cross-invocation plan or run substitution. No separate preimage fields are added to the receipt or wire schemas: readers reconstruct them from the closed inputs, fixed constants, qualificationId, direct case and retained nonce.

The native ready marker receives exactly these derived runId, snapshotId, planDigest, inputSemanticDigest and installationDigest, plus `captureNonce=N`, `firmwareDigest=I.firmwareDigest`, `modelDigest=I.modelDigest` and its existing ready schemaVersion. Capture repeats these same values and adds its existing contractRef, caseId and two observations. Stop carries the corresponding runId and N under the existing stop shape. The qualifier renders these expected values into its fixed files and compares received bytes to its **independent in-memory expectations** before success. Agreement between two untrusted/stale files alone is insufficient.

## 5. Producer, package and enrollment checks

| Boundary | Recompute and enforce | Retain; do not invent or rerun |
| --- | --- | --- |
| Native qualify | Measure I before launch; generate Q/N and derive all five identities; compare each received original marker to those expectations, original process and fixed case oracle; recheck I after the complete run. | Original ready/capture bytes, actual native command and stop facts, actual expected-ID generation and fresh-output discipline. |
| Package | Recompute I from the selected current source/build/tools/runtime/templates and compare to the receipt; validate Q against the selected evidence directory; decode and hash exact original blobs; require distinct case nonces; reconstruct all preimages from that I, Q and each retained nonce, and compare every derived field in both blobs. | The qualifier's original Q/N and original bytes; actual historical native liveness/stop/test facts and the required local command logs. Do not generate replacement identities or rewrite a blob to make it match. |
| Studio enrollment | Validate the enclosing selected build receipt, inputs and independent trusted bindings; decode/hash the embedded originals; reconstruct exactly the same native preimages and require all field equalities, exact case roster and distinct nonces. | Original Q/N, blobs and qualified historical facts from the independently selected complete receipt. No new native execution, random nonce, Studio snapshot or Maestro plan is substituted. |

Package/enrollment extract N from the retained ready object only after bounded strict decoding, require the capture to repeat it, and then recompute the expected identities from independently validated receipt inputs and constants. Historical randomness cannot be rechecked at these boundaries; a fresh digest calculation does not assert it. Native stop identity and actual exit facts were checked by the qualifier; later readers check the retained closed stop record and bind it through the full receipt. Enrollment does not need old local command logs or generated native work directories, and cannot claim to re-observe their historical processes.

Mutating only the enclosing qualificationId, either case, an input digest, the fixed recipe, nonce or any derived identity must refuse even if an attacker updates the blob's size/hash. Reusing the two cases' nonce must refuse even if every dependent digest is recomputed. Stale markers from a prior invocation fail the native in-memory comparison; a consistently rewritten receipt is a new receipt whose digest must fail independent trust unless separately selected. A current independent receipt selection remains the authority boundary; these hashes are bindings, not signatures or proof of execution by themselves.

## 6. Examples and bounded implementation allocation

[qualification-identity-examples.json](qualification-identity-examples.json) contains literal complete preimages, canonical byte sizes and expected hashes/IDs for both cases, links to the matching original-byte witnesses, and explicit stale/wrong-identity mutations. Its documentation wrapper and synthetic notices are outside every preimage. The examples have chosen nonces for reproducibility and make no randomness or execution claim. [verification-receipt-examples.json](verification-receipt-examples.json) retains its synthetic notice and carries the recomputed exact Base64/size/hash witnesses and canonical verification receipt digest.

Implement these small pure derivations in the already allowlisted reference `run.py` and the existing enrollment/receipt readers, using their existing canonical JSON helpers. Native stale/wrong-identity checks belong within the already specified direct-capture stale/malformed boundary cases; package/enrollment cross-field checks belong within their already specified validator cases. No required roster, acceptance-case count, new SDK module or M1 prerequisite is added. Document-format validation of these examples is not execution of any native or application acceptance case; all product cases remain NOT_RUN.
