# Cortex-M55 firmware + actual IP RTL

This experimental X-Verse branch demonstrates a firmware-driven IP verification path:
an Arm Cortex-M55 **CPU model** in Renode executes a bare-metal ELF, while Verilator
executes the **actual SystemVerilog** of an original reference arithmetic IP. The native
bridge carries register accesses to RTL and an interrupt back to the firmware's handler.

The reference is intended to establish the integration before connecting an existing HAL
and SoC IP. It is not the user's IP, MCU platform, or Palladium test suite. Validation status
and exact evidence are recorded in the [feature 024 validation record](../../../specs/024-rtl-verification-studio/validation.md).
This fixture was ported unchanged in behavior from the standalone reference source
`70ca4217a417bd67c3a6d84a8010319c40812266` (former branch-local feature label 022, which is
unrelated to SDK feature 022); its original and successor hashes are retained under feature 024.

## What the example checks

The RTL exposes operands, START/BUSY/DONE, a result, IRQ enable, and W1C interrupt pending.
Firmware first checks reset state and a polling addition with 32-bit overflow. It then
enables NVIC IRQ0, starts a second operation, enters its interrupt handler, acknowledges
the RTL, and checks the result. A second test disconnects the IRQ and requires the firmware
to report its specific timeout failure even though the RTL completed the computation.

| Property | Reference value |
|---|---|
| CPU | Renode `cortex-m55`, modeled 100 MIPS |
| ROM / RAM | 64 KiB each at 0x00000000 / 0x20000000 |
| RTL peripheral | APB3, 0x40000000–0x400000ff, aligned 32-bit MMIO |
| RTL clock / reset | 1 MHz virtual clock, active-high reset |
| Interrupt | One sticky level, connected to NVIC IRQ0 |
| Verdict mailbox | 0x20000000; PASS 0x600d600d; FAIL 0xbad00000 OR failure code |
| Transport | Renode native shared-library integration |

The [feature 024 design](../../../specs/024-rtl-verification-studio/design_draft.md) (§5 and §8)
defines all registers, timing within the sample IP, mailbox fields, and failure semantics.

## Prerequisites

Use Linux x86-64 with Python 3.11+, a C/C++ compiler, Make, CMake 3.24+, Verilator, and an
`arm-none-eabi-gcc` that supports Cortex-M55. The recorded environment used Verilator 5.032,
Arm GCC 14.2.1, CMake 3.31.6, Python 3.12, and Robot Framework 6.1. Other compiler/tool
combinations are not qualified by that run.

The [dependency lock](dependencies.json) fixes **Renode 1.17.0** and the upstream CMake helper.
Download the Linux portable distribution from the
[official Renode release](https://github.com/renode/renode/releases/tag/v1.17.0), verify the
archive SHA-256 against the lock, and extract it outside this repository. Use its bundled
`plugins/IntegrationLibrary`; mixing runtime and bridge releases is unsupported here.
Install the Python test dependencies listed by that release in a virtual environment, and
activate it so `python`, `python3`, and `renode-test` use the same environment.
Use checkout, dependency and build paths without whitespace or special punctuation;
this reference uses Renode's typed `@path` tokens and rejects unsupported path characters.

Clone the upstream helper at the exact pinned revision:

```sh
git clone https://github.com/antmicro/renode-verilator-integration.git /your/deps/renode-verilator-integration
git -C /your/deps/renode-verilator-integration checkout c9692ca32c8c160e0c268bd0f5207359cee1626d
```

These are explicit setup operations. The example's build and test runner never downloads
or installs dependencies. No Arm CPU RTL or commercial CPU model is required by this fixture.

### Pinned upstream build compatibility fix

The 1.17.0 portable IntegrationLibrary contains an obsolete three-argument socket `connect`
call, while its socket header requires `SocketConnectionArgs*`. That unused socket method
still prevents the native library from compiling. CMake checks the exact original source
SHA-256, copies that one source into the build directory, and applies a narrow compatibility
substitution. The installed Renode sources remain untouched. The source hash guard refuses
an unexpected dependency instead of silently patching it. See CMakeLists.txt and the feature 024
[sources record](../../../specs/024-rtl-verification-studio/sources.md). Socket transport remains
outside this example's supported scope.

## Run the complete reference test

From the repository root, with the prerequisites on PATH:

```sh
python examples/rtl-cosim/m55-apb3/run.py all \
  --renode-root /your/deps/renode_1.17.0-portable \
  --rvi-root /your/deps/renode-verilator-integration
```

The runner checks dependency identities, builds the ELF/native library/RTL test, executes
the standalone RTL test, and runs both headless firmware tests. It validates explicit Robot
results, not just Renode's exit code. A successful run reports `all: PASS` and the path to
its `result.json`. Every invocation gets a new evidence directory under `build/m55-apb3`.

Other operations are `check` (prerequisites only), `build`, `test-rtl`, and `test-cosim`.
Tests require a successful recorded build and reject changed inputs or binary hashes.
`--build-dir` selects a separate output directory; use a separate directory for concurrent
runs. `--timeout-seconds` bounds each external command (default 120, range 1–900).

Run the Python failure-handling tests independently:

```sh
python -m unittest discover \
  -s examples/rtl-cosim/m55-apb3/tests -p 'test_*.py' -v
```

### Outputs

| Output | Meaning |
|---|---|
| `firmware.elf` | Reference Cortex-M55 binary with symbols |
| `libVtop.so` | Actual reference RTL compiled for Renode native loading |
| `rtl_test` | Standalone RTL behavioral contract test |
| `build-identity.json` | Input, dependency, compiler, and binary identity for the successful build |
| `evidence/<run>/result.json` | Commands, outcomes, versions, source/output hashes and limitations |
| `evidence/<run>/robot_output.xml` | Individual firmware/interrupt test verdicts |
| `evidence/<run>/log.html`, `report.html` | Renode/Robot diagnostics |

Generated binaries and traces are local build outputs. The initial fixture does not enable
waveform dumping; add an explicitly bounded VCD/FST option when a concrete debug case needs it.
An incomplete run, skipped test, timeout or missing prerequisite is a failure. A prerequisite
check alone never produces a co-simulation claim. On failure inspect the JSON and command log;
mailbox offsets +4/+8/+12 retain IRQ count, last result and firmware stage.

## Relationship to X-Verse

The [`xdl/` declarations](xdl/README.md) are the feature 024 six-resource reference graph
(Component, System, Deployment, Scenario, and the experiment-lite and RTL-verification
Profiles). As committed they deliberately keep the six artifact tokens unresolved, so they
are inspectable but **fail validation until an enrolled build tuple is applied**; that refusal
is the intended static-blueprint state, not a defect. The fixture runner does not consume XDL,
and no Maestro runtime, X-COM protocol or core schema is changed. A valid compiled graph proves
static compatibility only; it does not assert provider admission, enrollment or execution
readiness.

## Connect your actual IP and HAL next

1. **Describe the real bus:** APB/AHB/AXI version, address/data widths, transfer sizes, wait/error
   behavior, whether the IP initiates DMA, and the register aperture. The upstream native APB3
   helper has an eight-bit address and no checked PSLVERR path. An arbitrary APB IP does not
   automatically fit this sample; AHB needs a different integration path.
2. **Describe the MCU environment:** firmware link addresses, startup/vector table, NVIC mapping,
   clocks/reset, TrustZone state, RAM/ROM and all peripherals touched by boot/HAL code.
3. **Bind the real RTL:** replace the reference top through a target-specific wrapper and adapt
   the transactor only after establishing its access, interrupt and time contract. Retain the
   original IP RTL and capture its source identity.
4. **Load the actual test ELF:** reuse the HAL and tests where the platform and instruction
   support allow it. This example's two additions are infrastructure tests, not user test coverage.
5. **Compare with Palladium:** use the same functional assertions and test vectors, then
   investigate differences. CPU-cycle timestamps, arbitration, caches, DMA and peripheral
   service latency are not automatically comparable when the CPU is modeled.

This reference can establish local functional register/IRQ verification. Full SoC timing,
CPU microarchitecture, multiple clocks/CDC, analog behavior, unknown-state propagation, power
and fault-coverage claims need their own environment and evidence. A later platform provider
must also implement the accepted lifecycle, ownership, time and evidence contracts.
