# Argus annotation protocol check — author evidence

This document records a **protocol-only author check** for G3-I-001. It is not independent review, provider implementation, runtime admission, Studio execution, a hardware result, or closure of RV-AC12. **RV-AC12 remains NOT_RUN.** No Renode, Verilator, firmware, runtime permit, or Windows work was executed.

## Observed result

The public SDK at `7e6f91e385f836f0f0e944b8c830aee930f5c771` accepted the corrected annotation envelopes, finalized their stores, and reconstructed them through `EvidenceStore.read_run` and `EvidenceStore.read_records`. The public reader returned the same records and actual manifest produced by the writer.

| Protocol fixture | Events | Correlation argument | Writer state | Recorded / assessed status | Assessed reasons |
| --- | --- | --- | --- | --- | --- |
| corrected-normal | 3 | `None` | closed | complete / complete | empty |
| corrected-control | 4 | `None` | closed | complete / complete | empty |
| runid-negative | 3 | runId | closed | incomplete / incomplete | `ARGUS2-REASON-UNRESOLVED-CAUSATION` |

Both corrected fixtures had empty writer/reader diagnostics. The negative fixture deliberately referenced a run ID that was not an accepted event ID and reproduced the reported defect. No predecessor event was invented. All calls omitted `causation_id`.

The corrected normal sequence is `initialized → capture-retained → run-finalized`. The corrected control fixture additionally inserts exactly one `control-observed`, with a synthetic operation ID and a measured host elapsed nanosecond string retained in subsequent annotations. This exercises the closed control fields' serialization and persistence; it does not demonstrate a real owner request, cancellation, process cleanup, or Studio control path.

The exact `io.xverse.rtl.verification` object contains only the seventeen contract fields, including `controlOperationId` and `controlObservedElapsedNs`. Normal/control fixtures use the specified event kind, producer, event IDs, sequence numbers, source-clock shape and annotation text. Payloads were 764–1296 bytes for the corrected fixtures, below the prescribed 4096-byte extension bound. The exact prescribed `EvidenceLimits` and empty obligations were used.

**Argus complete here means bounded storage, integrity and causal completeness for these synthetic annotations under zero obligations. It says nothing about firmware PASS, valid capture contents, native execution or system behavior.** The control fixture intentionally includes `RTL_CANCELLED` as synthetic payload data while Argus still reports storage completeness; those are separate meanings.

## Real plan, explicitly synthetic identities

`probe.py` substitutes the same typed fixture values as `reference-xdl/static-probe.py` into the **exact six canonical XDL templates**, choosing `poll-and-irq` and trace `none`. It calls public `compile_experiment_sources`, forms `CanonicalSubmission` from that output, calls public `prepare_execution` with the existing static echo-only provider pattern, and passes the **complete actual inspection plan** to `EvidenceStore.open_run`. It does not construct a stand-in plan or Argus manifest.

The plan, input-semantic and six source-byte digests are asserted equal to the existing static probe record:

- planDigest: `sha256:b65ac63de17f881eaaaa028da46993f94e2b0cc08e63475391d1a1b651738c1e`
- inputSemanticDigest: `sha256:f09d196d40390d91873e1ee1b67d84708c966337b80d5ff29d34b35f5c9e4174`

All firmware/model/receipt declarations and provider/installation identities remain **synthetic nonexecutable fixtures**, without enrollment or trust authority. The capture/provenance files written into the isolated Argus roots contain the explicit `AUTHOR_ARGUS_PROTOCOL_ONLY_SYNTHETIC_NONEXECUTION` scope, `NOT_RUN`, unknown firmware verdict and `notAValidHardwareArtifact: true`. Their real bytes are indexed through `record_artifact`; their real digests/sizes are carried by annotations. These files deliberately do not claim conformance to the runtime capture/provenance schemas. They exercise public artifact indexing and integrity only.

## Retained evidence and reproducibility

The successful probe ran on Linux at `2026-11-27T05:47:45.144889+00:00`, finished at `2026-11-27T05:47:45.618997+00:00`, and exited 0 without timeout or cancellation. Its stderr was empty. CPython was 3.12.14; XDL module version was 0.4.0; Argus was 0.1.0; event and manifest versions were 1.0. The runner verified all 45 imported SDK Python source files and the experiment Profile schema against the selected revision's git objects: **46/46 matched**. The exported SDK directory name alone was not accepted as revision proof.

Artifacts in `argus-protocol-probe/`:

| File | Purpose |
| --- | --- |
| `probe.py` | Narrow public-API protocol check; no native/Studio entry point |
| `run_probe.py` | Executes the probe with a 30-second bound and records invocation/source/tool facts |
| `receipt.json` | Exact probe argv, timestamps, interpreter/executable hash, dependency versions/metadata hashes, imported source hashes and baseline comparisons, input/output hashes, exit/timeout/cancel facts |
| `stdout.json` | Actual public manifest/record objects, assertions' results, source and artifact identities, observed statuses and reasons |
| `stderr.log` | Exact successful stderr; empty |
| `observed-protocol-fixtures.zip` | Original public writer files, synthetic source documents, the actual compiled plan and an explicit scope marker; never a hardware-evidence import bundle |
| `bound-runtime-contract.md` | Exact runtime contract bytes bound by the receipt; SHA-256 `c485e824a920148e225ef74b3bf8f865c0447c96c017e079d0c0a0d3a76560db` |
| `files.sha256` | Digests of the retained probe packet files |

Receipt-only local prefixes are replaced with `${PLAN_REPO_ROOT}`, `${SDK_ROOT}`, `${PYTHON_ENV}` and `${PROBE_WORK_ROOT}` for portability. `portability.originalRecordSha256` retains the hash of the original unsanitized receipt; stdout, stderr and public store bytes are unchanged. The original receipt remains with the isolated scratch run. The successful receipt binds the exact probe/runner bytes used for this check.

The canonical runtime document subsequently gained the protocol-evidence reference and may receive other planning prose repairs. The retained `bound-runtime-contract.md` matches the actual earlier bound hash; it preserves what was checked without rewriting the receipt. The corrected annotation recipe is unchanged by that prose-only successor.

From a source checkout/export matching the selected SDK and a Python environment with the recorded dependencies, reproduce with a **fresh** scratch work root:

```sh
"${PYTHON_ENV}/bin/python" \
  "${PLAN_REPO_ROOT}/specs/024-rtl-verification-studio/contracts/argus-protocol-probe/run_probe.py" \
  --sdk-root "${SDK_ROOT}" \
  --baseline-repo "${PLAN_REPO_ROOT}" \
  --work-root "${PROBE_WORK_ROOT}"
```

The runner writes its own output/receipt files in the plan-owned probe directory. Run it in an isolated copy when preserving this immutable evidence packet. It refuses an existing work root. No owner installation, user-state root, network, real ELF or native model is required. The first authoring attempt failed only because the harness compared the tuple returned by `read_records` directly to the list returned by `read_run.records()`; the corrected comparison uses `list(records_public)`. That failed attempt and its original logs remain in the author's isolated scratch record; the packet above is bound to the corrected successful probe.

## Normative implication and remaining gate

Keep `correlation_id=None` and omit `causation_id` for the planned hardware annotation sequence. Run/plan identity in the envelope and extension supplies grouping. At this SDK revision, nonnull `correlation_id` asserts an accepted-event reference; it cannot be assigned an arbitrary run grouping key. This check supports that narrow G3-I-001 contract repair without changing Argus core.

The future production implementation must still validate real artifact schemas and identity, exercise real user control and lifecycle integration, and demonstrate the real native/Studio run and result path under its acceptance gates. **RV-AC12 remains NOT_RUN; no live proof is supplied here.**
