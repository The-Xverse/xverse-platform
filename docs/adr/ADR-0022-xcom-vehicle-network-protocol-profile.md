# ADR-0022: X-COM vehicle network protocol profile

**Status**: Proposed — written under the author's standing delegation on 2026-12-12 for capability
026; flagged for the author's review. Acceptance of the capability remains the author's decision.

**Date**: 2026-12-12

## Context

The author asked for an engineering digital twin of a zonal automotive E/E architecture whose
vehicle-network protocols are as close to the real ones as a single Linux host allows, and asked that
those protocols become part of X-COM so that other use cases can reuse them (instruction of
2026-12-12). The first consumer is an Autoverse AEB demonstration running in X-Verse Studio with
CARLA; it is an engineering demonstration, not thesis evidence.

X-COM today is a domain-neutral C++20 communication core with an in-process loopback provider
(capability 007). Its core must not contain CAN or SOME/IP types (007 plan), protocol adapters must
follow the accepted provider boundary (XVE-SYS-0141, deferred), and automotive semantics belong in
profiles, providers or adapters (constitution II). Reimplementing protocol semantics requires a
documented need and an ADR (constitution IV). The Lite flow runtime hash-pins `provider.hpp` and
`provider.cpp`, so the provider contract cannot change in this capability.

Real zonal vehicles use CAN FD towards sensors and legacy ECUs, automotive Ethernet with SOME/IP and
SOME/IP-SD on the backbone, AUTOSAR E2E protection for safety-relevant data, SecOC for message
authentication, and Ethernet functions such as 802.1Q VLANs, 802.1AE MACsec, gPTP time
synchronization, redundancy (802.1CB, or PRP/HSR) and time-aware scheduling. The physical layers
(T1 PHYs, CAN bit timing, SerDes) cannot be reproduced on one host.

## Decision

1. **Placement.** The protocols form an automotive vehicle-network profile, `xverse.xcom.vehicle`,
   in a new subtree `src/xverse/xcom_vehicle/` of xverse-platform. X-COM core sources, contracts and
   the Lite flow mirror are not changed.

2. **Layering.**
   - `codec` — freestanding C++20 (no heap, no exceptions, no RTTI, no OS calls) so that the same
     code runs in Linux processes and in Zephyr `native_sim` ECUs: CRC-8 SAE J1850, CRC-16
     CCITT-FALSE, AUTOSAR E2E Profiles 5 and 11 (protect and check state machines), SOME/IP header
     and SOME/IP-SD entry/option codecs, SecOC Profile 1 (AES-128 CMAC per NIST SP 800-38B, 8-bit
     truncated freshness, 24-bit truncated MAC), CAN FD frame and signal packing from DBC-derived
     layouts.
   - `stack` — portable, allocation-free protocol behaviour over an abstract I/O port (datagram,
     CAN and clock): SOME/IP-SD server and client state machines (offer, find, subscribe,
     acknowledge, TTL expiry), event transmission, and protected-PDU pipelines (E2E then SecOC).
   - `providers` — Linux-only `CommunicationProvider` implementations (`SocketCanFdProvider`,
     `SomeIpProvider`) built on the stack and the unmodified X-COM provider contract. Protocol
     binding parameters (CAN identifiers, SOME/IP service, instance, event and eventgroup
     identifiers, E2E and SecOC parameters) are supplied to the provider as a validated binding table
     keyed by X-COM route identity; the provider contract stays protocol-neutral.
   - XDL — Profile `io.xverse.xcom.vehicle` v0.1 (`xdl/profiles/xcom-vehicle-v0.1.schema.json`)
     declares the bindings against existing XDL `protocols`, `networks` and `links`. A Python
     compiler in `xverse_xdl` (alongside `xcom_plan.py`) validates them, parses the referenced DBC
     subset, and emits (a) a canonical binding table (JSON with digest) and (b) generated C++
     constant tables, in the manner of AUTOSAR generated configuration, so that C++ consumers and
     Zephyr ECUs need no JSON parser and no new dependency. No competing configuration language is
     introduced.
   - `tools/xcom_vehicle/xcom_vehicle_vnet.py` — realizes the declared Ethernet functions inside the
     current Linux network namespace from the binding table, with fixed argument vectors and no
     shell: 802.1Q VLAN, MACsec GCM-AES-128 with static demonstration keys, PRP through the kernel
     `hsr` module, `taprio` in software mode, and gPTP via linuxptp `ptp4l` with software
     timestamps. It is a host tool, not an `xverse.xcom` Python package.

3. **Native reimplementation (constitution IV).** The need: no admitted dependency provides these
   protocols both inside X-COM and on Zephyr ECUs without heap use; vsomeip (C++/Boost) cannot run on
   the Zephyr ECUs and would be a large new linked dependency. Conformance is not assumed. It is
   established by the official AUTOSAR R24-11 E2E protocol examples, FIPS-197 and RFC 4493
   vectors for AES-128 and AES-CMAC, and the CRC catalogue check values (capability 026 slice A
   evidence), and is to be established for SOME/IP and SOME/IP-SD by live interoperability with
   vsomeip in the S-CORE `someipd` (tasks T040/T041; no interoperability evidence is bound yet).
   vsomeip remains an interoperability peer, never a dependency.

4. **Dependencies.** No new linked dependency is admitted. SocketCAN, network namespaces, `ip`,
   `tc` and `ptp4l` are host facilities used by the runtime consumer, invoked without a shell and
   recorded as runtime prerequisites. The offline dependency lock is unchanged.

5. **Fidelity and security claims.** Frame, header, discovery, CRC, counter and MAC behaviour is
   protocol-faithful; physical-layer behaviour and timing are not. VLAN, MACsec, PRP, taprio and
   gPTP are functional realizations without timing guarantees. The native AES-CMAC is for
   simulation: no side-channel resistance, no key management, fixed demonstration keys; production
   security requires an admitted cryptographic provider under the Security baseline
   (XVE-SYS-0153). Further declared limitations (review findings RF-001 and RF-013):
   - MACsec runs without replay protection (`replay off`, the kernel default) and without MKA:
     replayed MACsec frames are accepted on the link.
   - SecOC freshness: the receiver recovers a loss of up to 16 × 256 consecutive PDUs through
     bounded resynchronization windows (codec default `resync_windows = 16`). Because a forger can
     always reach those candidates, a random forged PDU is accepted with probability up to
     (1 + verify attempts + windows) × 2^-24, i.e. the 24-bit truncated MAC loses about 4.1 bits of
     forgery margin with the defaults. Larger gaps and a one-sided restart (receiver or sender
     freshness reset while the peer continues) are not recovered: freshness-value
     synchronization is not implemented, and such PDUs keep failing verification (counted as
     `rx_secoc_resync_exhausted`).

6. **Intellectual property.** AUTOSAR specifications are copyrighted and their commercial
   exploitation requires a licence. Sources cite requirement and section identifiers only and copy no
   specification text; the downloaded specifications stay outside the repository. Any commercial use
   or public release of this profile requires the author's review of AUTOSAR licensing (flagged).

7. **Maturity.** The profile starts as exploratory and may be labelled partial only with the
   evidence listed in capability 026. X-COM core maturity is unchanged.

8. **Authorized deviation.** Constitution VII sequences platform baselines before legacy
   integration. The author's instruction of 2026-12-12 authorizes the Autoverse/Studio consumer
   before those baselines; the consumer stays outside xverse-platform and consumes this profile by
   source build. This deviation is recorded here and in capability 026.

## Consequences

Other use cases can reuse the codecs, stacks and providers by binding X-COM routes to vehicle
protocols through XDL. The X-COM core stays protocol-neutral and its accepted evidence remains valid.
The capability carries a protocol-conformance burden (test vectors, interoperability runs) and an
explicit limitation set. Discovery inside SOME/IP-SD does not satisfy X-COM registry/discovery
(XVE-SYS-0143). A later capability may replace the native AES with an admitted cryptographic
provider and may add Profile 4/7, SOME/IP-TP, CAN XL and 10BASE-T1S.

## Alternatives considered

- **Link vsomeip into X-COM.** Rejected: new large dependency, unusable on Zephyr ECUs.
- **Put protocol types in the X-COM core.** Rejected: violates constitution II and the 007 plan.
- **Change the provider contract to carry protocol bindings.** Rejected: breaks accepted contracts and
  the Lite flow mirror; binding tables at provider construction achieve the same.
- **Python implementation.** Rejected: X-COM is C++ by decision and the code must also run on
  Zephyr.
