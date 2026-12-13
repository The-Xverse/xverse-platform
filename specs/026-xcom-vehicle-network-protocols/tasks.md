# Tasks: 026 X-COM vehicle network protocol profile

Status legend: `[ ]` open, `[x]` done with evidence (path in `evidence/`). Slices have disjoint file
ownership so they can proceed in parallel.

## Slice A — codec and stack (`src/xverse/xcom_vehicle/{include,src,tests,zephyr}` except providers)
- [x] T001 CMake subtree (standalone + guarded root inclusion) and Zephyr module files
      (evidence: `evidence/slice-a/host-build.log`, `zephyr-build.log`; root project not built)
- [x] T002 CRC-8 SAE J1850, CRC-16 CCITT-FALSE + check-value tests (FR-003)
      (evidence: `evidence/slice-a/host-ctest.log`, `reference-output.log`)
- [x] T003 E2E P05 protect/check + official examples + fault tests (FR-004)
      (evidence: `evidence/slice-a/host-ctest.log`, `vectors.md`)
- [x] T004 E2E P11 BOTH/NIBBLE protect/check + official examples + fault tests (FR-004)
      (evidence: `evidence/slice-a/host-ctest.log`, `vectors.md`)
- [x] T005 AES-128 + AES-CMAC + FIPS-197/RFC 4493 vectors (FR-007)
      (evidence: `evidence/slice-a/host-ctest.log`, `reference-output.log`)
- [x] T006 SecOC Profile 1 Tx/Rx, freshness reconstruction, replay rejection (FR-007)
      (evidence: `evidence/slice-a/host-ctest.log`, `reference-output.log`)
- [x] T007 SOME/IP header codec (FR-005) (evidence: `evidence/slice-a/host-ctest.log`)
- [x] T008 SOME/IP-SD codec: entries, options, flags (FR-006) (evidence: `evidence/slice-a/host-ctest.log`)
- [x] T009 CAN FD DLC table and signal pack/unpack (FR-008) (evidence: `evidence/slice-a/host-ctest.log`)
- [x] T010 stack: I/O ports, SD server and client state machines, protected-PDU pipeline
      (evidence: `evidence/slice-a/host-ctest.log`, `freestanding-check.log`; in-memory network only;
      re-verified after IF-001..006 and T051 over the frozen change set: `evidence/t051/`, `evidence/rf005/`)
- [x] T011 Zephyr `native_sim/native/64` build and execution of codec/stack tests (SC-004)
      (evidence: `evidence/slice-a/zephyr-build.log`, `zephyr-run.log`; image `aeb-twin-toolchain:v2`;
      re-run over the frozen T051 change set: `evidence/rf005/20-zephyr-build.log`, `21-zephyr-run.log`)

## Slice B — XDL profile, compiler, vnet tool
- [x] T020 `xdl/profiles/xcom-vehicle-v0.1.schema.json`
- [x] T021 `src/xverse_xdl/xcom_vehicle_plan.py`: validation, DBC subset parser, canonical JSON +
      digest, C++ table emitter (FR-012) + `tests/test_xcom_vehicle_plan.py`
- [ ] T022 `tools/xcom_vehicle/xcom_vehicle_vnet.py` (FR-010) + namespace checks (US4) (partial: VLAN,
      MACsec, PRP, taprio realized; gPTP monitor-only, UNCALIBRATED without CAP_SYS_TIME — evidence:
      evidence/slice-b/00-summary.json; review finding RF-006)

## Slice C — X-COM providers (after T010)
- [x] T030 `SocketCanFdProvider` (FR-009) + contract suites + vcan live test
      (evidence: `evidence/slice-c/24-providers-container-vcan.log` (vcan, nothing skipped),
      `22-root-ctest.log`, `30-hashes.txt` (X-COM provider contract unchanged); index `evidence/slice-c/README.md`)
- [x] T031 `SomeIpProvider` (FR-009) + contract suites + loopback UDP live test
      (evidence: `evidence/slice-c/23-providers-host-ctest.log`, `24-providers-container-vcan.log`,
      `22-root-ctest.log`; events only, E2E/SecOC over the payload; see README limitations)
- [x] T032 POSIX adapters `xverse_xcom_vehicle_posix` (UDP with IP_PKTINFO, SocketCAN FD, monotonic
      clock) + live tests (evidence: `evidence/slice-c/12-posix-container-vcan.log`, `11-standalone-ctest.log`)
- [x] T033 C ABI `libxverse_xcom_vehicle_capi.so` + `xcv_capi.h` per `contracts/capi.md`, C test, Python
      ctypes smoke, export check (evidence: `evidence/slice-c/13-capi.log`, `11-standalone-ctest.log`)
- [x] A-01 (amendment after acceptance, 2026-12-13) C ABI v0.2: `xcv_secoc_p1_rx_freshness`, symbol
      node `XCV_CAPI_0.2`, export check of version nodes; record `review/amendment-a01-capi-rx-freshness.md`,
      review `review/findings-a01.md`, evidence `evidence/a01/`, manifest
      `review/acceptance-manifest-a01.sha256`. Accepted by the author on 2026-12-13 ("I accept the next
      steps") at candidate `b2d8ca498`.

## Slice D — interoperability and evidence (integrator)
- [x] T040 vsomeip interoperability both directions with captures (SC-002)
      (evidence: `evidence/consumer/README.md` §T040, capture summaries; vsomeip 3.6.1 in S-CORE someipd)
- [x] T041 fault-class detection run (SC-003)
      (evidence: `evidence/consumer/README.md` §T041; 7 fault classes detected, all runs stopped)
- [x] T042 consumer AEB twin evidence reference (SC-005)
      (evidence: `evidence/consumer/README.md` §T042, `live-run-hashes.txt`, `twin-artefacts-final.sha256`)
- [x] T043 `docs/xcom/vehicle-network-profile.md`, `research.md` (reference digests), traceability
      (`traceability.json`: FR-001..012, SC-001..005; every listed path exists)

## Review and acceptance
- [x] T050 separate review pass: findings recorded (`review/findings.md`) before repair
      (evidence: `review/findings.md`)
- [x] T051 repairs and re-verification (repairs RF-001..RF-014 applied or dispositioned, regression
      tests added: `review/repairs.md`, `evidence/t051/` (host, sanitizers, Python 111); RF-005 re-runs
      over the frozen change set: `evidence/rf005/` (Zephyr SC-004, vcan containers, root CTest 557/557
      with the dependency prefix on the loader path); consumer re-run: T041/T042)
- [x] T052 acceptance package for the author (`review/acceptance-package.md`); accepted by the author on 2026-12-12 (maturity *partial*, D-01..D-13 as proposed)
