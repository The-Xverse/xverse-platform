# Implementation Plan: X-COM vehicle network protocol profile (026)

**Spec**: [spec.md](spec.md) · **ADR**: ADR-0022 · **Branch**: `feat/026-xcom-vehicle-network-protocols`

## Technical context

- C++20 (gcc ≥ 11 host; gcc 13 in the Zephyr toolchain image), CMake ≥ 3.20, Ninja.
- `codec` and `stack`: freestanding (no heap, no exceptions, no RTTI, no `<iostream>`, no OS calls);
  only `<cstdint> <cstddef> <array> <span> <optional> <type_traits> <cstring> <limits> <bit>`.
- `providers`: Linux only; link `xverse_xcom` core from the pinned offline toolchain
  (`docs/engineering/xcom/build-environment.md`); sockets via POSIX/Linux headers (no new library).
- Python 3.10+ for the XDL compiler and the vnet tool (standard library only).
- Reference documents (outside the repository, digests recorded in `research.md`): AUTOSAR R24-11
  FO PRS E2E Protocol, SOME/IP Protocol, SOME/IP Service Discovery Protocol, SecOC Protocol, Time
  Synchronization Protocol; NIST SP 800-38B; FIPS-197; RFC 4493.

## Source layout

```
src/xverse/xcom_vehicle/
  CMakeLists.txt                 # standalone-capable; included from root when present
  zephyr/module.yml, zephyr/CMakeLists.txt   # Zephyr module exposing codec + stack
  include/xverse/xcom_vehicle/
    codec/crc.hpp                # crc8_sae_j1850(span, start), crc16_ccitt_false(span, start)
    codec/e2e_p05.hpp            # P05Config, P05ProtectState, P05CheckState, protect(), check()
    codec/e2e_p11.hpp            # P11Config{DataIdMode both|nibble, offsets}, protect(), check()
    codec/e2e_status.hpp         # enum class E2EStatus {ok, no_new_data, error, repeated,
                                 #   ok_some_lost, wrong_sequence}
    codec/someip.hpp             # Header{message_id, length, request_id, protocol_version,
                                 #   interface_version, message_type, return_code}; encode/decode
    codec/someip_sd.hpp          # SD flags, ServiceEntry, EventgroupEntry, Ipv4EndpointOption,
                                 #   Ipv4MulticastOption; SdMessageWriter / SdMessageReader
    codec/aes128.hpp, codec/cmac.hpp   # AES-128 encrypt block; AES-CMAC (SP 800-38B)
    codec/secoc.hpp              # SecOcProfile1Config, SecOcTx (freshness counter), SecOcRx
                                 #   (freshness reconstruction, replay rejection), status enum
    codec/canfd.hpp              # dlc<->length, FrameLayout, SignalLayout, pack(), unpack()
    stack/io_port.hpp            # abstract DatagramPort, CanPort, Clock (no allocation)
    stack/someip_sd_server.hpp   # offer/repetition/cyclic phases, subscriber table (fixed cap)
    stack/someip_sd_client.hpp   # find, availability by TTL, subscribe/ack handling
    stack/protected_pdu.hpp      # E2E (+ optional SecOC) transmit/receive pipeline with counters
    providers/socketcan_fd_provider.hpp, providers/someip_provider.hpp   # Linux, X-COM
  src/...                        # matching .cpp files
  tests/                         # codec_*_test.cpp, stack_*_test.cpp (self-contained check macros,
                                 # runnable on Linux and Zephyr), providers_*_test.cpp (gtest,
                                 # Linux), interop scripts
src/xverse_xdl/xcom_vehicle_plan.py   # profile validator/compiler, DBC subset parser, C++ emitter
xdl/profiles/xcom-vehicle-v0.1.schema.json
tools/xcom_vehicle/xcom_vehicle_vnet.py
tests/test_xcom_vehicle_plan.py        # pytest for the compiler
docs/xcom/vehicle-network-profile.md   # user documentation
```

Root `CMakeLists.txt` gains one guarded `add_subdirectory(src/xverse/xcom_vehicle)`; nothing else in
the X-COM build contract changes. Providers build only when the X-COM core target exists.

## Contracts

- [contracts/binding-table.md](contracts/binding-table.md) — canonical binding table and generated
  C++ tables.
- Codec status semantics follow AUTOSAR E2E/SecOC status names (spec FR-004, FR-007).
- Providers: unmodified `CommunicationProvider` (`src/xverse/xcom/include/xverse/xcom/provider.hpp`);
  binding by route identity at provider construction.

## Verification strategy

1. Vector tests: CRC check values; E2E P05/P11 official examples (6); FIPS-197 AES-128; RFC 4493
   AES-CMAC (4 messages); SecOC Profile 1 round-trip with truncation and replay rejection.
2. Codec property tests: SOME/IP and SD encode/decode round trips; malformed lengths rejected;
   CAN FD DLC table; signal packing for Intel/Motorola, signed, factor/offset.
3. Fault-injection tests: E2E statuses for corruption, loss, repetition, wrong Data ID; SecOC MAC and
   freshness tampering.
4. Zephyr: codec and stack tests compiled and executed on `native_sim/native/64`.
5. Live interoperability: native SD server/client against vsomeip `someipd` (S-CORE container),
   with tcpdump captures.
6. Provider contract suites (`tests/xcom/contract_suites`) against both providers.
7. vnet: two-namespace checks for VLAN isolation, MACsec ciphertext, PRP single-path loss, taprio
   qdisc installed, `ptp4l` reaching a synchronized state.

## Complexity / constitution check

- II domain neutrality: automotive types only in `xcom_vehicle` (profile). ✔
- III XDL centrality: bindings declared in an XDL Profile; generated tables derive from it. ✔
- IV reimplementation: justified in ADR-0022 §3 with conformance evidence. ✔
- IX fidelity: functional only, limitations listed in spec. ✔
- VII sequencing: authorized deviation recorded (ADR-0022 §8). ⚠ (author-authorized)

## Delivery

Work proceeds in parallel slices with disjoint file ownership (see tasks.md). A separate review pass
records findings before repair; the package is presented for author acceptance. No commit, merge or
publication without the author's request.
