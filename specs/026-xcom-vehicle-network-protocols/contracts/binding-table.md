# Contract: vehicle binding table v0.1

Produced by `xverse_xdl.xcom_vehicle_plan` from an XDL document set using Profile
`io.xverse.xcom.vehicle` v0.1. Two equivalent outputs are emitted from one validated model:

1. `binding-table.json` — canonical JSON (UTF-8, sorted keys, no insignificant whitespace in the
   digested form) with `"schema": "xverse.xcom.vehicle.binding-table/0.1"` and
   `"digest": "sha256:<hex>"` computed over the canonical document without the `digest` member.
2. `<name>_bindings.hpp` — generated C++ `inline constexpr` tables (namespace
   `xverse::xcom_vehicle::generated::<name>`) using the `codec`/`stack` configuration structs, plus
   `kBindingTableDigest`. Each generated `E2EParams` carries `data_scope` (`kWholePdu` for CAN
   frames, `kHeaderInclusive` or `kPayload` for SOME/IP; RF-008).

## Model

| Member | Content |
|---|---|
| `canBuses[]` | `id`, `interface` (Linux name inside the ECU namespace), `fd` (bool), `brs` (bool), `dbc` (`path`, `sha256`) |
| `canFrames[]` | `route` (X-COM route identity or null), `bus`, `name`, `canId`, `extended`, `length` (valid CAN FD length), `cycleMs` (or null), `signals[]` (`name`, `startBit`, `length`, `byteOrder` `intel`/`motorola`, `signed`, `factor`, `offset`, `min`, `max`, `unit`), `e2e` (optional), `secoc` (optional) |
| `someipServices[]` | `name`, `serviceId`, `instanceId`, `majorVersion`, `minorVersion`, `provider` (node id), `unicast` (`ipv4`, `udpPort`), `eventgroups[]` (`id`, `events[]`, `multicast` optional), `events[]` (`route`, `name`, `eventId`, `payload` layout or `opaqueBytes`, `e2e` optional, `secoc` optional, `cycleMs` optional), `methods[]` (`route`, `methodId`, `e2e` optional) |
| `sd` | `multicastIpv4`, `port` (30490), `initialDelayMinMs`, `initialDelayMaxMs`, `repetitionBaseDelayMs`, `repetitionMax`, `cyclicOfferDelayMs`, `ttlSeconds`, `requestResponseDelayMs` |
| `nodes[]` | `id`, `kind` (`zephyr-ecu`, `linux-ecu`, `hpc`), `ipv4[]`, `vlans[]` |
| `ethernet.links[]` | `id`, `interface`, `vlan` (`id`, `pcp` optional), `macsec` (`sci`, `txKeyId`, `rxKeys[]`) optional, `prp` (`slaveA`, `slaveB`) optional, `taprio` (`baseTimeNs`, `cycleNs`, `entries[]` of gate mask and interval) optional, `gptp` (`role` `grandmaster`/`slave`/`auto`, `domain`, `profile` `gptp`) optional |
| `keys[]` | `id`, `purpose` (`secoc`/`macsec`), `material` (`hex`, demonstration only) |

E2E object: `profile` `P05` or `P11`; `dataId`; for P05 `offsetBits`, `maxDeltaCounter`; for P11
`dataIdMode` (`both`/`nibble`), `crcOffsetBits`, `counterOffsetBits`, `nibbleOffsetBits`,
`maxDeltaCounter`.
Offsets are in protected-data bits. For SOME/IP the protected data is, by default, the 8 header
bytes from Request ID onwards followed by the payload (PRS conformant; payload byte 0 is bit 64).
This header-inclusive scope is table-level (PRS) only: the v0.1 runtimes (`SomeIpProvider` and the
consumers) execute `dataScope: payload` only, and `SomeIpProvider` rejects a header-inclusive
entry at prepare (its DataLength includes the 64 header bits; review finding RF-008).
Optional `dataScope: payload` (SOME/IP only, else `XCV-E048`) declares payload-only protection
(payload byte 0 is bit 0) for applications that protect above a SOME/IP stack that assigns the
Request ID itself; this is a declared deviation and the canonical E2E object then carries
`"dataScope": "payload"` (the key is absent for the conformant scope). Added by IF-004.

CAN frame bindings may list `protocolSignals[]`: DBC signals that the E2E or SecOC layer writes
(for example `E2E_CRC`, `E2E_Counter`, `SecOC_MacTrunc`). Each listed signal must exactly cover one
E2E header field (for P05 the whole 24-bit header, the 16-bit CRC or the 8-bit counter) or lie wholly
in the SecOC trailer, otherwise `XCV-E049`. Listed signals are exempt from the overlap checks and
carry `"managedBy": "e2e"` or `"secoc"` in the table; unlisted signals are always checked as data.
Added by IF-004.

SecOC object: `profile` 1; `dataId` (16-bit); `keyId`; `freshnessValueBits` (full counter length,
default 64); truncation lengths fixed by Profile 1 (8-bit freshness, 24-bit MAC). The secured PDU is
`authentic PDU | truncated freshness | truncated MAC` (no secured I-PDU header in v0.1).

## Validation rules (compiler)

- Identifiers unique per scope (CAN id per bus, service/instance pair, event id per service,
  eventgroup id per service, E2E Data ID per network, SecOC Data ID per network, route identity).
- Frame length is a CAN FD length; signals fit and do not overlap; E2E header fits at its offset and
  does not overlap signals; SecOC trailer fits in the frame/event payload.
- P11: `counterOffsetBits` and `nibbleOffsetBits` multiples of 4; P05 `offsetBits` multiple of 8.
- E2E DataLength (protected-data bits, including the 64 SOME/IP header bits in the header-inclusive
  scope): P11 at most 256 bits (PRS_E2E_00893, `XCV-E078`); P05 at most the codec maximum of
  4096 bytes (`XCV-E079`; above the schema's 1400-byte SOME/IP payload limit). Added by RF-007.
- Every referenced key exists; demonstration keys are reported in a `limitations` list.
- Errors are reported with stable codes `XCV-E###` and the JSON pointer of the offending element.
