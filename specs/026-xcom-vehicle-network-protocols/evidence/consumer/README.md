# Consumer evidence: AEB E/E digital twin (T040–T042, SC-002, SC-003, SC-005)

Status: CANDIDATE EVIDENCE (engineering demonstration; not thesis evidence; not accepted).
Recorded 2026-12-12 18:09–18:22 local time.

The consumer is the Autoverse `ee_twin` (outside the platform). It ran over artefacts built from the
frozen change set (`../t051/10-hashes.txt`). Their hashes are in `twin-artefacts-final.sha256`: C ABI
library, vnet tool, VC HPC binary, both Zephyr zone images, and the binding table
(digest `sha256:541f8a73…`, unchanged by T051). The raw run directory (pcaps, container logs,
driver reports) stays on the build volume:
`.x-verse-build/aeb-twin/evidence/live/final-180951/`. Its 145 files are hashed in
`live-run-hashes.txt`. `live-console.log` is the run's console output.

Plant: CARLA 0.9.15 (physics only), paced at real time (20 Hz synchronous steps; consumer finding
TF-001). The twin restarts between blocks because MRC is latched until restart (TF-002).

## T040: vsomeip interoperability (SC-002)

Peer: vsomeip 3.6.1 inside S-CORE `someipd` (ADAS/AD HPC container, 10.77.10.20). Native nodes:
the Zephyr front zone (10.77.10.10, radar service 0x1001) and the VC HPC (10.77.10.30, services
0x1102 and client of 0x0BB9). Captures were taken on hub ports `h-ad-a` and `h-vc-a` during the
nominal matrix. Summaries are `matrix-h-ad-a.summary.json` and `matrix-h-vc-a.summary.json`
(ee_twin `tests/someip_pcap_summary.py`).

| Direction | SD exchange | Events delivered (capture) |
|---|---|---|
| vsomeip client ← native server 0x1001/eg 0x8001 (front zone) | Subscribe 107, Ack 107, no Nack | 1998 |
| vsomeip client ← native server 0x1102/eg 0x8001 (VC) | Subscribe 108, Ack 108, no Nack | 5353 |
| native client (VC) ← vsomeip server 0x0BB9/eg 0x0001 | Subscribe 107, Ack 107 (by vsomeip), no Nack | 5139 datagrams × 4 messages (bundled; IF-006) |
| native client (VC) ← native server 0x1001/eg 0x8002 (direct radar) | Subscribe 107, Ack 107 | 1998 |

The VC counters show the content was accepted end to end (E2E P05):
`radar ok=1996 … | adas ok=5105 lost=0 err=0 rep=0`.

## T041: fault classes (SC-003)

All runs were at 50 km/h against the stationary obstacle. Every run stopped before the obstacle.

| Fault (ee_twin `tests/inject.py`) | Detection | Handling | Gap |
|---|---|---|---|
| SOME/IP radar payload corrupted (20 frames, VC port) | VC E2E P05 `err=20` | frames discarded; ADAS path continues | 5.09 m |
| SOME/IP radar replay (20 frames) | VC E2E P05 `rep=20` | discarded | 4.91 m |
| PRP LAN A down 3 s at the VC | none needed: PRP LAN B delivers, 0 E2E errors | transparent | 4.72 m |
| both VC LAN ports down 0.25 s | sequence gaps `radar seq=1`, `adas seq=1`; ADAS freshness lost | arbiter to fallback (source 2), configuration 0→1 | 5.18 m |
| CAN BRK_REQ corrupted (cangw XOR, ~3 s) | brake/ESC SecOC rejects `secoc=160` | rejected frames not applied | 4.91 m |
| CAN wheel-speed corrupted (~3 s) | chassis zone E2E P11 drops: 316 | dropped, not forwarded | 4.70 m |
| CAN BRK_REQ replay (25 frames) | brake/ESC SecOC rejects `secoc=25` | rejected | 5.07 m |

Observed and recorded but not analysed further:
- the brake/ESC model reports `e2e=1` in the two CAN-corrupt runs, at gateway rule insertion or removal;
- the VC reports `motion lost=1` in most runs.

A replay appears as a SecOC MAC failure: with 8-bit truncated freshness, the receiver reconstructs a
newer freshness value.

## T042: consumer end-to-end (SC-005)

| Block | Result |
|---|---|
| Nominal 30/50/60 km/h ×2 | 6/6 stopped: 6.40, 6.16, 4.99, 4.95, 4.35, 4.12 m; ADAS source; 0 E2E/SecOC errors |
| ADAS/AD HPC stopped at 45 m | 3/3 stopped: 6.60, 5.19, 4.64 m; radar-only fallback (source 2), configuration 0→1 |

## Ethernet functions in the VC namespace (`vc-ethernet-functions.txt`, `cz-ptp4l-tail.txt`)

| Function | Observed state |
|---|---|
| PRP | `prp0` over `eth-a`/`eth-b` |
| VLAN | `eth-bb.20` |
| MACsec | `ms20` (GCM-AES-128, encrypt on, validate strict, replay off; PN advancing, keys redacted) |
| taprio | on `eth-bb`: 2 traffic classes, 800/200 µs gates |
| gPTP | ptp4l with software timestamps; VC grand master, chassis zone client. Peer delay about 7 µs, offset rms 1.3–2.8 µs. The client stays UNCALIBRATED because the shared host clock cannot be adjusted (`Operation not permitted`), so it is functional monitoring only (RF-006, T022 partial). |
