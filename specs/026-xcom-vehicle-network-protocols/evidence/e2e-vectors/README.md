# E2E vectors and ADR order: independent re-check (2026-12-12)

Re-check run after packaging, on a review prompt that these points were not shown.

## E2E Profiles 5 and 11 against the PRS

- Source: `AUTOSAR_FO_PRS_E2EProtocol.pdf` R24-11, SHA-256 `ec7175a6…dbb461` (as recorded in
  `research.md`), held outside the repository; not redistributed.
- `recompute_vectors.py` recomputes the 7 example tables (6.27, 6.28, 6.48–6.52) from the PRS
  algorithm definitions, without the capability's code: 7/7 match (`recompute_vectors.out`).
- First attempt (`recompute_vectors-attempt1-wrong-crc8-reading.out`, 2/7): my script used plain
  CRC-8/SAE-J1850 parameters for P11; PRS Figure 6.104 chains non-first `Crc_CalculateCRC8` calls
  from 0xFF and then XORs 0xFF. Corrected in the script; the capability was not changed.
- The capability's `codec_e2e_p05_test` and `codec_e2e_p11_test` assert the same 7 byte sequences
  (tables cited in the source) and pass: `../rf005/11-subtree-ctest.log` tests #7 and #8. Earlier
  check: `../slice-a/vectors.md`.
- SC-001 says "6 vectors"; the PRS has 7 examples and all 7 are tested (`../slice-a/vectors.md`,
  observation 2). The spec text is left unchanged for the author.

## ADR-0022 before code

| Event | Time | Source |
|---|---|---|
| ADR-0022 written | 2026-12-12 16:02:58Z | session transcript (Write tool call) |
| `spec.md` written | 2026-12-12 16:03:39Z | session transcript |
| ADR-0022 file created | 2026-12-12 16:04:11 | `stat %w` |
| first code file created (`codec/bytes.hpp`) | 2026-12-12 16:10:57 | `stat %w`, earliest of all `src/xverse/xcom_vehicle/**` and `xcom_vehicle_plan.py` files |

No X-COM vehicle code exists in the main checkout, and the only commit containing it is the public
draft commit `506e3f7a8`. Code was written by implementation subagents after the ADR and spec.
