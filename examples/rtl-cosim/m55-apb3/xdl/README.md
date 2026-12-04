# Reference XDL graph for the M55/APB3 fixture

These six `xverse.io/xdl/v1alpha1` resources are the platform feature 024 reference graph defined
by [contracts/reference-xdl.md](../../../../specs/024-rtl-verification-studio/contracts/reference-xdl.md).
They replace the earlier illustrative four-resource description, whose observation flow, two
targets and lifecycle prose are not admitted. All resources use namespace `org.xverse.studio.rtl`
and the existing five XDL kinds; there is no new resource kind and no "IP" resource.

| File | Kind / name | Version | Role |
| --- | --- | --- | --- |
| `component.xdl.yaml` | Component / `reference-firmware` | 1.0.0 | Software identity; empty interfaces, endpoints and parameters |
| `system.xdl.yaml` | System / `m55-reference` | 1.0.0 | One `mcu` node; logical `firmware`, `cpu` and `ip` identities; no flows |
| `deployment.xdl.yaml` | Deployment / `local-reference` | 1.0.0 | One process target, three bindings, three declared artifacts |
| `scenario.xdl.yaml` | Scenario / `reference-case` | 1.0.0 | One start step, one capture observer, one fixed assessment metric, the RTL extension |
| `experiment-lite-profile.xdl.yaml` | Profile / `experiment-lite` | 0.1.0 | Existing `io.xverse.experiment` contract the compiler requires |
| `rtl-verification-profile.xdl.yaml` | Profile / `rtl-verification` | 1.0.0 | Closed `io.xverse.verification.rtl` contract ([profile README](../../../../xdl/profiles/rtl-verification-v1.README.md)) |

APB and IRQ wiring are fixed by the RTL Profile and the native fixture. They are not X-COM
communication flows. All three bindings use the single `rtl-process-target`. Binding count does not
equal process count: only the provider's CPU start phase acquires a native process.

## Static form: artifact tokens are deliberately unresolved

The files carry the static blueprint form from
[enrollment-authoring.md §4](../../../../specs/024-rtl-verification-studio/contracts/enrollment-authoring.md).
The fixed default case is filled in (`caseId: poll-and-irq`, `irq.connected: true`,
`trace: {format: none}`). All six artifact tokens stay unresolved at every place they occur:
`{{FIRMWARE_DIGEST}}`, `{{FIRMWARE_URI}}`, `{{MODEL_DIGEST}}`, `{{MODEL_URI}}`,
`{{BUILD_RECEIPT_DIGEST}}` and `{{BUILD_RECEIPT_URI}}`. They occur in the Deployment artifacts and
the Scenario RTL extension. No placeholder or synthetic digest is committed here.

Because the tokens are unresolved, these files **deliberately fail XDL validation**. Validate them
from the repository root with both Profile schemas registered explicitly:

```sh
uv run --frozen xdl validate --format json \
  --profile-schema xdl/profiles/experiment-lite-v0.1.schema.json \
  --profile-schema xdl/profiles/rtl-verification-v1.schema.json \
  examples/rtl-cosim/m55-apb3/xdl/*.xdl.yaml
```

The expected result is `valid: false` and exit status 1. The six diagnostics sit at the Deployment's
`/spec/artifacts/{0,1,2}/{digest,sourceRef}`. If only the Deployment tokens are resolved, the
Scenario still fails Profile validation at its five artifact identity leaves. An unresolved token
is a preflight failure. It is never coerced into an executable value.

The token values come from host enrollment. Enrollment supplies the actual firmware ELF, native
model and build-receipt bytes. Admission checks them against an independent trust record. Each
digest is `sha256:` plus 64 lower-case hex characters, and each URI is
`urn:xverse:artifact:sha256:<the same hex>`. Substitution is a typed tree operation on these leaves,
never text replacement. The only other variable leaves are the case (`poll-and-irq` or
`irq-disconnected`, with `irq.connected` true only for `poll-and-irq`) and the admitted trace mode.
`metadata.description` may be added as uninterpreted presentation text.

## What the platform checks

`tests/test_rtl_verification_profile.py` runs each check below through the public XDL compiler and
the public Maestro inspection and lifecycle-planning APIs:

- The parsed files equal the contract templates under the static substitution.
- With the retained probe's synthetic, non-executable identities, all four case/trace combinations
  compile, inspect to exactly the three logical units, and plan the nine-phase graph. They reproduce
  the recorded probe plan and input-semantic digests.
- Identical bytes, the CLI route, re-serialization, comments and description-only edits keep the
  same plan and input-semantic digests. Executable edits change them.
- Unknown fields, wrong Profile versions or schema references, different bus, clock or reset values,
  host paths and an extra runtime unit or target are rejected before any launch.
- Register, memory, IRQ and reset constants agree with `firmware/`, `rtl/top.sv`, `platform.repl`,
  `sim/` and the pinned IntegrationLibrary `apb3.cpp`.

Some executable edits are still ordinary valid XDL, for example a changed lifecycle label, step
action, observer or metric string. The finite production mapper (Studio STV-T003) rejects these by
exact template comparison. Static validity, enrollment, readiness, execution authority and runtime
success remain separate facts. These files grant none of them.

`mailbox.schema.json` is retained from the original fixture port as a descriptive shape of the four
mailbox words. The reference graph does not reference it: the observer declares
`urn:xverse:hardware-capture:1.0`, which covers the seven captured words. The register, memory,
clock and IRQ contract is defined in design §5 and §8 of the
[feature 024 design](../../../../specs/024-rtl-verification-studio/design_draft.md). No CPU cycle
accuracy, wall-clock rate, full-SoC timing or Palladium parity is claimed.
