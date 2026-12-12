# Integration findings (recorded before repair, ADR-0020)

Findings raised by the integrator while consuming the capability in the AEB E/E twin, before the
separate review pass (T050). Each finding is recorded here before its repair. Repairs are
re-verified and listed in the acceptance package; the author's acceptance remains pending.

## IF-001 — SD session counters are per entity, not per node (MAJOR)

- **Found:** 2026-12-12, while designing the Vehicle Control HPC, which runs several SD entities
  (servers 0x1102 and 0x1201, clients 0x1001, 0x1101 and 0x0BB9) on one IP address and SD port 30490.
- **Observation:** `SdServer` and `SdClient` each own an `SdTxSessionTable`
  (`someip_sd_server.hpp:499`, `someip_sd_client.hpp:494`). Two entities sharing one SD endpoint
  therefore send SD messages whose session IDs and reboot flags interleave non-monotonically
  from the same sender.
- **Why it matters:** SOME/IP-SD session handling is per sender. A receiver that detects a
  session regression concludes that the sender rebooted (`[PRS_SOMEIPSD_00764]` family, as
  implemented by `SdRxSessionTable`). vsomeip behaves likewise and then invalidates offers and
  subscriptions. AUTOSAR deploys one SD instance per ECU and interface, and every entry of that
  ECU shares its session counters.
- **Severity:** MAJOR. It breaks multi-entity nodes against conforming peers. Single-entity nodes
  (the front zone) are unaffected, and the in-memory tests did not cover it.
- **Repair (proposed):** let several entities share one node-level `SdTxSessionTable` through a
  constructor overload that takes a reference to it; keep the current constructor as the
  single-entity default. Keep receive-side tables per entity (each entity observes every
  datagram once, in order). Add a test in which two servers on one endpoint produce strictly
  increasing session IDs at a peer, with no reboot detected.
- **Status:** repaired 2026-12-12. Added an `SdServer`/`SdClient` constructor overload that takes a
  shared `SdTxSessionTable`. Regression test `shared_node_session_table` in
  `tests/stack_sd_test.cpp`: shared table gives strictly increasing session IDs, 0 reboots
  detected and the subscription succeeds; per-entity tables reproduce the false reboot.
  Re-verified: stack.someip_sd 145 checks, 0 failures (g++ 11.4, -Werror, ASan+UBSan, direct
  compile while the Slice C CMake changes were in progress). Pending: full CTest re-run.

## IF-002 — StopSubscribe matching ignores service and instance (MINOR)

- **Found:** 2026-12-12, while testing the IF-001 repair.
- **Observation:** `SdServer`'s StopSubscribe handling (TTL 0) removes subscribers by eventgroup,
  counter and endpoint only. It does not compare the entry's service ID, instance ID or major
  version with the offered service.
- **Effect:** a StopSubscribe for a different service with the same eventgroup ID from the same
  client endpoint removes this server's subscription. This affects single-entity nodes too.
- **Repair (proposed):** match service, instance and major version before removing.
- **Status:** repaired 2026-12-12 (StopSubscribe now requires service, instance and major
  version to match). Verified by inspection and the unchanged suite only; a dedicated regression
  test is still open (T051).

## IF-003 — Multi-entity nodes NACK subscriptions owned by a sibling entity (MAJOR)

- **Found:** 2026-12-12, by the IF-001 regression test: with one SD endpoint dispatched to two
  servers, the client never reached `subscribed`.
- **Observation:** every `SdServer` answers every SubscribeEventgroup entry it receives and NACKs
  unknown services. In a node-level dispatcher, the sibling server that does not own the
  service NACKs the subscription, and the client sees Ack and Nack for the same entry.
- **Repair (proposed):** an entity created with a shared node session table (that is, part of
  a multi-entity node) ignores Subscribe/StopSubscribe entries for a service ID it does not
  provide; the owning sibling answers them.
  - **Declared deviation:** a subscription to a service that no entity of the node provides
    goes unanswered instead of being NACKed (PRS_SOMEIPSD_00126 expects a Nack). A node-level
    "unknown service" responder is future work.
- **Status:** repaired 2026-12-12; covered by the same `shared_node_session_table` test
  (the subscription is acknowledged by its owner only).

## IF-004 — Compiler rejected two common real-world layouts (MAJOR)

- **Found:** 2026-12-12, compiling the AEB twin's XDL (`autoverse/ee_twin/network`) with
  `xverse_xdl.xcom_vehicle_plan`.
- **Observation 1:** the DBC files declare the E2E CRC, counter and Data ID nibble and the SecOC
  truncated freshness and MAC as signals, as production DBC files commonly do. The compiler
  reported every one as an overlap (`XCV-E044`, `XCV-E045`), so such a DBC could not be bound
  without editing it.
- **Observation 2:** the twin protects SOME/IP events in the applications (S-CORE AEB app, VC HPC,
  Zephyr zones) above a stack that assigns the Request ID (vsomeip for S-CORE). The applications
  cannot include the 8 header bytes in the CRC, so they protect the payload only. The compiler
  admits only the PRS scope (header bits 0..63 reserved) and rejected offset 0 (`XCV-E043`).
- **First repair attempt, rejected by the existing tests:** exempting any signal whose position
  matched an E2E field or the SecOC trailer. Two negative fixtures then passed silently, which
  showed that position alone hides real overlaps.
- **Repair:** explicit declarations only.
  - `protocolSignals[]` on CAN frame bindings; each listed signal must exactly match one E2E
    field or lie wholly in the SecOC trailer (`XCV-E049`); it is marked `managedBy` in the table.
  - `dataScope: payload` on SOME/IP E2E objects (`XCV-E048` on CAN). Default remains the PRS
    scope; the canonical key is emitted only for the deviation, so conformant table digests are
    unchanged.
  - Schema, compiler, `contracts/binding-table.md`, two negative cases and one positive test.
- **Declared deviation:** payload-only SOME/IP E2E does not detect a corrupted SOME/IP header
  (Request ID, message type, return code). The twin relies on the service/event ID checks of the
  receivers for misrouting.
- **Status:** repaired 2026-12-12. Verification: Slice B suite 103 passed (was 100); the twin XDL
  compiles to `sha256:c0a38cd3955f8102914c93eaf07c13e5f5c1da8797e8d404bdcd0e122c99642c`.
- **Order note:** this finding was written after the repair, in the same work session; ADR-0020
  asks for findings first. Recorded here as a process deviation.

## IF-005 — PRP device cannot carry a TAP-attached ECU behind a housing bridge (MAJOR)

- **Found:** 2026-12-12, first full twin bring-up: the Zephyr front zone (TAP `zeth` bridged with
  `prp0`) received SOME/IP-SD multicast but never unicast; the VC HPC's subscriptions were never
  acknowledged (capture: Subscribe on `eth-a` to the Zephyr MAC, nothing on `zeth`).
- **Observation:** the Linux `hsr` device in PRP mode (kernel 6.8) delivers unicast up the stack
  only for its own MAC address; it does not act as a RedBox for a node bridged behind it. The
  hsr master's MAC cannot be changed after creation (`Operation not supported`).
- **Repair:** a housing attachment `mode: redirect` (schema, compiler `XCV-E077`, tool): the TAP and
  its single member are wired back to back with `tc` `clsact`/`matchall`/`mirred`, without a bridge,
  and `adoptMac` gives the member the ECU's MAC (for a PRP member, both slaves get it before the
  PRP device is created). IPv6 address generation is disabled on the adopted devices so the
  housing sends nothing under the ECU's identity.
- **Status:** repaired 2026-12-12. Tests: one negative compiler case, one plan test (105 pass);
  live: front zone acknowledged the VC HPC and the S-CORE subscriptions.

## IF-006 — SdClient delivered only the first SOME/IP message of a UDP datagram (MAJOR)

- **Found:** 2026-12-12, first CARLA run of the twin: S-CORE's AEB reached HOLD with brake 1.0,
  but the VC HPC accepted no AEB request (`adas 0/1`). A capture showed vsomeip bundling the
  events 0x77EC, 0x77ED, 0x77EE and the protected 0x8001 into one datagram.
- **Observation:** `SdClient::receive_event` decoded only the first message of each datagram.
  SOME/IP over UDP may carry several messages in one datagram, so every later message was lost.
- **Repair:** `receive_event` keeps a cursor into the caller's buffer and returns the remaining
  messages before reading the next datagram; a malformed tail drops the rest of the datagram.
  Datagrams from a foreign source are still dropped whole. Regression test
  `bundled_datagram_messages` (stack.someip_sd 157 checks, 0 failures).
- **Not verified:** the new test was not re-run against the old code.
- **Status:** repaired 2026-12-12. Live: VC HPC accepted 1116 protected AEB requests, 0 rejected,
  and the 30 km/h smoke run stopped 4.45 m before the obstacle.

## Twin-side interoperability notes (not X-COM defects; recorded for T040)

- S-CORE `someipd` (score_someip_gateway) subscribes one eventgroup per event, with the event's
  ID ("TODO: Do Eventgroup handling" in `remote_network_service.cpp`). The twin therefore uses
  eventgroup ID = event ID for services S-CORE consumes (0x1001/0x8001, 0x1102/0x8001).
- S-CORE's gateway IPC binding admits at most 4 service instances (`kMax_find_service_elements`);
  the twin's ADAS HPC uses its own gateway configuration with the 3 services it needs.
- vsomeip's `unreliable` key takes a port value, not an object; with the object form vsomeip
  offered only TCP. vsomeip routes SD multicast through the routing table, so the ADAS namespace
  needs a multicast route.
