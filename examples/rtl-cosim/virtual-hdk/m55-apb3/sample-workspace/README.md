# Sample developer workspace (virtual HDK `m55-apb3-reference-hdk`)

A small stand-in for an embedded developer's firmware project. It drives the reference APB3 IP
through a minimal driver (`src/ip_driver.c`) and reports through the verdict mailbox at the
start of RAM, following the reference firmware of feature 024
(`examples/rtl-cosim/m55-apb3/firmware/main.c`). It is used by the 025 developer-lane tests and
live procedures; copy it (together with `../include/`) when you want to experiment.

## Layout

| Path | Content |
| --- | --- |
| `CMakeLists.txt` | Five cross-compiled ELF targets (Arm GNU toolchain; no host compiler) |
| `link.ld` | Byte copy of `examples/rtl-cosim/m55-apb3/firmware/link.ld` (SHA-256 `56ce24631d81c9f1572c6744e5a3b0a1b0efc5e6c28a0b3fbac468ff8c63bde7`) |
| `src/startup.c` | Byte copy of `examples/rtl-cosim/m55-apb3/firmware/startup.c` (SHA-256 `ca7aac830b42dc282e319c3e1e78f9ff9d37f6e36d4399b3f8264b7dd419f58d`) |
| `src/main.c` | Reference test sequence using the driver; probe hooks in probe builds |
| `src/ip_driver.h`, `src/ip_driver.c` | `ip_read`, `ip_write`, `ip_wait_done` |
| `.vscode/tasks.json` | VS Code tasks "configure sample" and "build firmware-v1" |

The register header `xverse_ref_ip.h` is shipped in the HDK and found at `../include/`.

## Build

```text
cmake -S . -B build
cmake --build build                      # all five ELFs
cmake --build build --target firmware-v1 # one ELF
```

The ELFs are written to `build/firmware-<name>.elf`. `build/` is ignored by the repository.

| Target | Defines | Purpose |
| --- | --- | --- |
| `firmware-v1` | `XVERSE_DX_VARIANT=1` | driver poll limit 10000 |
| `firmware-v2` | `XVERSE_DX_VARIANT=2` | driver poll limit 20000 (the only difference from v1) |
| `firmware-probe` | `XVERSE_DX_VARIANT=1 XVERSE_DX_PROBE=1` | probe hooks; IRQ phase with interrupts masked until the IRQ is pending |
| `firmware-probe-live-irq` | as `firmware-probe` plus `XVERSE_DX_PROBE_LIVE_IRQ=1` | probe hooks; reference IRQ phase with interrupts enabled |
| `firmware-probe-delay` | as `firmware-probe` plus `XVERSE_DX_PROBE_DELAY=20000` | CPU-only delay loop between the first `START` and the first `STATUS` poll |

Every ELF holds an initialized `.data` marker (`dx_data_marker`) that the startup code copies
from ROM to RAM; `main` fails with code `0x0d` if it was not copied.

Probe hooks are empty, never-inlined functions intended as breakpoints:
`dx_probe_before_id_read`, `dx_probe_before_start`, `dx_probe_after_start` (all probe builds),
`dx_probe_irq_pending` (`firmware-probe` only: the IRQ is pending in the NVIC, interrupts
masked) and `dx_probe_irq_armed` (`firmware-probe-live-irq` only: `START|IRQ_ENABLE` written,
interrupts enabled). In probe builds the mailbox `result` holds `P`, the number of `STATUS`
reads the first operation needed until `DONE`.

## Expected outputs

Mailbox `{verdict, irq_count, result, stage}` after a developer `kind=run` session of 110 ms:

| ELF | Platform | Expected mailbox |
| --- | --- | --- |
| `firmware-v1`, `firmware-v2` | with IRQ (`platform.repl`) | `{0x600d600d, 1, 0x23456789, 8}` |
| `firmware-v1` | without IRQ (`platform-no-irq.repl`) | `{0xbad00008, 0, 0x00000001, 6}` |
| `firmware-probe` | with IRQ | `{0x600d600d, 1, P_base, 8}` |
| `firmware-probe-live-irq` | with IRQ | `{0x600d600d, 1, P, 8}` (same first-phase `P`) |
| `firmware-probe-delay` | with IRQ | `{0x600d600d, 1, P_delay, 8}` |

Failure verdicts are `0xbad00000 | code`: `1` wrong IP identity, `2` reset state, `3` first
`DONE` poll timed out, `4`-`7` result/pending/IRQ-count/clear checks, `8` IRQ not taken,
`9`/`0x0a`/`0x0b` IRQ-phase checks, `0x0c` spurious interrupt, `0x0d` `.data` marker not
initialized, `0x0e` masked-phase `DONE` poll timed out (probe builds), `0x0f` unexpected
exception (startup code).

## VS Code usage

Open this directory (or a copy of it next to a copy of `../include/`) as a VS Code workspace.
Run the task **build firmware-v1** (it configures first). With X-Verse Studio's DX launcher
running, `xverse-dx ide-init --build-task "build firmware-v1" --elf build/firmware-v1.elf`
previews the debug configuration and `--write` creates it; `xverse-dx run --elf
build/firmware-v1.elf` runs the ELF against the HDK and Studio shows the session. Debugging
attaches Cortex-Debug to the session's isolated GDB endpoint; the IP register aperture is not
readable from the debugger unless the session was started with explicit opt-in.
