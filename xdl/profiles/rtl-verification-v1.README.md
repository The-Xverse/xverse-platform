# `io.xverse.verification.rtl` Profile v1

**Maturity:** prototype. The profile is reference-only. It admits exactly one owned fixture
contract, `m55-apb3-reference-v1`. Schema validity is not enrollment, readiness, execution
authority or runtime success.

| Item | Value |
| --- | --- |
| Extension namespace | `io.xverse.verification.rtl` |
| Profile resource version | `1.0.0` |
| Payload `version` | `"1.0"` (string) |
| Schema `$id` / Profile `schemaRef` | `https://xverse.io/profiles/rtl-verification/v1/schema.json` |
| Schema file | [`rtl-verification-v1.schema.json`](rtl-verification-v1.schema.json) (JSON Schema Draft 2020-12) |
| Contract reference | `urn:xverse:verification:m55-apb3-reference:v1` |
| Provider ID | `renode.verilator` |
| Attachment point | `extensions.io.xverse.verification.rtl` on the selected Scenario |
| Normative source | Feature 024 [design §5](../../specs/024-rtl-verification-studio/design_draft.md#5-canonical-model-and-closed-profile-contract) and [contracts/rtl-profile.schema.json](../../specs/024-rtl-verification-studio/contracts/rtl-profile.schema.json) |

The published schema has the same validation keywords as the reviewed contract schema. Only its
`title` and `description` annotations differ. The profile adds no XDL resource kind and does not
change the core metamodel. It uses an ordinary Profile resource with `extensionNamespace`
`io.xverse.verification.rtl`, `compatibleApiVersions: [xverse.io/xdl/v1alpha1]` and
`conflictPolicy: reject`. A complete reference graph also needs the existing
`io.xverse.experiment` Profile v0.1.0. See
[contracts/reference-xdl.md](../../specs/024-rtl-verification-studio/contracts/reference-xdl.md).

## Closed payload

Every object rejects unknown keys, and every listed field is required. Integers, booleans and
strings are not coerced: `"100"`, `0` for `false` and `"true"` for `true` are all rejected.

| Field | Admitted value |
| --- | --- |
| `version` | exactly `"1.0"` |
| `contractRef` | exactly `urn:xverse:verification:m55-apb3-reference:v1` |
| `providerId` | exactly `renode.verilator` |
| `fixtureIdentity` | exactly `m55-apb3-reference-v1` |
| `firmwareArtifact`, `modelArtifact` | `{uri, sha256}`. `uri` is a URN, so host paths and `file:` URLs are rejected. `sha256` is `sha256:` plus 64 lower-case hex characters |
| `buildReceiptDigest` | `sha256:` plus 64 lower-case hex characters |
| `caseId` | `poll-and-irq` or `irq-disconnected` |
| `cpu` | `{model: cortex-m55, endian: little, performanceMips: 100}` |
| `memory` | ROM base 0, size 65536. RAM base 536870912, size 65536. Mailbox base 536870912, size 16 |
| `bus` | `{kind: apb3, base: 1073741824, size: 256, dataBits: 32, addressBits: 8, alignment: 4, waitStates: false, errorResponse: false}` |
| `clock` | `{ipHz: 1000000, resetPolarity: active-high, assertedResetCycles: 1, releasedResetCycles: 1}` |
| `irq` | `{modelLine: 0, nvicLine: 0, connected}`. `connected` is `true` for `poll-and-irq` and `false` for `irq-disconnected` |
| `execution` | `{virtualDurationNs: 110000000, wallTimeoutSeconds: 30, startupTimeoutSeconds: 10, cleanupTimeoutSeconds: 5}` |
| `trace` | `{format: none}`, or the M2-only `{format: vcd, maxBytes: 8388608, maxCycles: 110000, signalSet: reference-public-v1}` |

The fixed values come from the ported fixture sources:

- `firmware/main.c` supplies the register offsets and the mailbox words.
- `platform.repl` and `firmware/link.ld` supply the memory map, CPU and IP aperture.
- `platform.repl` and `sim/renode_adapter.cpp` wire IRQ line 0 to NVIC 0, and
  `firmware/startup.c` installs the vector-table IRQ0 slot.
- `rtl/top.sv` defines the 8-bit address and 32-bit data bus, with no wait states and no error
  response.
- `apb3.cpp::APB3::reset` in the pinned Renode 1.17.0 IntegrationLibrary drives reset active-high
  for one tick and then releases it for one tick.

No other reset or clock values are admitted. The payload declares no command, script, host path,
credential or execution permission.

## Explicit registration

Schemas are never fetched or discovered from imported content. Pass both Profile schema files
explicitly to the compiler. Use `--profile-schema` on the `xdl` CLI, `profile_schema_paths` in
`compile_experiment_sources`, or `SchemaPin` entries in `InspectionHost.schemas`:

```sh
uv run --frozen xdl experiment compile --format json \
  --profile-schema xdl/profiles/experiment-lite-v0.1.schema.json \
  --profile-schema xdl/profiles/rtl-verification-v1.schema.json \
  <six resolved resource files>
```

If the RTL schema is omitted, the compile fails with `XDL-SEMANTIC-PROFILE-SCHEMA-MISSING`. A
`schemaRef` for any other version fails the same way. A payload that violates the schema fails
with `XDL-SEMANTIC-EXTENSION-SCHEMA` at the offending JSON pointer.

## Rejection cases and boundary

`tests/test_rtl_verification_profile.py` runs the rejection cases through the public compiler.
They cover unknown top-level and nested fields, wrong payload versions and a missing version, and
other contract, provider or fixture identities. They also cover a different bus width, address
width, alignment, wait-state or error mode, aperture or bus kind, and any change to clock
frequency, reset polarity or reset cycles. Memory, CPU and execution changes, IRQ line changes,
non-boolean `connected` values and case/IRQ mismatches are rejected too. So are unknown cases,
trace objects with extra fields or other limits, and artifact URIs that are host paths, `file:`
URLs or shell text.

The schema validates one extension payload. It does not compare the remaining XDL graph with the
reference templates. It also does not check that the Deployment and Scenario artifact identities
agree, or that a URI's hex matches its digest. Those checks belong to the finite production mapper
and host enrollment in Studio (STV-T002/STV-T003), before any native acquisition.
