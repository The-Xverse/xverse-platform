"""Bitwise reference for CRC check values and the E2E P05/P11 example vectors (independent of the C++ code)."""
def crc16(data, crc=0xFFFF):
    for b in data:
        crc ^= b << 8
        for _ in range(8):
            crc = ((crc << 1) ^ 0x1021) & 0xFFFF if crc & 0x8000 else (crc << 1) & 0xFFFF
    return crc
def crc8_raw(data, crc):
    for b in data:
        crc ^= b
        for _ in range(8):
            crc = ((crc << 1) ^ 0x1D) & 0xFF if crc & 0x80 else (crc << 1) & 0xFF
    return crc
print("crc16 check", hex(crc16(b"123456789")))
print("crc8 j1850 check", hex(crc8_raw(b"123456789", 0xFF) ^ 0xFF))
def p05(length, off, did=0x1234, ctr=0):
    d = bytearray(length); d[off+2] = ctr
    c = crc16(bytes(d[:off]) + bytes(d[off+2:]) + bytes([did & 0xFF, did >> 8]))
    d[off] = c & 0xFF; d[off+1] = c >> 8
    return d.hex()
print("p05 8/0", p05(8, 0)); print("p05 16/8", p05(16, 8))
def p11(mode, ctr, crcoff=0, ctroff=8, niboff=12, did=0x123, length=8):
    d = bytearray(length)
    if mode == 'nibble':
        bi, sh = niboff // 8, niboff % 8
        d[bi] = (d[bi] & ~(0xF << sh)) | (((did >> 8) & 0xF) << sh)
    bi, sh = ctroff // 8, ctroff % 8
    d[bi] = (d[bi] & ~(0xF << sh)) | ((ctr & 0xF) << sh)
    o = crcoff // 8
    pre = bytes([did & 0xFF, (did >> 8) & 0xFF]) if mode == 'both' else bytes([did & 0xFF, 0])
    c = crc8_raw(pre + bytes(d[:o]) + bytes(d[o+1:]), 0)
    d[o] = c
    return d.hex()
for m in ('both', 'nibble'):
    for c in (0, 1): print("p11", m, c, p11(m, c))
print("p11 nibble off64", p11('nibble', 0, 64, 72, 76, length=16))
