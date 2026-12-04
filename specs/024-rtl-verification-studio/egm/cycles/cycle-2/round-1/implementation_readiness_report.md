# Implementation Readiness Review — Cycle 2, Round 1

**Review status: COMPLETE. Implementation-readiness verdict: NOT READY.**

The frozen M0–M2 plan has **two Major findings**. One gives `rtlSourceDigest` incompatible meanings across packaging and runtime/comparison. The other leaves the preimage of the required public `generatedScriptDigest` undefined. Both require contract decisions before implementation can satisfy the zero-DESIGN-choice standard.

| Severity | Count |
|---|---:|
| Blocker | 0 |
| Major | 2 |
| Nit | 0 |
| **Total** | **2** |

This is a complete review with findings, **not a clean round**. Planned tests remaining `NOT_RUN` are not findings. M3 public-RTL admission and the private target contract are outside this readiness verdict.

## Reviewed target

All relative document references below identify files beneath this exact frozen root:

`/workspace/scratch/07665dbffb15/xverse-platform-egm/specs/024-rtl-verification-studio/egm/cycles/cycle-2/round-1`

- **Target:** `design_draft.md`
- **Target SHA256:** `17c18d8e9a3d0ca9534a0b71cbf6e4acbf63e8ed487b290de078c389baa0c1c7`
- **Content-set SHA256:** `fb15eabc5fff040e51b14d5299781c975037052ab9174f5bd897005ca2f3d613`
- **Mode:** REVIEW, read-only
- **Persona:** Implementation Readiness Goldfish

## Findings

### C2R1-I-001 — Major — `rtlSourceDigest` means a source-closure hash in runtime/comparison but a raw file hash in package admission

**Affected scope**

M0 packaging and independent trust selection in **RV-T004**; M1 enrollment and retained provenance in **STV-T002/STV-T006**; M2 functional compatibility in **STV-T008**. This affects the reference implementation itself, even though it currently has only one owned RTL source file.

**Frozen evidence**

1. `contracts/runtime-and-evidence.md`, line 116, defines `rtlSourceDigest` as a hash of sorted **`[relative-path, byte-sha256]` pairs for the exact RTL closure**, excluding generated C++ and wrapper code.
2. `contracts/build-receipt.md`, lines 22 and 34, define `sourceFiles[].sha256` as the digest of a tracked source file’s **original bytes**, with repository-relative paths.
3. `contracts/build-receipt.md`, line 100, then requires:

   > The unique sourceFiles entry `examples/rtl-cosim/m55-apb3/rtl/top.sv` has the selected trust entry's rtlSourceDigest …

   The only digest in that entry is the original-file-byte SHA256. This equality therefore equates the trust field with the raw `top.sv` hash.
4. `contracts/trust-record.md`, line 24, supplies one `rtlSourceDigest` field per selected build; it has no separate raw-file and closure fields.
5. `contracts/enrollment-authoring.md`, line 31, projects that same trust-entry value.
6. `contracts/comparison-result.md`, lines 76 and 90, expressly interpret the value as the **RTL source-closure identity** and make it a cross-simulator compatibility condition.

**Selected-source check**

At standalone source commit `70ca4217a417bd67c3a6d84a8010319c40812266`:

- `examples/rtl-cosim/m55-apb3/CMakeLists.txt`, line 30, selects `rtl/top.sv` as `VTOP`.
- The selected `rtl/top.sv` is 2,724 bytes and contains the complete reference module without another included RTL source.
- Its original-byte digest is:

  `sha256:553d9c27d8bd4b9c3d82727391cab37c05bd82ea9259c14f49bf4ed17dd55f0c`

For illustration, hashing the compact canonical JSON one-entry closure using the repository-relative path and the contract’s prefixed Digest syntax yields:

`sha256:caf0a80bb9980e7f3f6efe8b6bdab6764e33d2f43d8cb6f3e454fc9c43d329ec`

That is different from the raw-file hash. This arithmetic was read-only inspection of the selected Git object, not a build or qualification run. The illustration also exposes a related omission: line 116 does not fully fix the relative-path base and complete serialization of the closure preimage.

**Why implementation cannot proceed without a design decision**

Following build-receipt admission literally puts the raw file hash in the trust entry and enrollment projection. Following runtime/comparison literally puts a composite closure hash there. Choosing either meaning violates the other normative contract.

Consequently, independently implemented package validation, Studio admission, and external normalization can reject the same source candidate or compare different categories of identity. A one-file closure does not eliminate the conflict: hashing a source file and hashing a serialized record describing that file are different operations.

**Required repair**

Preserve the runtime’s source-closure meaning and make it exact:

- Define a single canonical `rtlSourceDigest` preimage, including the path base, exact owned RTL member set, pair shape, prefixed leaf-digest syntax, ordering, UTF-8 serialization, and outer SHA256 calculation.
- For the current reference, specify the single repository-relative member `examples/rtl-cosim/m55-apb3/rtl/top.sv`.
- Replace build-receipt line 100’s raw-entry equality with recomputation of the defined closure from the relevant `sourceFiles` entries, followed by equality with `selectedTrust.rtlSourceDigest`.
- State exactly how the source-provenance member agrees with that closure.
- Use the same identity in enrollment, retained provenance, comparison, and external normalization documentation.

**Repair witness**

Add a document-level fixture containing both the raw RTL byte hash and the expected composite closure digest. It should demonstrate that the closure digest is accepted across package/trust/enrollment/comparison and that substituting the raw leaf digest is rejected. Existing receipt schema validity alone does not exercise this cross-contract distinction.

---

### C2R1-I-002 — Major — The required public `generatedScriptDigest` has no defined preimage

**Affected scope**

M1 script preparation and direct execution in **STV-T003/STV-T004**, immutable hardware provenance and result projection in **STV-T006**, and subsequent retained evidence reads. M2 continues to rely on the same provenance format.

**Frozen evidence**

1. `design_draft.md`, line 201, requires the actual generated-script identity to be retained separately from stable installation identity and dynamic launch identity.
2. `contracts/runtime-and-evidence.md`, line 73, says to “Digest the generated scripts and retain that digest with the run.” It defines when `generatedScriptDigest` is null, but not the digest’s byte preimage.
3. `contracts/provenance.schema.json`, line 259, permits only Digest-or-null for this field; line 451 makes the field required. The schema supplies no aggregation or serialization rule.
4. `contracts/runtime-and-evidence.md`, lines 104 and 120, make the value part of the retained original provenance and its public projection.
5. The package has distinct `run.resc.in` and `capture.py.in` template members. The frozen contracts precisely define other composite identity inputs—such as the four-template object, stable installation identity, native qualification identities, and IntegrationLibrary closure—but contain no equivalent rendered-script preimage.

**Selected-source check**

At platform commit `7e6f91e385f836f0f0e944b8c830aee930f5c771`, `src/xverse/maestro/execution/process.py`, line 82, defines the public `FixedProcessInstallation.installation_digest` over a domain-prefixed object containing executable, arguments, working directory, environment, and file pins.

The plan correctly assigns that existing value to **`launchDigest`**. It therefore does not provide the missing `generatedScriptDigest` definition, and substituting it would erase the separation required by the frozen contract.

**Why this is a contract decision rather than routine coding mechanics**

The required field identifies multiple rendered files. The documents do not decide whether its preimage is:

- concatenated rendered bytes;
- an ordered list of file hashes;
- a filename-to-hash object;
- a manifest including sizes;
- or a larger set including generated platform/configuration files.

They also do not specify member names, ordering, inclusion rules, or byte treatment for that combined identity. These choices produce different public values for the same rendered scripts.

This is not a request to prescribe helper functions, local variable names, or hashing-loop implementation. The missing decision is the meaning of a persisted, versioned provenance field. As frozen, a verifier cannot determine from the contract whether a supplied `generatedScriptDigest` correctly identifies the rendered artifacts.

**Required repair**

Define one exact rendered-script manifest and digest rule in `contracts/runtime-and-evidence.md`, and reference it from the provenance schema:

- Enumerate the exact rendered members represented by the field.
- Use fixed relative member names.
- Specify original rendered-byte size and SHA256 for each member.
- Fix ordering, canonical serialization, and the outer hash calculation.
- State explicitly whether generated platform/configuration files participate.
- Preserve the existing null rule when preparation has not produced the complete required set.

A small versioned object with a sorted, closed file list would make the identity independently reproducible without exposing absolute staging paths. The repair must select a concrete representation rather than offer alternatives to the implementer.

**Repair witness**

Provide one synthetic rendered-script fixture with an expected digest. Its mutations should cover changing either script, member reordering where relevant, a missing or extra member, and a line-ending change. This is document/hash coverage; it need not run Renode or confer native acceptance.

## Other readiness conclusions

The following areas were reviewed and did not produce an additional design-level finding.

### Milestones, task exits, and allocation

The frozen Studio companion gives task-local dependencies and completion witnesses. It separates native qualification, enrollment, preparation, execution, evidence, and the actual browser workflow. In particular:

- STV-T006 permits evidence implementation after STV-T003 while explicitly postponing live verification until STV-T004.
- STV-T005 depends on the authoring, execution, and evidence work and requires real browser-to-native-to-evidence completion.
- M2 trace, external comparison, and rerun tasks retain their own exits.

The production allocation contains **84 unique repository/path pairs: 31 platform paths and 53 Studio paths**. I did not treat ordinary internal organization within those files as a new architectural decision or infer a need for a generic SDK/dispatch rewrite.

### Ownership and control

The frozen contract matches the inspected public source boundaries:

- `RuntimeContext` does not provide the proposed owner’s cancellation accessor; the plan explicitly supplies an owner event and callback checks.
- The public service can set cancellation before waiting for its operations lock.
- Studio’s existing stop/cancel envelope contains operation ID, kind, and signature, without an HTTP-acceptance timestamp.
- The plan accordingly measures the five-second cooperative budget from verified provider receipt/intent selection, defines the owner’s completion/control ordering, and preserves `RUN_TERMINAL_BEFORE_COMMAND` for accepted commands that arrive after completion.
- Public `OwnedChild` does not expose exit status; the plan keeps that value unavailable and preserves uncertain cleanup.

These are sufficiently concrete implementation instructions. Their future adverse tests remain necessary acceptance work, but their current `NOT_RUN` status is not a missing design decision.

### Qualification, package, and enrollment

Apart from C2R1-I-001, the reviewed contracts make the intended interchange substantially concrete: exact successful check rosters, embedded original ready/capture bytes, distinct native qualification identities, explicit receipt selection, current-input rechecks, four build facts, eight payload members, and independently selected trust.

The frozen verification-receipt and build-receipt examples passed the **document-only** schema checks and the canonical size/hash and shared-preimage checks I performed. This establishes internal consistency of those inspected examples, not native qualification or enrollment approval.

### Evidence, imports, and comparison

The contracts distinguish immutable records from current read-time integrity, define bounded original-byte imports, keep imported normalization claims separate from authenticity, and specify comparison precedence and expected-negative handling. The reference-only scope does not require a vendor Palladium parser or private-target inputs.

C2R1-I-001 remains material here because RTL closure equality is one of those explicitly defined compatibility gates.

## Full-read, hash, and isolation attestation

### Required reading — COMPLETE

I read the official persona and implementation-readiness standard in full:

- `/workspace/scratch/07665dbffb15/egm-upstream/agents/implementation_readiness.md`
- `/workspace/scratch/07665dbffb15/egm-upstream/resources/document_standards/implementation-readiness-standard.md`

I fully read **all 38 `requiredFullReads` entries, totaling 752,040 bytes**, including:

| Required group | Files |
|---|---:|
| Design, sources, baseline inventory, exact write allocation | 4 |
| Runtime, trust, reference XDL, Linux regression selection | 4 |
| Profile, capture, provenance schemas | 3 |
| Comparison, import, enrollment contracts and schemas | 6 |
| Argus protocol probe contract | 1 |
| Verification receipt contract, schema, examples | 3 |
| Installation identity contract and examples | 2 |
| Qualification identity contract and examples | 2 |
| Build receipt contract, schema, examples | 3 |
| Frozen Studio companion spec, plan, tasks, acceptance | 4 |
| Six reference XDL templates | 6 |
| **Total** | **38** |

Text was read in bounded chunks. Large JSON documents were also inspected in complete compact serialization without dropping keys or values; their original bytes were independently hash-checked. Truncated required-read output was completed in subsequent bounded reads. No required full read remains incomplete.

### Hash verification — COMPLETE

I verified every manifest member’s actual byte size and SHA256, and repeated the verification at the end:

- **60 manifest members checked**
- **0 missing, size-mismatched, or hash-mismatched members**
- Target SHA256 matched the supplied value.
- Content-set SHA256 matched the supplied value, recomputed from the canonical sorted-key compact JSON serialization of `files`.

### Selected source inspection

Read-only source inspection used the pinned commits:

- Platform: `7e6f91e385f836f0f0e944b8c830aee930f5c771`
- Studio: `00569aaef5bf5a52de5199cd6ffa947656af7989`
- Standalone reference: `70ca4217a417bd67c3a6d84a8010319c40812266`

Inspected seams included public process ownership and execution runtime, Studio installed-provider ownership/descriptor precedent, frozen rerun admission, command publication/reconciliation, and the standalone runner/CMake/RTL source. Source inspection was used to ground contract actionability, not to substitute historical code for planned implementation.

### Isolation and execution limits

- No edits or report-file writes were performed.
- No builds, application tests, native execution, or browser tests were performed.
- Only read-only document/schema/hash arithmetic was executed.
- No personal-context/history lookup was performed.
- No prior review contents, review-status contents, unfrozen plans, or other agents’ reports/statuses were consulted.
- No collaboration/status/message tools or subagents were used.

**Final disposition: COMPLETE review; 0 Blockers, 2 Majors, 0 Nits; M0–M2 is not yet ready under the zero-DESIGN-choice standard.**
