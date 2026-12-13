# Feature Specification: X-COM vehicle network protocol profile

**Feature Branch**: `feat/026-xcom-vehicle-network-protocols`
**Created**: 2026-12-12
**Status**: Draft — specified under the author's standing delegation; acceptance is the author's.
**Input**: Author instruction (2026-12-12): build a digital twin of a real zonal E/E architecture with
protocols "as close as we can from the real ones, of course taking into consideration the physical
layer limitation", and make the new protocols "officially part of X-COM to potentially be reused by
other use cases".
**Decision record**: [ADR-0022](../../docs/adr/ADR-0022-xcom-vehicle-network-protocol-profile.md)

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Protected vehicle signals on CAN FD (Priority: P1)

An integrator declares CAN FD frames from a DBC file and exchanges them between virtual ECUs over
Linux SocketCAN, protected by AUTOSAR E2E and, where declared, SecOC, so that corrupted, lost,
repeated, delayed or masqueraded frames are detected as on a real vehicle bus.

**Why this priority**: sensor and actuator links of a zonal vehicle are CAN FD; without them no
realistic twin exists.

**Independent Test**: two processes on a `vcan` interface exchange DBC-defined CAN FD frames; the
receiver reports `OK`, then the correct E2E/SecOC failure status for each injected fault.

**Acceptance Scenarios**:
1. **Given** a DBC frame with E2E Profile 11 (variant C) and Profile 5, **When** the sender protects
   all-zero data with the official example configuration, **Then** the bytes equal the AUTOSAR R24-11
   protocol examples.
2. **Given** a running exchange, **When** one byte is flipped, a frame is dropped, a frame is
   replayed, or the Data ID differs, **Then** the receiver reports `ERROR`, `OKSOMELOST` or
   `WRONGSEQUENCE`, `REPEATED`, and `ERROR` respectively and the item is not delivered as valid.
3. **Given** SecOC Profile 1, **When** the MAC or the freshness value is altered or a frame is
   replayed, **Then** verification fails and the authentic PDU is not delivered.

### User Story 2 - SOME/IP services with service discovery (Priority: P1)

An integrator offers and consumes SOME/IP services with SOME/IP-SD over UDP on IPv4 so that native
X-Verse nodes and AUTOSAR-style nodes (vsomeip) discover each other and exchange events and methods.

**Why this priority**: the zonal backbone uses SOME/IP; interoperability with an independent stack
is the main conformance evidence.

**Independent Test**: a native node offers a service; vsomeip (S-CORE `someipd`) discovers it,
subscribes to an eventgroup and receives events; and the reverse direction works.

**Acceptance Scenarios**:
1. **Given** a native server, **When** vsomeip sends FindService or receives OfferService,
   **Then** vsomeip subscribes and receives notifications with correct header fields.
2. **Given** a vsomeip server, **When** a native client subscribes, **Then** it receives
   SubscribeEventgroupAck and the events.
3. **Given** an offer TTL, **When** the server stops without StopOffer, **Then** the client marks the
   service unavailable after TTL expiry.
4. **Given** E2E Profile 5 on a SOME/IP event (offset 64), **When** the payload is corrupted,
   **Then** the receiver reports `ERROR`. Scope (review finding RF-008): the header-inclusive
   (PRS) scope, in which offset 64 is the first payload bit, exists at binding-table level only.
   The v0.1 runtimes (`SomeIpProvider` and the consumers) execute `dataScope: payload` only, in
   which offsets are payload-relative; a header-inclusive entry is rejected at provider prepare.

### User Story 3 - X-COM providers (Priority: P2)

A platform user binds X-COM routes to CAN FD frames or SOME/IP events without changing the X-COM
core: `SocketCanFdProvider` and `SomeIpProvider` implement `CommunicationProvider`.

**Independent Test**: the existing provider contract suites run against both providers, and an X-COM
item submitted on one host process is received through the real protocol in another.

**Acceptance Scenarios**:
1. **Given** a binding table keyed by route identity, **When** a route is prepared, activated,
   submitted, received, drained and closed, **Then** contract-suite expectations hold.
2. **Given** an invalid binding (unknown frame, oversize payload, missing E2E parameters), **When**
   preparation is requested, **Then** it fails before any socket is opened.

### User Story 4 - Ethernet functions (Priority: P2)

An integrator realizes per-link Ethernet functions in a network namespace: 802.1Q VLANs, MACsec,
PRP redundancy, `taprio` scheduling and gPTP time synchronization, as functional emulations.

**Independent Test**: in two containers, traffic flows only on the declared VLAN, is encrypted on the
wire under MACsec, survives loss of one PRP path, and `ptp4l` reports a synchronized clock.

### User Story 5 - XDL binding profile (Priority: P3)

An integrator declares bindings in XDL Profile `io.xverse.xcom.vehicle` v0.1; a compiler validates
them and emits the canonical binding table used by providers and tools.

### Edge Cases

- CAN FD payload lengths outside the DLC table (0–8, 12, 16, 20, 24, 32, 48, 64) are rejected.
- E2E counter wrap (Profile 5: 0xFF→0; Profile 11: 0x0E→0, 0x0F never sent).
- SOME/IP-SD reboot flag and session wrap; TTL 0 (StopOffer, StopSubscribe); multiple entries and
  options in one message; unknown option types skipped by length.
- SecOC freshness reconstruction across truncation wrap; replay of an old freshness value; loss
  of more than 255 PDUs (bounded resynchronization windows; larger gaps and one-sided restarts are
  a declared limitation, ADR-0022 §5).
- Missing kernel facility (module not loaded, no `CAP_NET_ADMIN`): explicit failure naming the
  prerequisite, never silent fallback.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: The profile MUST live outside the X-COM core and MUST NOT modify X-COM core sources,
  contracts or the Lite flow mirror (ADR-0022 §1).
- **FR-002**: `codec` MUST be freestanding C++20: no heap allocation, exceptions, RTTI or OS calls,
  and MUST compile for Zephyr `native_sim` and for Linux.
- **FR-003**: CRC-8 SAE J1850 and CRC-16 CCITT-FALSE MUST match their catalogue check values.
- **FR-004**: E2E Profiles 5 and 11 (BOTH and NIBBLE Data ID modes) MUST implement protect and check
  with the status set OK, NONEWDATA, ERROR, REPEATED, OKSOMELOST, WRONGSEQUENCE and reproduce the
  AUTOSAR R24-11 protocol examples exactly.
- **FR-005**: SOME/IP header encoding MUST follow the AUTOSAR SOME/IP protocol (message ID, length,
  request ID, protocol version 1, interface version, message type, return code; big-endian).
- **FR-006**: SOME/IP-SD MUST implement FindService, OfferService (and StopOffer),
  SubscribeEventgroup (and StopSubscribe), SubscribeEventgroupAck/Nack, IPv4 endpoint and
  multicast options, reboot and unicast flags, session handling and TTL expiry.
- **FR-007**: SecOC Profile 1 MUST compute AES-128 CMAC over Data ID | authentic PDU | full
  freshness value, transmit the 8 least significant freshness bits and the 24 most significant MAC
  bits, reconstruct freshness on reception and reject replays; AES-128 and CMAC MUST pass FIPS-197 and
  RFC 4493 vectors.
- **FR-008**: CAN FD support MUST encode frames and signals from a DBC subset (BO_, SG_ with
  little/big-endian, signed/unsigned, factor/offset, CAN FD frames > 8 bytes) and exchange them over
  SocketCAN with `CAN_RAW_FD_FRAMES`, including BRS.
- **FR-009**: `SomeIpProvider` and `SocketCanFdProvider` MUST implement the unmodified
  `CommunicationProvider` contract and pass the existing contract suites applicable to them.
- **FR-010**: `xcom-vehicle-vnet` MUST realize VLAN, MACsec, PRP, taprio and gPTP from the binding
  table inside the current network namespace using fixed argument vectors and MUST fail with a named
  prerequisite when a facility is missing.
- **FR-011**: Every protection failure MUST be observable as a status with counters; failures MUST
  NOT be delivered as valid data.
- **FR-012**: The XDL profile schema and compiler MUST validate bindings (unique identifiers, payload
  limits, profile parameters), parse the referenced DBC subset, and emit a deterministic binding
  table with a digest plus generated C++ constant tables equivalent to it.

### Key Entities

- **Binding table**: route identity → protocol binding (CAN FD frame or SOME/IP event/method) with
  E2E and SecOC parameters; canonical JSON with digest.
- **Frame layout**: DBC-derived frame identifier, length, flags and signal layout.
- **Service binding**: service, instance, major/minor version, eventgroups, events, endpoints.
- **Protection state**: per-sender counter or freshness; per-receiver last counter and status.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: All official AUTOSAR R24-11 E2E examples for Profiles 5 and 11 (6 vectors), all
  FIPS-197 AES-128 and RFC 4493 AES-CMAC vectors, and the CRC check values pass.
- **SC-002**: A vsomeip peer discovers and consumes a native service, and a native client consumes a
  vsomeip service, in a recorded live run.
- **SC-003**: Every injected fault class of US1/US2 is detected in a recorded run; zero corrupted
  items are delivered as valid.
- **SC-004**: The full codec compiles and its tests run on Zephyr `native_sim/native/64`.
- **SC-005**: The consumer AEB twin (outside the platform) runs end-to-end using the profile; its
  evidence is referenced, not imported.

## Assumptions

- Linux x86_64 with kernel modules vcan, vxcan, can-raw, can-gw, macsec, 8021q, hsr loaded by the
  operator; containers receive `CAP_NET_ADMIN` in their own namespaces.
- IPv4 only; SOME/IP over UDP only (no SOME/IP-TP, no TCP) in v0.1.
- Demonstration keys only; no key management.
- AUTOSAR R24-11 Foundation documents are the reference; their text is not copied (ADR-0022 §6).

## X-Verse capability obligations

- **Compatibility impact**: additive. No change to X-COM core, its contracts, its dependency lock or
  Lite mirrors. New CMake subtree included only when present.
- **Failure semantics**: binding validation fails before resources; protection failures are
  statuses with counters; missing host facilities fail with named prerequisites.
- **Observable outcomes**: provider statuses and counters; tool logs; test reports; live-run captures
  (candump, tcpdump, ptp4l logs).
- **Maturity**: exploratory at specification; may become *partial* only with SC-001–SC-004 evidence.
  Not production: no timing guarantees, simulation-grade cryptography.
- **Exclusions**: physical layers, CAN bit timing, FlexRay, SerDes, SOME/IP-TP/TCP, E2E Profiles other
  than 5 and 11, key management, certification claims, X-COM registry/discovery.
- **Review gates**: separate review pass with BLOCKER/MAJOR/MINOR/ADVISORY findings recorded before
  repair; author acceptance.
- **Authorized deviation**: constitution VII sequencing, by the author's instruction of 2026-12-12
  (ADR-0022 §8).

### SADS dispositions (REF-002)

| ID | Disposition | Note |
|---|---|---|
| XVE-SYS-0141 | Partial | Two protocol providers on the accepted provider boundary. |
| XVE-SYS-0146 | Partial | Profile-derived serialization for SOME/IP and CAN FD signals. |
| XVE-SYS-0145 | Allocated (unchanged) | Providers declare bounded capabilities; no new QoS semantics. |
| XVE-SYS-0153 | Deferred (unchanged) | The capability provides demonstration-grade SecOC and MACsec only (simulation-grade AES-CMAC, fixed demonstration keys, no key management, MACsec without replay protection; ADR-0022 §5); the Security baseline still owns transport security (RF-010). |
| XVE-SYS-0143 | Deferred (unchanged) | SOME/IP-SD is protocol-internal discovery, not X-COM registry. |
| XVE-SYS-0157 | Deferred (unchanged) | No live protocol reconfiguration. |
| XVE-SYS-0158 | Deferred (unchanged) | PRP is link redundancy, not automatic X-COM failover. |
| XVE-SYS-0251–0264 | Allocated (unchanged) | gPTP realization is a functional profile; the Time capability owns clock semantics. |
| XVE-SYS-0048–0049 | Deferred (unchanged) | No protocol bridging; the consumer keeps its existing bridge. |

## Amendments after acceptance

- **A-01 (2026-12-13, ACCEPTED by the author on 2026-12-13 at `b2d8ca498`).** C ABI contract v0.2 adds
  `xcv_secoc_p1_rx_freshness`, the receive direction's last accepted full freshness value, under the
  symbol node `XCV_CAPI_0.2`. The change is additive: v0.1 consumers are unaffected. It lets a
  non-C++ receiver persist its freshness value across a restart. Maturity (*partial*) and the SADS
  dispositions are unchanged; XVE-SYS-0153 stays Deferred. Record:
  `review/amendment-a01-capi-rx-freshness.md`.
