# First hosted E-38 toolchain review

Studio candidate `ce32e8edb725de9300360f2461cd2abccb6c5262` fetched the paired platform candidate at `9a396a6172669f574260d6a9dd147b625a5e2e2b` and verified the downloaded tool archives. Its [first hosted run](https://github.com/The-Xverse/xverse-studio/actions/runs/49044043078/job/150856994340) stopped during the Verilator 5.032 source build. The compiler repeatedly reported `FlexLexer.h: No such file or directory`. The job log SHA-256 is `478b33219f0926165f0d2132252fa03c326e9a4feb655158acb434d49276c400`. Linux Studio, pause and browser verification did not run in that workflow.

Both Linux workflows install Flex using `--no-install-recommends`. Ubuntu Jammy's `libfl-dev` package provides `/usr/include/FlexLexer.h`, verified by downloading `libfl-dev` version `2.6.4-8build2` from the Jammy archive and inspecting its package contents. Add this explicit dependency to each workflow and repeat the hosted jobs on the successor pair. The fix changes runner provisioning only.

## First Flex-header successor

Platform candidate `8cebd966adbdf7bdd3b6c85eca8e9d19df85820d` verified the archives and built the Verilator executables. Its [hosted job](https://github.com/The-Xverse/xverse-platform/actions/runs/49044738745/job/150859257418) then stopped at `verilator_gantt.1` with `make: help2man: No such file or directory`. The job log SHA-256 is `c5920b14b8b5da5e7628e97b0c0d949d0ae1ee6d93d9b4284b3337f5ed043e7e`. The pinned Verilator 5.032 `Makefile.in` calls `help2man` for this target and its installation guide lists the tool as a source-build prerequisite. Jammy publishes `help2man` version `1.49.1`. Add the package to both hosted environments and verify each replacement run.
