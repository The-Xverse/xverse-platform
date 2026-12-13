# X-COM vehicle network protocol profile (capability 026)

State: **ACCEPTED** by the author on 2026-12-12 (ADR-0022 *Accepted*; T052). Maturity: *partial*
(spec 026 §"X-Verse capability obligations"): no timing guarantees; simulation-grade cryptography.

Specification: `specs/026-xcom-vehicle-network-protocols/` (spec, plan, tasks, contracts, review,
evidence). Decision record: `docs/adr/ADR-0022-xcom-vehicle-network-protocol-profile.md`.

The profile adds automotive vehicle-network protocols to X-COM **outside the X-COM core**. The core
stays protocol-neutral: the providers implement the unmodified `CommunicationProvider` contract, and
`src/xverse/xcom/**` is not modified.

## What it provides

| Part | Location | Content |
|---|---|---|
| Codec (freestanding C++20: no heap, exceptions, RTTI or OS calls; also builds for Zephyr) | `src/xverse/xcom_vehicle/{include,src}/…/codec` | CRC-8 SAE J1850, CRC-16 CCITT-FALSE; AUTOSAR E2E Profile 5 and Profile 11 (BOTH and NIBBLE); AES-128, AES-CMAC; SecOC Profile 1 (truncated freshness, bounded resynchronization); SOME/IP header; SOME/IP-SD entries and options; CAN FD DLC table and DBC-style signal pack/unpack |
| Stack | `…/stack` | I/O port interfaces; SOME/IP-SD server and client state machines (offer/find/subscribe, TTL, reboot detection, per-node session tables); protected-PDU pipeline (E2E and SecOC with status counters) |
| POSIX adapters | `…/posix` | UDP (multicast, `IP_PKTINFO`), SocketCAN FD, monotonic clock |
| X-COM providers (Linux) | `…/providers` | `SocketCanFdProvider`, `SomeIpProvider` (events; E2E/SecOC over the payload) |
| C ABI | `libxverse_xcom_vehicle_capi.so`, `xcv_capi.h` | E2E P05/P11, SecOC P1 (v0.2: `xcv_secoc_p1_rx_freshness`, last accepted freshness value, amendment A-01), signal pack/unpack, CAN FD DLC, SOME/IP header encode/decode (`xcv_someip_decode_next` for multi-message datagrams); contract `contracts/capi.md` |
| XDL profile and compiler | `xdl/profiles/xcom-vehicle-v0.1.schema.json`, `src/xverse_xdl/xcom_vehicle_plan.py` | validates buses, frames (DBC subset), SOME/IP services, E2E/SecOC bindings, Ethernet functions and keys; emits a canonical binding table (JSON with digest) and a C++ header; stable error codes `XCV-E…` |
| Network realization tool | `tools/xcom_vehicle/xcom_vehicle_vnet.py` | `node-up`/`node-down`, `hub-up`/`hub-down`, `plan`, `status`: realizes VLAN, MACsec, PRP, `taprio`, gPTP (`ptp4l`), CAN gateways and housing attachments in Linux network namespaces without `--privileged`; fixed argv, no shell |

## Typical use

1. Describe buses, frames, services and protections in XDL with the `xcom-vehicle` v0.1 profile
   (DBC files for CAN frames).
2. Compile: `python -m xverse_xdl.xcom_vehicle_plan --dbc-root <dbc dir> --out-dir <dir> --name <n> <xdl files>`.
3. Realize each node's network with `xcom_vehicle_vnet.py node-up` (and the hub with `hub-up`).
4. Use the providers (C++), the stack directly (embedded/Zephyr), or the C ABI (Python, other languages).

The consumer AEB E/E digital twin (Autoverse `ee_twin`, outside the platform) uses all four routes:
Zephyr zonal ECUs (stack), a C++ Vehicle Control HPC (stack + POSIX), Python sensor/actuator models
(C ABI) and S-CORE's vsomeip as an interoperating peer.

## Conformance and evidence

- Official AUTOSAR R24-11 E2E examples for P05/P11, FIPS-197, RFC 4493 and SP 800-38B vectors:
  `evidence/slice-a/vectors.md`.
- Zephyr `native_sim/native/64` execution of all codec/stack suites, vcan-container provider runs and
  the full root CTest over the frozen change set: `evidence/rf005/`.
- vsomeip 3.6.1 interoperability in both directions, seven detected fault classes and the consumer
  twin's live runs (T040–T042): `evidence/consumer/README.md`.
- Review: `review/findings.md` (separate pass), `review/repairs.md`, `review/integration-findings.md`.

## Limitations

- Functional only: no timing guarantee, no hardware timestamping; gPTP is monitor-only where the
  process lacks `CAP_SYS_TIME`.
- SOME/IP: events only (no methods/fields), UDP only; the v0.1 runtimes execute E2E over the payload
  only (`dataScope: payload`); the header-inclusive PRS scope is table-level.
- SecOC: demonstration keys from the XDL, no key management; freshness resynchronization is bounded
  (16 windows) and a one-sided restart is not recovered.
- MACsec runs without replay protection; keys are redacted from the tool's output only.
- Linux providers and tool; Windows is not supported.
