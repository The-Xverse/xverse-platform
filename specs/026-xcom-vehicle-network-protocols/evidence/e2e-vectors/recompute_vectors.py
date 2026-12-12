"""Independent recomputation of the PRS E2E R24-11 example vectors (Tables 6.27, 6.28, 6.48-6.52).

Written from the PRS algorithm definitions only; it does not use the capability's code.
P05: CRC-16/CCITT-FALSE (poly 0x1021, init 0xFFFF), over the data except the two CRC bytes, then
the DataID low and high bytes; CRC stored little-endian at Offset, counter at Offset+16 bits.
P11 (PRS Figure 6.104): Crc_CalculateCRC8 (SAE-J1850, poly 0x1D, library XOR value 0xFF) chained
with start value 0xFF and Crc_IsFirstCall = FALSE, then ComputedCRC ^= 0xFF. A non-first library
call XORs its start value with 0xFF and XORs its result with 0xFF, so the chain equals poly 0x1D
with init 0x00 and no net final XOR. Input: DataID low byte, then DataID high byte (BOTH) or 0x00
(NIBBLE), then the data except the CRC byte. Counter is the low nibble of
the byte after the CRC; in NIBBLE mode the DataID's low high-nibble (bits 8..11) is its high nibble.
"""

def crc16_ccitt(data, crc=0xFFFF):
    for b in data:
        crc ^= b << 8
        for _ in range(8):
            crc = ((crc << 1) ^ 0x1021) & 0xFFFF if crc & 0x8000 else (crc << 1) & 0xFFFF
    return crc

def crc8_j1850_call(data, start, first):
    """One AUTOSAR Crc_CalculateCRC8 call (SWS CRC: init/XOR value 0xFF)."""
    crc = 0xFF if first else start ^ 0xFF
    for b in data:
        crc ^= b
        for _ in range(8):
            crc = ((crc << 1) ^ 0x1D) & 0xFF if crc & 0x80 else (crc << 1) & 0xFF
    return crc ^ 0xFF


def crc8_p11(chunks):
    """PRS Figure 6.104: chained non-first calls from start value 0xFF, then ^= 0xFF."""
    crc = 0xFF
    for chunk in chunks:
        crc = crc8_j1850_call(chunk, crc, first=False)
    return crc ^ 0xFF

def p05(length, offset_bits, counter=0, data_id=0x1234):
    d = bytearray(length); o = offset_bits // 8
    d[o + 2] = counter
    crc = crc16_ccitt(bytes(d[:o]) + bytes(d[o + 2:]) + bytes([data_id & 0xFF, data_id >> 8]))
    d[o], d[o + 1] = crc & 0xFF, crc >> 8
    return bytes(d)

def p11(mode, counter, length=8, crc_off=0, data_id=0x123):
    d = bytearray(length); o = crc_off // 8
    d[o + 1] = counter & 0x0F
    if mode == "nibble":
        d[o + 1] |= ((data_id >> 8) & 0x0F) << 4
        prefix = bytes([data_id & 0xFF, 0x00])
    else:
        prefix = bytes([data_id & 0xFF, (data_id >> 8) & 0xFF])
    d[o] = crc8_p11([prefix[:1], prefix[1:], bytes(d[:o]), bytes(d[o + 1:])])
    return bytes(d)

PDF = {  # expected bytes transcribed from AUTOSAR_FO_PRS_E2EProtocol.pdf R24-11
    "Table 6.27 P05 len8 off0 c0": (p05(8, 0), "1cca000000000000"),
    "Table 6.28 P05 len16 off64 c0": (p05(16, 64), "00000000000000002891000000000000"),
    "Table 6.48 P11 BOTH c0": (p11("both", 0), "cc00000000000000"),
    "Table 6.49 P11 BOTH c1": (p11("both", 1), "9101000000000000"),
    "Table 6.50 P11 NIBBLE c0": (p11("nibble", 0), "2a10000000000000"),
    "Table 6.51 P11 NIBBLE c1": (p11("nibble", 1), "7711000000000000"),
    "Table 6.52 P11 NIBBLE off64 c0": (p11("nibble", 0, 16, 64), "00000000000000007d10000000000000"),
}
bad = 0
for name, (got, want) in PDF.items():
    ok = got.hex() == want
    bad += not ok
    print(f"{'PASS' if ok else 'FAIL'} {name}: computed {got.hex()} pdf {want}")
print(f"{len(PDF) - bad}/{len(PDF)} match")
raise SystemExit(bad)
