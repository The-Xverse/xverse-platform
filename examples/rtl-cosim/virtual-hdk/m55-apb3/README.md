# X-Verse virtual HDK `m55-apb3-reference-hdk`

A virtual hardware development kit (HDK) lets an embedded developer run fresh Cortex-M55
firmware against the trusted reference RTL model of feature 024 (Renode + Verilator) without
re-qualifying the hardware. This release format is `xverse.virtual-hdk/1.0`
(`specs/025-virtual-silicon-dx/contracts/hdk.md` in the X-Verse platform repository).

**Status:** prototype for feature 025 (Virtual Silicon Developer Experience). Developer-lane
results are exploratory evidence; they are never a formal verification verdict.

## What the release contains

An HDK is an immutable data release. It contains no script, template or command:

| Path | Content |
| --- | --- |
| `hdk-manifest.json` | Closed manifest: identities, provenance, model ABI, file digests, limitations, notices |
| `docs/LICENSE-NOTICES.md` | License notices of the shipped components |
| `docs/README.md` | This file |
| `include/xverse_ref_ip.h` | C register header of the reference APB3 IP and the verdict mailbox |
| `model/libVtop.so` | Verilated reference RTL model (trusted native code) |
| `platform/platform.repl`, `platform/platform-no-irq.repl` | Reviewed Renode platform descriptions (memory map, IP aperture, IRQ wiring) |
| `provenance/build-receipt.json`, `provenance/reference-provenance.json` | Build and source provenance copied intact from the admitted M0 bundle |

Directories are mode 0555 and files 0444. The two platform descriptions must equal the
reviewed reference descriptions byte for byte; X-Verse Studio refuses any other.

## Reference target

| Property | Value |
| --- | --- |
| CPU | Renode `cortex-m55` |
| ROM / RAM | 64 KiB each at `0x00000000` / `0x20000000` |
| Verdict mailbox | first 16 bytes of RAM (`verdict`, `irq_count`, `result`, `stage`) |
| RTL peripheral | APB3 register aperture `0x40000000`-`0x400000ff`, aligned 32-bit MMIO |
| Interrupt | NVIC IRQ0 |
| RTL clock | 1 MHz virtual clock |

Register offsets, control/status bits, the IP identity value and the mailbox layout are in
`include/xverse_ref_ip.h`.

## Building an HDK (host operator)

The builder `build_hdk.py` and the sample workspace are not part of the release; they live in the
X-Verse platform repository at `examples/rtl-cosim/virtual-hdk/m55-apb3/`. The builder runs on the
workstation from a clean commit of that directory and copies the three source files exactly as
committed (their git blob ids must equal the blobs at the recorded `platformRevision`). It reads the
admitted M0 reference bundle, the formal host trust record that selects it and the pinned
Renode 1.17.0 runtime; it builds and executes nothing from the bundle and uses no network.

```text
python3 examples/rtl-cosim/virtual-hdk/m55-apb3/build_hdk.py \
  --bundle <qualified M0 bundle directory> \
  --formal-trust <formal host trust record> \
  --renode-root <pinned Renode 1.17.0 portable root> \
  --hdk-version 1.0.0 \
  --output build/virtual-hdk/m55-apb3-reference-hdk-1.0.0
```

On success it prints one JSON line with `hdkManifestDigest`, `output` and `trustCandidate`.
On refusal it exits 3 (2 for usage errors), prints one line `<CODE>: <reason>` on stderr and
writes nothing. The refusal codes and the order of the checks are defined in `hdk.md` §6.

## Trust

The manifest never vouches for itself. Authority comes only from a separate operator trust
record (`xverse.virtual-hdk-trust/1.0`) stored outside the HDK and selected when Studio's DX
launcher starts. The builder writes a candidate next to the output
(`<output>.trust-candidate.json`, note "Candidate written by build_hdk.py; review before use.").
The operator reviews it, copies it to its own location and names it in the developer policy.

## Sample workspace

`sample-workspace/` (platform repository, `examples/rtl-cosim/virtual-hdk/m55-apb3/sample-workspace/`;
not shipped in the release) is a stand-in for a developer's firmware project. It builds five ELFs with
the Arm GNU toolchain and CMake (no host compiler is needed):

| Target | Purpose |
| --- | --- |
| `firmware-v1`, `firmware-v2` | the incremental loop: two builds that differ only in the driver's poll limit |
| `firmware-probe` | debugger probe hooks and a masked-IRQ phase (pause qualification) |
| `firmware-probe-live-irq` | probe hooks with the reference (unmasked) IRQ phase |
| `firmware-probe-delay` | probe build with a CPU-only delay loop (clocking witness) |

See `sample-workspace/README.md` for the expected outputs and the VS Code usage. Build output
goes to `sample-workspace/build/`, which the repository ignores.

## Limitations

- Reference APB3 IP and memory map only; not a user SoC.
- Debug halt and MMIO semantics are qualified only by DX-AC09/DX-AC10 evidence.
- No SVD is shipped; peripheral views are intentionally unavailable.
- Linux x86_64 only; the model library needs only standard system libraries.
- The Verilator runtime is licensed LGPL-3.0-only OR Artistic-2.0. The LGPL-3.0 text
  incorporates the GPL-3.0 by reference; the GPL-3.0 text is not part of the Verilator 5.032
  source tree and is not shipped in this release.
