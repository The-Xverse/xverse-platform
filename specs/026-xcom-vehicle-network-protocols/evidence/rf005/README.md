# RF-005 evidence regeneration (2026-12-12)

All runs over the frozen T051 change set: `00-environment.txt` records `sha256sum -c` of
`evidence/t051/10-hashes.txt` (all entries OK) immediately before the builds.

| Log | Content | Result |
|---|---|---|
| `10-subtree-build.log` | rebuild of the stable subtree build used by the twin (`build/xcom-vehicle-026-slice-c`) | exit 0 |
| `11-subtree-ctest.log` | subtree CTest on the host | 16/16 passed (`posix_socketcan_test` skipped on the host, run in 12) |
| `12-posix-container-vcan.log` | POSIX SocketCAN and UDP tests in `aeb-twin-housing:v1` with `vcan0` (FD) and `vcan1` (classic) | both exit 0 |
| `20-zephyr-build.log` | `west build -p always -b native_sim/native/64` of the codec/stack tests in `aeb-twin-toolchain:v2` | exit 0 |
| `21-zephyr-run.log` | the Zephyr image runs every codec/stack suite (SC-004) | 10 suites, 0 failures (codec.secoc 852, stack.someip_sd 197, stack.protected_pdu 352 checks) |
| `30-root-build.log` | full platform root build (Debug, `BUILD_TESTING=ON`) | exit 0 |
| `31-root-ctest.log` | root CTest **without** the X-COM dependency prefix on the loader path | 12 `XcomGrpcGeneratedClient` tests fail: `libgrpc.so.10` not found (environment, X-COM core untouched); kept as recorded |
| `31b-root-ctest-with-prefix.log` | root CTest with `LD_LIBRARY_PATH` = prefix `usr/lib/x86_64-linux-gnu` (docs/engineering/xcom/build-environment.md) | 557/557 passed; 6 vcan tests skipped on the host |
| `32-providers-container-vcan.log` | POSIX tests and all four provider gtest binaries of the root build in the vcan container | all exit 0 (binding 6, CAN FD live 4, contract suite 2, SOME/IP live 3 tests) |
| `40-artefact-hashes.txt` | C ABI library used by the twin and the Zephyr test image | sha256 |
