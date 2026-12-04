# Exact verification receipt and package binding — planned v1

**Status: PLANNED / NOT_RUN.** Owners RV-T004, RV-T005 for trace qualification, and STV-T002 for admission. This closes the precise meaning of `verificationReceiptDigest`; it does not add a ninth bundle member, independent signing service, Studio execution prerequisite or new production path. The closed representation is [verification-receipt.schema.json](verification-receipt.schema.json). [verification-receipt-examples.json](verification-receipt-examples.json) is a complete, explicitly synthetic shape/digest example, never an executed or trusted receipt.

## 1. One object, exact original bytes, no circular identity

The verification receipt is the **complete object at `build-receipt.json.verification`**. Its schemaVersion is `xverse.rtl-verification-receipt/1.0`. The independently selected trust entry's `verificationReceiptDigest` is SHA-256, with the `sha256:` prefix, over the canonical UTF-8 serialization of that object alone. This is distinct from `buildReceiptDigest`, which hashes the original complete `build-receipt.json` member bytes.

Canonicalization is exactly the selected Studio `storage.core.canonical` semantics: sorted object keys, compact separators, ensure_ascii=false, allow_nan=false, preserve array order, UTF-8 encoding, no BOM and no trailing newline. Parse duplicate keys, booleans/floating syntax in integer fields and nonfinite values as errors before normalization. All timestamps use valid UTC calendar values in `YYYY-MM-DDTHH:MM:SS.mmmZ` form. Reject unknown fields/versions and all-zero placeholder digests. JSON Schema defines the structure; explicit semantic checks below remain required.

The receipt never contains its own digest, the enclosing build receipt digest, the bundle manifest digest or the selected trust-entry digest. It binds their earlier source/tool/artifact inputs instead. This removes every hashing cycle. The original qualification bytes live at `build/rtl-verification/evidence/<qualificationId>/verification-receipt.json`; they are already canonical and must equal the canonical bytes reconstructed from the later embedded object. The package carries those same bytes semantically as the embedded object; it does not carry a separate receipt file. Original ready/capture bytes for both direct cases are embedded as bounded Base64, so their bytes remain auditable after packaging. Original command logs stay in the owned local qualification directory and are represented by exact digests/sizes in the receipt.

The eight permitted package members remain firmware.elf, libVtop.so, platform.repl, platform-no-irq.repl, run.resc.in, capture.py.in, build-receipt.json and reference-provenance.json, plus the separately defined manifest. No trust entry may use an opaque unchecked verificationReceiptDigest. It must be recomputed from the admitted embedded object and compared with the independent host selection.

## 2. Explicit producer and selector

Extend the already allowlisted reference `run.py` with this fixed native operation:

```sh
python examples/rtl-cosim/m55-apb3/run.py qualify \
  --renode-root ROOT --rvi-root ROOT \
  --build-dir build/rtl-verification --trace-mode none
```

The operation uses the existing exclusive build-root lock and fixed native recipes. It obtains a fresh qualificationId using the existing UTC timestamp plus random eight-hex suffix and exclusively creates its evidence directory. It performs clean-source/tool checks, a fresh configure/build of the selected trace capability, the exact six groups below, and final input/artifact rechecks. It does not search older evidence directories, merge successful subsets from different invocations, accept a browser command, or accept a caller-provided test roster. Generate the completed canonical receipt only after every required check succeeds and all original-byte witnesses are retained. Failed/cancelled/incomplete attempts retain ordinary failure diagnostics and never publish a successful verification-receipt.json. Atomic temporary-write/rename prevents a partial success file.

For M0, `--trace-mode none` selects the trace-disabled owned recipe. For M2, `--trace-mode vcd` selects the reviewed trace-capable recipe and adds the trace group. Map this fixed CLI enum to the existing allowlisted CMake/build recipe; do not read compiler flags from receipt metadata. The native direct test harness supplies the fixed `XVERSE_TRACE_MODE`, run ID and nonce settings already defined by runtime-and-evidence.md. The model bytes actually executed must be the model bytes packaged. Trace-specific qualification does not require a prior Studio run and cannot close later Studio trace acceptance.

Packaging requires an explicit successful receipt, adding a **required** argument to the planned command:

```sh
python examples/rtl-cosim/m55-apb3/run.py package \
  --renode-root ROOT --rvi-root ROOT \
  --build-dir build/rtl-verification \
  --verification-receipt build/rtl-verification/evidence/QUALIFICATION_ID/verification-receipt.json \
  --output NEW_DIRECTORY
```

The argument is a native operator-selected path, never an HTTP/XDL field. Resolve it to the exact fixed basename within the selected build root's evidence/<qualificationId> directory, with no-follow regular-file checks and no escaping aliases. No implicit `latest`, mtime order, fallback to a different directory, or legacy result.json is permitted. The receipt is at most **256KiB** canonical bytes; the containing build receipt remains at most **1MiB**, with at most32 command records and the existing source/tool limits. Exceeding a conjunctive bound refuses packaging rather than truncating proof.

At source70ca421, `run.py` writes operation-specific `result.json` and does not emit this format or perform the new direct capture qualification. Even a successful legacy `all`, Robot XML, or standalone test log is insufficient. The old reference's Robot-negative observation does not establish the new second negative snapshot. M0 must implement and execute the new qualifier before preparing an admissible successor package.

## 3. Closed contents and input binding

The root contains exactly schemaVersion, qualificationId, operation=`qualify`, status=`pass`, startedAt, finishedAt, inputs, checks, commands and directCases. A failed attempt cannot satisfy this success-only schema. Wall-clock timestamps identify collection; freshness is established by exact identity rechecks, never by an age threshold or an assumption that wall clocks cannot move.

`inputs` contains exactly:

| Field | Required preimage / equality |
| --- | --- |
| sourceRevision, dirtyDiffDigest | The actual clean full40-hex source commit and null; equal the enclosing build receipt and independent trust entry. |
| sourceFilesDigest | Hash of the enclosing build receipt's complete canonical sourceFiles array, sorted by relative path, using its exact `{path,sizeBytes,sha256}` entries. The fixed recipe enumerates all build/test/template inputs, including runner and test sources; no generated output is treated as committed source. |
| toolIdentityDigest | Hash of the enclosing build receipt's canonical tool array, sorted by unique name, with exact `{name,version,executableSha256}` entries; equals approvedToolIdentityDigest in the trust entry. |
| helperRevision | Exact selected helper Git revision, equal the outer receipt and dependency lock. |
| integrationSourceDigest | Exact outer build receipt's IntegrationLibrary source-closure digest. |
| compatibilitySourceDigest | Actual generated compatibility source hash, equal the outer compatibilityPatch generated hash and the build identity. |
| renodeClosureDigest | Canonical `{files,links}` runtime-closure digest defined by trust-record.md; equals its independent renode.closureDigest and the actual runtime used by qualification. |
| firmwareDigest, modelDigest | Actual tested firmware ELF and native model bytes; equal the outer artifacts, bundle members and independent trust entry. |
| rtlTestDigest | Actual rtl_test binary executed by CTest, rehashed at package time; retained as a receipt fact, not an extra package member. |
| templateDigest | Hash of canonical object keyed by the four exact member names platform.repl, platform-no-irq.repl, run.resc.in, capture.py.in; each value is `{sizeBytes,sha256}` for the actual bytes used by direct qualification and then packaged. |
| traceCapability | none or vcd, matching the actual selected build, qualifying checks and complete independent trust entry. |

The clean-source recipe must verify the declared source-file set against its committed input inventory, not accept a self-chosen subset from a receipt. Build/test inputs changed during qualification fail it. The complete source/tool arrays and patch/artifact identities remain in the enclosing build receipt; this object references their precise canonical hashes without duplicating unbounded structures.

Each command is closed to commandId, argv, workingDirectoryRole, startedAt, finishedAt, exitCode, timedOut, cancelled, stdout and stderr. IDs are unique and match `^[a-z][a-z0-9-]{0,63}$`; check command references use the same grammar. Exact original log locations are `evidence/<qualificationId>/commands/<commandId>.stdout.log` and `evidence/<qualificationId>/commands/<commandId>.stderr.log` beneath the selected build root. The source driver creates that fixed commands directory; no receipt supplies a log path. Readers enforce regular no-follow files and the bounds below. Arguments are the actual executed argument array, with only documented repo/build/dependency/qualification prefixes replaced by role placeholders for portability. Log records are exactly `{sha256,sizeBytes,truncatedBytes}`; each actual stream is at most2MiB, and admitted proof requires truncatedBytes=0, exitCode=0, timedOut=false and cancelled=false. Retain actual command exit facts from the native qualification runner. These are not the unavailable public OwnedChild exit-code field in a Studio run. No parser executes recorded argv or expands its placeholders.

## 4. Required successful checks

Checks are in this exact order, without duplicates or unknown groups: build, rtl, runner, robot, direct-capture, package-validator, then trace only for a vcd build. Each is `{checkId,caseIds,expectedCount,passedCount,failedCount,skippedCount,status,commandIds}`. Require exact case roster, expectedCount=passedCount=roster length, failedCount=skippedCount=0, status=pass, and nonempty references to actual successful command records. No missing/skip/inconclusive result can fill a pass count. The complete ordered case rosters are fixed in `requiredCaseIds` of verification-receipt-examples.json; that roster is normative fixture-contract data, not caller selection.

| Group | Required selection and proof |
| --- | --- |
| build | Two recipe stages configure and compile; current clean source produces the exact four build identity artifacts, including rtl_test and generated compatibility source. |
| rtl | CTest executes exactly the named test `rtl_contract`; it runs all six fixed source functions listed in the roster. Record six scenario identities without claiming six CTest test nodes. Bind the actual test binary and source. |
| runner | The ten preserved `RunnerTests` methods in tests/test_runner.py, exactly as listed in the roster. Subtests do not inflate this count. Their command must actually execute them and reject missing/skipped/failed results. |
| robot | Exactly the two original firmware.robot names; both Robot statuses PASS, including the deliberately expected firmware failure. Qualify validates and retains actual Robot XML locally at `evidence/<qualificationId>/robot/robot_output.xml`; its exact-name/count/PASS summary and command facts are bound in this receipt. This format does not carry an XML file digest, so package/enrollment do not claim an independent XML byte recheck. The approved qualifier source performs that XML interpretation. |
| direct-capture | Seven new tests in the already allowlisted tests/test_direct_capture.py, specified below. The two success cases execute the actual direct Renode apphost, firmware and RTL. The reader refusal cases are explicitly software boundary tests. |
| package-validator | Eight new tests in already allowlisted tests/test_package.py, using inert synthetic fixtures of the validator and publication logic. They do not call real package against a qualified build or require a successful verification receipt to exist. This avoids a qualification/package cycle. |
| trace | Only for vcd: eight tests in already allowlisted tests/test_trace_bounds.py cover below-header/dump caps, exact boundary, write error, cancel-before-close, repeated close, trace-disabled equivalence and malformed close command. Enforce the full trace contract, including cycle/signal/sideband/HAL-independence assertions within these cases. |

The direct-positive and direct-negative tests each verify the real nonce-bound ready marker, both actual capture phases and all seven words, no unexpected native descendants/listeners, child liveness after capture, and normal cooperative stop. The expected positive vector is 1611489293,1,591751049,8,2,591751049,0; the negative vector is3134193672,0,1,6,2,591751049,1, in verdictWord/irqCount/mailboxResult/stage/ipStatus/ipResult/pending order. Both phases must match. Preserve firmware FAIL for the negative case. The malformed/stale/oversize cases exercise the shared direct capture validator with deliberately invalid bytes and require rejection, without substituting those fixtures for native success evidence. Unexpected child exit must refuse success even if a capture file exists. The owner-wait-watchdog test executes the fixed script's bounded no-owner-stop path and proves it cannot wait forever; it is distinct from the two normal cooperative stops. Planned tests may use the already fixed command templates and direct runner-owned handles; no Studio permit or private Maestro implementation is needed for these M0 checks.

The qualification driver invokes fixed build/CTest/Robot/Python test commands from reviewed source and parses actual structured test results or the exact admitted native harness return. It must verify collected test names/counts, never label a process exit as a firmware oracle. Additional regression tests may be run and retained separately, but do not replace this exact minimal receipt roster or silently change its version. All planned checks remain NOT_RUN in this design package.

## 5. Retained direct evidence

`directCases` contains exactly poll-and-irq then irq-disconnected. Each has caseId, ready, capture and stop. ready/capture are exact `{sha256,sizeBytes,contentBase64}` original-byte objects. Strictly decode standard canonical padded Base64; reject whitespace/noncanonical encodings. Recompute sizes/hashes; limits are4KiB ready and16KiB capture. Parse with duplicate-key/nonfinite/coercion rejection. Validate capture.schema.json and the closed ready shape in runtime-and-evidence.md; require common run/snapshot/nonce/plan/input/installation and tested ELF/model identities, exact case and fixed two-phase oracle. The harness independently generated these actual qualification identities before launch; it cannot take them from stale files. Qualification identities describe an owned native test environment, not Studio enrollment or a runtime permit.

`stop` records aliveAfterCapture=true, stopMarkerPublished=true, released=true, exitCode=0, escalated=false and actual monotonic receiptToExitNs as an exact decimal string. For these two normal cases require receiptToExitNs<=1000000000 (the one-second cooperative interval from the fixed protocol). A SIGTERM fallback, early exit, timeout or unknown release cannot qualify these particular normal-stop witnesses. Other stop/watchdog tests retain their distinct expected outcomes through their test case results. This is native CLI qualification of the proposed script; later M1 must still verify public Maestro ownership, cancellation races and browser control end to end.

## 6. Package-time and enrollment-time validation

Package takes the exclusive build-root lock, reads the explicitly selected canonical receipt from a regular no-follow file, and validates its structure, exact roster, command references, original embedded bytes, oracle and stop facts. Require the receipt's qualificationId to equal its containing directory. Verify every referenced command stdout/stderr file at its fixed command-ID location against its retained size/hash, and verify the embedded original ready/capture bytes and required test summaries before copying. Only these receipted originals are rechecked; local Robot XML was validated by qualify and is not silently promoted to a separately hash-bound package witness. Recompute all inputs against current committed source, selected tools/runtime/helper, build identity, binaries and templates. Missing logs, missing original receipt, changed receipt bytes, changed tool/binary/source/template, incomplete tests, wrong trace capability or dirty source refuse package creation. “Fresh” means these exact current inputs, not a recent timestamp. No successful receipt from another build directory or source candidate is adopted implicitly.

Copy the parsed verified object unchanged into build-receipt.json.verification. Re-serialize its canonical preimage and require byte-for-byte equality to the selected original receipt file. Derive verificationReceiptDigest from those bytes for the **candidate** independent trust record. Generate the rest of the package only after these checks and use the existing bounded transactional publication rules. This construction is evidence for operator review, not self-enrollment. The operator must still select the exact candidate through the independent trust-file launcher binding.

At enrollment, parse the actual bundle build receipt, enforce the same embedded schema/roster/oracle/stop validation, recompute the canonical embedded digest and compare the independent verificationReceiptDigest. Compare all shared inputs to the outer build receipt, selected trust entry, exact bundle members and actual Renode closure. The complete trusted buildReceiptDigest and bundleManifestDigest additionally bind the original containing bytes. Tool identity, sources and generated rtl_test/compatibility facts unavailable as standalone bundle members are checked against their exact outer receipt fields and independent trusted receipt, not fabricated by a fresh native test. Enrollment does not rerun tests or recover missing logs from the network. Original command logs remain local review evidence; admission trusts the explicitly selected complete receipt, not an assertion that every test was independently re-executed at startup.

Concrete refusal cases are listed beside the synthetic example: altered/missing receipt, legacy result.json, noncanonical bytes, unsupported version, wrong-build inputs, missing/failed/skipped checks, dirty source, changed original capture, truncated or absent local log at package time, trace upgrade and independent trust digest mismatch. Schema validation alone is insufficient for these cross-field/byte checks. Rejection uses existing RTL_ARTIFACT_MISMATCH or RTL_INSTALLATION_CHANGED diagnostics at enrollment and an actionable nonzero RunFailure in the native CLI; it must occur before native loading.

## 7. Allocation and claim boundary

All implementation remains in already allowlisted run.py, CMakeLists.txt, capture templates, tests/test_runner.py, tests/test_package.py, tests/test_direct_capture.py, tests/test_trace_bounds.py, plus the existing Studio installation/enrollment readers. The package member count and84-path allowlist remain unchanged. Runtime/trust/enrollment prose must reference this exact embedded preimage; a bare phrase such as “test receipt digest” is insufficient.

The supplied example's original blobs, identities, zero exit codes and pass labels are synthetic data used to validate this document format. No qualification operation was executed while authoring this contract. It does not supersede the separately retained standalone70ca421 evidence, the Argus protocol-only probe, or the future24 acceptance cases.
