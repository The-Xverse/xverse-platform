# Contract — VS Code templates (non-destructive generation)

Status: PLANNED. Requirements: DX-FR-005, DX-FR-008. Task: DX-T007 (`SDX/cli/ide.py`, `ide-init` in `SDX/cli/main.py`). Acceptance: DX-AC06, DX-AC07, DX-AC10. Exact templates: [`ide-templates/launch.json.template`](ide-templates/launch.json.template), [`ide-templates/tasks.json.template`](ide-templates/tasks.json.template); `SDX/cli/ide.py` embeds them as byte-identical constants (`test_embedded_templates_match_contract`).

## 1. Pinned debugger front end
Cortex-Debug **1.12.1** (`marus25.cortex-debug`), VSIX SHA-256 `f315306b5d964c1e40d2802fdf8aa2ec86c62c0a73477d46964666a8381da71f`. Install: `sha256sum marus25.cortex-debug-1.12.1.vsix` must print that value, then `code --install-extension marus25.cortex-debug-1.12.1.vsix`. Installing it also fetches its four extension dependencies (`mcu-debug.debug-tracker-vscode`, `mcu-debug.memory-view`, `mcu-debug.rtos-views`, `mcu-debug.peripheral-viewer`) from the marketplace at their current versions (network needed; not pinned by 025). DX-T009 records each installed dependency's version and VSIX SHA-256 (`code --list-extensions --show-versions` plus the cached VSIX files) in the DX-AC07 evidence; DX-AC07 is valid only for that recorded set (OI-13). The generated configuration enables none of their features (no `rtos`, no SVD, live watch off). GDB: Arm GNU Toolchain 14.2.Rel1 `arm-none-eabi-gdb` 15.2.90.20241130-git.

## 2. Why each setting (source-inspected in 1.12.1 `dist/debugadapter.js`; GDB commands verified to parse in GDB 15.2)

| Setting | Reason |
| --- | --- |
| `request: attach`, `servertype: external` | `launch` would download and `monitor reset halt`; `external` starts no server. |
| `gdbTarget` = `{{GDB_SOCKET_PATH}}` (absolute path written by `ide-init`/`retarget` from `config.json.socketPath`, which comes from the backend's published socket base) | Cortex-Debug issues `target-select extended-remote <gdbTarget>`; GDB 15.2 accepts a Unix socket path (P3/P5/P7). The path does not depend on the IDE's environment (sandboxed VS Code packagings may see another `XDG_RUNTIME_DIR`); `xverse-dx debug` checks it against the published path (`cli.md` §5). Supported VS Code packaging: the upstream `.deb`/`.tar.gz` build; Flatpak/Snap packagings are untested (their sandbox may hide the socket path; `doctor` cannot detect this). |
| `executable` = `.xverse-dx/session/firmware.elf` | exact admitted bytes copied by `xverse-dx debug`. |
| `armToolchainPath`, `toolchainPrefix` | resolve `arm-none-eabi-gdb`, `-objdump`, `-nm` (absolute dir found by `ide-init` via `shutil.which`). |
| `debuggerArgs: ["-nx", "-iex", "set remotetimeout 30"]` | user `~/.gdbinit` ignored (P3). `-iex` sets GDB's `remotetimeout` to 30 s at GDB start-up, before any MI command and before the target connect: Cortex-Debug 1.12.1 starts GDB with `["-q", "--interpreter=mi2"].concat(debuggerArgs)` (`dist/debugadapter.js`, `startGdb`, `new MI2(gdbPath, args)` → `spawn(application, args)`) and never sets `remotetimeout` itself; the forwarder is a transparent relay, so a stub stall shorter than 30 s makes GDB wait instead of retransmitting (erratum E-32). |
| `overrideAttachCommands: []` | default `monitor halt` unnecessary (CPU halted before `monitor start`). |
| `postAttachCommands` = `set mem inaccessible-by-default on`, `mem 0x00000000 0x00010000 rw`, `mem 0x20000000 0x20010000 rw`, `monitor start` | Runs after attach, before breakpoints are sent. The two regions (ROM, RAM incl. mailbox) are the only memory GDB will access; the System Control Space is excluded because some of its registers are read-sensitive (SysTick CSR COUNTFLAG clears on read) and GDB needs none of it for breakpoints, stepping or unwinding (registers come from the `g` packet); a developer may add `mem 0xe000ed00 0xe000ed40 ro` deliberately; the IP aperture `0x40000000–0x400000ff` and every other address answer "Cannot access memory" without any packet reaching the target (MMIO layer 1, `design.md` D-DX06). GDB 15.2 has no `none` mode (`mem … none` → "unknown attribute: none"), so an allow-list with `inaccessible-by-default on` is used. A developer who wants aperture access types `mem 0x40000000 0x40000100 rw` and must also have started the session with `--allow-mmio-debugger-reads` (layer 2, forwarder). Then `monitor start` starts emulation with the CPU still halted under GDB. |
| `overrideRestartCommands`, `overrideResetCommands` (echo) + `breakAfterReset: true` | Restart/Reset do nothing to the target and leave the CPU halted. |
| no `svdFile`/`svdPath`; `liveWatch.enabled false`; `rttConfig`/`swoConfig` disabled; no `rtos`, `graphConfig` | no peripheral views or background sampling. Watch/hover/variable expansion are covered by the regions and the forwarder (DX-AC10 MM cases). |
| `preLaunchTask` (task `dependsOn` the developer's build task) | build first; a failing build or non-zero `xverse-dx debug` aborts launch ("Debug Anyway" then fails to connect — no socket). |
| `postDebugTask` | best-effort `xverse-dx stop`; the backend also ends the session on disconnect. |

## 3. `ide-init` generation rules
Inputs: `--build-task LABEL` (printable ASCII ≤ 128), `--elf RELPATH`, optional `--project`, `--irq-disconnected`, `--write`, `--merge-tasks`. Substitutions: `{{GDB_SOCKET_PATH}}` (from `config.json.socketPath`), `{{ARM_TOOLCHAIN_DIR}}`, `{{BUILD_TASK_LABEL}}` (JSON-escaped), `{{XVERSE_DX}}` = absolute real path of the running `xverse-dx` console script (`Path(sys.argv[0]).resolve()`, must be an executable regular file, else `shutil.which("xverse-dx")` resolved; neither → exit 2 `DX_USAGE` "cannot determine the absolute path of xverse-dx"), so VS Code tasks do not depend on the task environment's `PATH` (the venv `bin` is often absent there). `doctor` warns if the path recorded in `tasks.json` no longer exists. Result must parse as strict JSON with no `{{`.

Build-task check: if `.vscode/tasks.json` exists and parses as strict JSON (`json.loads`, duplicate keys refused) with top level `{"version": "2.0.0", "tasks": [...]}`, its task labels must include `LABEL` (else exit 2 `DX_BUILD_TASK_UNKNOWN`). If it exists but is not strict JSON (JSONC), the check is skipped with a stderr warning.

| Situation | `.vscode` effect | `applied` | `tasksMerged` |
| --- | --- | --- | --- |
| always | previews `.xverse-dx/ide/launch.json`, `.xverse-dx/ide/tasks.json` (generator-owned, replaced); `.gitignore`, `config.json` | — | — |
| `--write`, `launch.json` absent | create `.vscode/launch.json` (`O_EXCL`) | `true` | — |
| `--write`, `launch.json` present | unchanged; stderr explains copying the preview configuration | `false` | — |
| `--write`, `tasks.json` absent | create `.vscode/tasks.json` (`O_EXCL`) from the template — the developer must then add their build task (the generated `dependsOn` names it) | — | `false` |
| `--write --merge-tasks`, `tasks.json` strict JSON, no label starting `xverse-dx:` | copy original bytes to `.xverse-dx/ide/tasks.json.before` (0600); append the two generated tasks to `tasks`; write with temp + `os.replace` (2-space indent, final newline) | — | `true` |
| `--merge-tasks` with JSONC or an existing `xverse-dx:` label | refuse, nothing written in `.vscode` (exit 2 `DX_TASKS_JSON_UNSUPPORTED`) | — | `false` |
| `--write` without `--merge-tasks`, `tasks.json` present | unchanged; stderr explains merging from the preview | — | `false` |

`ide-init` never runs a task and never copies commands from Studio or imported content.

The sample workspace (`examples/rtl-cosim/virtual-hdk/m55-apb3/sample-workspace/`) ships a strict-JSON `.vscode/tasks.json` with tasks `configure sample` (`cmake -S . -B build`) and `build firmware-v1` (`cmake --build build --target firmware-v1`, `dependsOn: ["configure sample"]`); DX-T009 runs `xverse-dx ide-init --build-task "build firmware-v1" --elf build/firmware-v1.elf --write --merge-tasks`.

## 4. Fallback (secondary proof only)
```text
arm-none-eabi-gdb -nx -iex "set remotetimeout 30" .xverse-dx/session/firmware.elf \
  -ex "target extended-remote <socketPath from .xverse-dx/config.json>" \
  -ex "set mem inaccessible-by-default on" -ex "mem 0x00000000 0x00010000 rw" \
  -ex "mem 0x20000000 0x20010000 rw" -ex "monitor start"
```

## 5. Tests (`tests/contract/test_dx_ide_templates.py`)

| Case | Stimulus | Expected |
| --- | --- | --- |
| IT-01 | empty workspace, `--write` | launch/tasks created equal to templates; strict JSON; `applied:true`, `tasksMerged:false` |
| IT-02 | existing JSONC `launch.json` and `tasks.json`, `--write` | both byte-identical (SHA-256); previews written |
| IT-03 | generated files | no `clientSecret`, cookie, CSRF, `svdFile`, `svdPath`, `rtos`, `graphConfig`, `"request": "launch"`, `monitor reset`, `loadFiles`, `flash`; `liveWatch.enabled == false`; `postAttachCommands` exactly as the template |
| IT-04 | label with `"` and `\` | escaped; round-trips |
| IT-05 | embedded constants vs contract files | byte-identical |
| IT-06 | Live MI against a session using the [qualified reference ELF](../egm/amendments/public-e38-reference-firmware.md). Send `-target-select extended-remote <path>`, the three region commands, `-interpreter-exec console "monitor start"`, `-interpreter-exec console "maintenance flush register-cache"`, then `-data-list-register-values x 15`. | `^connected` with `frame={addr="0x00000000",func="vectors"}` before `monitor start`; after the flush, register 15 (PC) is `0x5c` or `0x5d` for the reference ELF (Renode set `PC = 0x5D` at machine start; whether GDB shows the Thumb bit is recorded, not asserted); `x/4wx 0x20000000` all zero |
| IT-07 | sample workspace with strict-JSON `tasks.json`, `--write --merge-tasks` | `tasks.json.before` equals original; merged file has original tasks + two `xverse-dx:` tasks; `tasksMerged:true` |
| IT-08 | `--merge-tasks` on JSONC `tasks.json` | exit 2 `DX_TASKS_JSON_UNSUPPORTED`; file unchanged |
| IT-09 | strict `tasks.json` without the named build label | exit 2 `DX_BUILD_TASK_UNKNOWN` |
| IT-10 | `ide-init` run through a venv console script while `PATH` lacks the venv | generated `tasks.json` `command` is the absolute path of that script; the file exists and is executable |
| IT-11 | `ide-init` against a launcher whose published `socketBase` is the `/tmp/xverse-dx-<uid>` fallback | `launch.json` `gdbTarget` equals `config.json.socketPath` under that base; no `${env:` in the generated files |
