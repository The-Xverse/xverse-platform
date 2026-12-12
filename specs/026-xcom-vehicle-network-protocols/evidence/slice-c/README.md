# Slice C evidence: POSIX adapters (T032), C ABI (T033), X-COM providers (T030, T031)

Status: engineering demonstration for the AEB E/E digital twin (ADR-0022), not thesis evidence.
Collected on 2026-12-12 against worktree HEAD `01f265e3b` with the slice C files uncommitted.
Source hashes are in `30-hashes.txt`. The collection script ran unchanged from start to end and
produced every log in this directory.

| File | Content |
|---|---|
| `00-environment.txt` | Host kernel, compiler, CMake, Ninja, Python, container image id |
| `10-standalone-build.log` | `cmake -S src/xverse/xcom_vehicle` clean configure and build: 0 warnings, exit 0 |
| `11-standalone-ctest.log` | Subtree CTest on the host: 16/16 passed; `posix_socketcan_test` skipped (exit 77, no vcan on the host) |
| `12-posix-container-vcan.log` | POSIX adapters in `aeb-twin-housing:v1` with `--cap-add NET_ADMIN` (vcan0 MTU 72, vcan1 MTU 16): socketcan 159 checks and udp 50 checks, 0 failures |
| `13-capi.log` | `.so` sha256, exported symbols (exactly 19 `xcv_*`), NEEDED; C test 95 checks; Python ctypes smoke 37 checks; `twin_bus.py` loads the library |
| `20-xcom-admission.txt` | Offline X-COM dependency prefix reconstruction and preflight `XCOM-BLD-I000` (admitted) |
| `21-root-build.log` | Fresh platform root build (`-DBUILD_TESTING=ON`): 0 warnings, exit 0 |
| `22-root-ctest.log` | Full platform CTest: 556/556 passed; the 6 vcan-dependent tests were skipped on the host |
| `23-providers-host-ctest.log` | Provider tests on the host: 14 tests; the 5 CAN tests were skipped |
| `24-providers-container-vcan.log` | POSIX tests and all 14 provider tests inside the vcan container, none skipped: all exit 0 |
| `30-hashes.txt` | `provider.hpp`/`provider.cpp` equal to HEAD, `src/xverse/xcom` and `tests/xcom` unmodified, slice C source hashes |

## Admission of the X-COM dependency prefix

The cached prefix failed with `XCOM-BLD-E007`: it held c-ares `.3`, while the lock requires `.4`
(see `dependency-maintenance-20261111.md`). A new prefix was therefore reconstructed offline with
`dpkg-deb -x`, following the documented build-environment procedure. The inputs were the 13
locked archives taken from an existing local retained set, and their sizes and SHA-256 matched the
lock. No sudo, apt or network access was used. GTest comes from the existing admitted T025 prefix.

## Deviations and interpretations

- The POSIX API is a superset of the requested API. Ports are default-constructed and
  non-copyable. The additions are `UdpDatagramPort::local_endpoint()`, `last_error()`,
  `truncated_drops()`, `SocketCanFdPort::last_error()` and
  `SocketCanFdPort::set_receive_filter(id, extended)`.
- C ABI, `xcv_secoc_p1_create` `initial_freshness`: the value is treated as the last used
  freshness value. Tx then uses `initial+1`, Rx accepts values greater than `initial`, and
  `UINT64_MAX` is rejected.
- C ABI, `xcv_someip_encode_header` `length`: this is the payload length, and the header Length
  field equals `length + 8`.
- The full set of interpretations is documented in `xcv_capi.h`. `twin_bus.py` agrees with
  `contracts/capi.md`, and no mismatch was found.
- Provider binding: there is one binding table per provider, keyed by X-COM route id
  (`CanFdRouteBinding`, `SomeIpRouteBinding`). The item payload is the Authentic PDU of exact
  length. E2E header bytes are owned by the provider: values set by the sender are overwritten,
  and received values are cleared to zero.
- SOME/IP: only events are supported. E2E and SecOC protect the payload, not the SOME/IP header.
  Each node hosts every SD server and client on one SD endpoint, with a shared
  `SdTxSessionTable` and a node dispatcher (integrator change IF-001..IF-003). The host must call
  `poll()` periodically.

## Open limitations

- `multicast_loop=false` is not observable on `lo` and is not tested.
- Item metadata (correlation, causation, timestamp) is not carried on the wire. Items from
  another sender are `provider_generated` with provider-assigned metadata.
- `per_route_fifo` is claimed for UDP on a single link only.
- SecOC freshness is not persisted across re-preparation of a route.
- CAN tests need a vcan interface, so they run only in the container: the host has no
  `CAP_NET_ADMIN`.
