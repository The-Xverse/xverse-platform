# Round 4 — Implementation Readiness Review

**Verdict: NOT READY.** One Major finding remains in the M0 package-to-enrollment contract. The review is complete.

**Target SHA-256:** `7b7779d00debabb3634e819988e53e10b64be6505ec8b175574f6c7b44609407`

**Counters:** Blocker **0** · Major **1** · Nit **0** · Required full reads **24/24** · Manifest size/hash checks **40/40** · Hash mismatches **0**

## G4-I-001 — Major — The trusted verification receipt has no defined bytes or admission binding

**Affected scope:** RV-T004 and STV-T002; `contracts/runtime-and-evidence.md:13–17`, `contracts/trust-record.md:11–24,34–38`, and `contracts/enrollment-authoring.md:31`.

The trust format requires `verificationReceiptDigest`, defined as the digest of a “retained exact test receipt.” Every independently named digest must match the admitted build, and the enrollment projection says this digest is rechecked during admission. However, the package contract admits exactly eight named members and prohibits any other file. None is a verification receipt. The build receipt contains only a prose-defined `verification` value described as “test IDs/counts/status”; the contract does not define this value’s precise shape or say that its canonical bytes—or the entire build receipt—are the bytes hashed by `verificationReceiptDigest`. There is also no separate receipt path binding among the launcher options.

This is not supplied by the actual reference source. At reference revision `70ca4217a417bd67c3a6d84a8010319c40812266`, `examples/rtl-cosim/m55-apb3/run.py:258–268,327–346,362–367` writes a legacy, per-invocation `build-dir/evidence/<run-id>/result.json`. Its contents depend on the invoked operation. The new contract does not select which receipt is authoritative, define how the added direct-capture qualification enters it, or connect its original bytes to the portable bundle.

**Impact:** An implementer must choose among incompatible trust formats: hash the legacy result file, the whole portable build receipt, or a newly designed verification object. The producer and enrollment consumer cannot independently implement the required digest recheck from the frozen specification. Treating the trust value as an unchecked opaque label would weaken the stated admission contract.

**Required repair:** Define the verification receipt’s exact closed shape, serialization and digest preimage, which successful checks it must bind, and its original-byte location. State explicitly whether it is an existing package member, a defined embedded object, or an additional member; amend the fixed-member contract if necessary. Specify how package creation selects and rejects stale or incomplete receipts and how enrollment recomputes the digest. Include a concrete valid example and refusal cases for changed, missing, wrong-build and incomplete verification receipts.

## Other readiness conclusions

The specified finite XDL graph, nine-phase public lifecycle, original-handle cleanup, asynchronous control ordering, enrollment application flow, separate Argus evidence, bounded trace protocol, import/comparison persistence and milestone dependencies provide actionable implementation direction. Relevant source inspection confirmed that the selected Studio baseline supports installed providers, `BackendTask`, the signed command channel, revision-checked document saves and the cited public Maestro interfaces.

I did **not** count the unexecuted direct Renode recipe as an unspecified design: its M0 qualification cases and stop conditions are explicit. Successful M0 qualification remains required before M1. M3a public-source integration and M3b private-target intake remain separately gated and do not themselves block M0–M2.

## Read, integrity and isolation attestations

- Read the Implementation Readiness persona and standard, the manifest, and **every one of the 24 `requiredFullReads` entries in full**, including all six XDL templates. Required reads were completed across bounded ranges; no required content remains unread.
- Verified the exact byte size and SHA-256 of **all 40 manifest members**, including a final recheck. The canonical target hash matches the supplied SHA.
- Checked the selected platform and Studio HEADs: `7e6f91e385f836f0f0e944b8c830aee930f5c771` and `00569aaef5bf5a52de5199cd6ffa947656af7989`. Reference source inspection used `git show` at `70ca4217a417bd67c3a6d84a8010319c40812266`.
- Maintained read-only isolation: no writes, tests, builds, native execution, browser activity, edits or commits; no other review rounds/reports, later canonical documents, personal context, memory, private author answers, collaboration calls or agent-status tools were consulted.
