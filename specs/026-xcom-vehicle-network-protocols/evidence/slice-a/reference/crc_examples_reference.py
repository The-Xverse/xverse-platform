"""CRC-8 SAE J1850 / CRC-16 CCITT-FALSE over the example inputs, bitwise (independent of the C++ tables)."""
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
for e in ["00000000", "F20183", "0FAA0055", "00FF5511", "332255AABBCCDDEEFF", "926B55", "FFFFFFFF"]:
    b = bytes.fromhex(e)
    print(e, "crc8=%02X" % (crc8_raw(b, 0xFF) ^ 0xFF), "crc16=%04X" % crc16(b))
