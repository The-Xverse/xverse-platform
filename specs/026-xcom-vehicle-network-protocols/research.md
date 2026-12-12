# Research and reference digests: 026 X-COM vehicle network protocols

The normative references were read from local copies outside the repository
(`.x-verse-build/aeb-twin/standards/`, publicly downloadable AUTOSAR Foundation documents; not
redistributed here, see ADR-0022 §6). Text extractions (`*.txt`) were used for clause lookup.

| Document | Release | File | SHA-256 |
|---|---|---|---|
| AUTOSAR FO PRS E2E Protocol | R24-11 | `AUTOSAR_FO_PRS_E2EProtocol.pdf` | `ec7175a60c8d57f2e523f87df04910a2ff362481fa5a5f793755cc2302dbb461` |
| AUTOSAR FO PRS SOME/IP Protocol | R24-11 | `AUTOSAR_FO_PRS_SOMEIPProtocol.pdf` | `c08172ca1b7f6be5e7560468cf9810f71a76437bda86dc58a3b3b12418a3317b` |
| AUTOSAR FO PRS SOME/IP Service Discovery Protocol | R24-11 | `AUTOSAR_FO_PRS_SOMEIPServiceDiscoveryProtocol.pdf` | `b32141ff49a4f613b9c6238af50f6a9d9896f2fa96711d707de6ae701db4c596` |
| AUTOSAR FO PRS SecOC Protocol | R24-11 | `AUTOSAR_FO_PRS_SecOcProtocol.pdf` | `0b0f1439891c09eb33ae3af29a3f9de9233adddf5e98f6e67910faf342e93f29` |
| AUTOSAR FO PRS Time Synchronization Protocol | R24-11 | `AUTOSAR_FO_PRS_TimeSyncProtocol.pdf` | `f6f67930fe085591b5eff6b2e71f208b0a49c51e0b368609636a5146fa18f883` |

Other references used only through their published test vectors (no local copy hashed): NIST
SP 800-38B (CMAC), FIPS-197 (AES-128), RFC 4493 (AES-CMAC examples). The vectors and the
independent Python/OpenSSL confirmations are in `evidence/slice-a/vectors.md` and `reference/`.

## Interoperability peer

- vsomeip 3.6.1 (COVESA tag `3.6.1`, as pinned by the S-CORE `MODULE.bazel` of the consumer
  twin), used by S-CORE `someipd` (score_someip_gateway) in the twin's ADAS/AD HPC container.

## Decisions recorded during integration (see `review/integration-findings.md`)

- SOME/IP-SD session handling is per node, shared between the entities of one node (IF-001).
- SomeIpProvider/consumer E2E scope for v0.1 runtimes is `dataScope: payload` (declared deviation
  from the header-inclusive PRS example); the header-inclusive scope is table-level only (RF-008).
- SD client delivers every SOME/IP message of a datagram (IF-006); vsomeip bundles events.
- SecOC receive path tries up to 16 additional freshness windows (RF-001); a one-sided restart is
  not recovered (declared limitation).
