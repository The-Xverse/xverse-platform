"""T033: Python ctypes smoke test of libxverse_xcom_vehicle_capi.so (contracts/capi.md v0.2, A-01).

Declares argument types exactly as the consumer's twin_bus.py does, reproduces the official AUTOSAR
R24-11 PRS E2E examples (Tables 6.27, 6.28, 6.48-6.52) and a SecOC Profile 1 round trip
(derived known answer deadbeef 01 bcc79e, see evidence/slice-a/vectors.md).

Usage: python3 -I capi_smoke.py /path/to/libxverse_xcom_vehicle_capi.so
"""
import ctypes
import sys

CHECKS = 0
FAILURES = 0


def check(condition, text):
    global CHECKS, FAILURES
    CHECKS += 1
    if not condition:
        FAILURES += 1
        print(f'FAIL: {text}')


def load(path):
    lib = ctypes.CDLL(path)
    u8p = ctypes.POINTER(ctypes.c_uint8)
    lib.xcv_e2e_p11_create.restype = ctypes.c_void_p
    lib.xcv_e2e_p11_create.argtypes = [ctypes.c_uint16, ctypes.c_int, ctypes.c_uint16, ctypes.c_uint16,
                                       ctypes.c_uint16, ctypes.c_uint8, ctypes.c_uint16]
    lib.xcv_e2e_p11_protect.argtypes = [ctypes.c_void_p, u8p, ctypes.c_size_t]
    lib.xcv_e2e_p11_check.argtypes = [ctypes.c_void_p, u8p, ctypes.c_size_t, ctypes.c_int]
    lib.xcv_e2e_p11_destroy.argtypes = [ctypes.c_void_p]
    lib.xcv_e2e_p05_create.restype = ctypes.c_void_p
    lib.xcv_e2e_p05_create.argtypes = [ctypes.c_uint16, ctypes.c_uint16, ctypes.c_uint8, ctypes.c_uint16]
    lib.xcv_e2e_p05_protect.argtypes = [ctypes.c_void_p, u8p, ctypes.c_size_t]
    lib.xcv_e2e_p05_check.argtypes = [ctypes.c_void_p, u8p, ctypes.c_size_t, ctypes.c_int]
    lib.xcv_e2e_p05_destroy.argtypes = [ctypes.c_void_p]
    lib.xcv_secoc_p1_create.restype = ctypes.c_void_p
    lib.xcv_secoc_p1_create.argtypes = [ctypes.c_uint16, u8p, ctypes.c_uint64]
    lib.xcv_secoc_p1_protect.argtypes = [ctypes.c_void_p, u8p, ctypes.c_size_t, u8p, ctypes.c_size_t,
                                         ctypes.POINTER(ctypes.c_size_t)]
    lib.xcv_secoc_p1_verify.argtypes = [ctypes.c_void_p, u8p, ctypes.c_size_t, ctypes.POINTER(ctypes.c_size_t)]
    lib.xcv_secoc_p1_destroy.argtypes = [ctypes.c_void_p]
    lib.xcv_secoc_p1_rx_freshness.argtypes = [ctypes.c_void_p, ctypes.POINTER(ctypes.c_uint64)]
    lib.xcv_signal_pack.argtypes = [u8p, ctypes.c_size_t, ctypes.c_uint16, ctypes.c_uint8, ctypes.c_int,
                                    ctypes.c_int, ctypes.c_int64]
    lib.xcv_signal_unpack.argtypes = [u8p, ctypes.c_size_t, ctypes.c_uint16, ctypes.c_uint8, ctypes.c_int,
                                      ctypes.c_int, ctypes.POINTER(ctypes.c_int64)]
    lib.xcv_canfd_length_to_dlc.argtypes = [ctypes.c_size_t]
    lib.xcv_canfd_dlc_to_length.restype = ctypes.c_size_t
    lib.xcv_canfd_dlc_to_length.argtypes = [ctypes.c_uint8]
    lib.xcv_someip_encode_header.argtypes = [u8p, ctypes.c_uint16, ctypes.c_uint16, ctypes.c_uint32,
                                             ctypes.c_uint16, ctypes.c_uint16, ctypes.c_uint8, ctypes.c_uint8,
                                             ctypes.c_uint8]
    u16p = ctypes.POINTER(ctypes.c_uint16)
    lib.xcv_someip_decode_next.argtypes = [u8p, ctypes.c_size_t, ctypes.c_size_t, ctypes.POINTER(ctypes.c_size_t),
                                           u16p, u16p, ctypes.POINTER(ctypes.c_uint32), u16p, u16p, u8p, u8p, u8p]
    lib.xcv_version.restype = ctypes.c_char_p
    return lib


def someip_messages(lib, datagram):
    """Walk a UDP datagram with xcv_someip_decode_next (RF-004); returns [(method, payload)], status."""
    messages = []
    offset = 0
    consumed = ctypes.c_size_t(0)
    method = ctypes.c_uint16(0)
    length = ctypes.c_uint32(0)
    data = buf(datagram)
    while offset < len(datagram):
        rc = lib.xcv_someip_decode_next(data, len(datagram), offset, ctypes.byref(consumed), None,
                                        ctypes.byref(method), ctypes.byref(length), None, None, None, None, None)
        if rc == -1:
            return messages, 'size-error'
        if rc == 0:
            messages.append((method.value, bytes(datagram[offset + 16:offset + 16 + length.value])))
        offset += consumed.value
    return messages, 'ok'


def buf(data):
    return (ctypes.c_uint8 * len(data)).from_buffer(data)


def main(path):
    lib = load(path)
    print(f'version: {lib.xcv_version().decode()}')

    # E2E Profile 5, Tables 6.27 and 6.28 (Data ID 0x1234).
    data = bytearray(8)
    tx = lib.xcv_e2e_p05_create(0x1234, 0, 1, 8)
    rx = lib.xcv_e2e_p05_create(0x1234, 0, 1, 8)
    check(tx and rx, 'p05 create')
    check(lib.xcv_e2e_p05_protect(tx, buf(data), len(data)) == 0, 'p05 protect')
    check(bytes(data) == bytes.fromhex('1cca000000000000'), f'P05 Table 6.27: {data.hex()}')
    check(lib.xcv_e2e_p05_check(rx, buf(data), len(data), 1) == 0, 'p05 check ok')
    check(lib.xcv_e2e_p05_check(rx, buf(data), len(data), 1) == 3, 'p05 check repeated')
    corrupt = bytearray(data)
    corrupt[4] ^= 0x80
    check(lib.xcv_e2e_p05_check(rx, buf(corrupt), len(corrupt), 1) == 2, 'p05 check error')
    lib.xcv_e2e_p05_destroy(tx)
    lib.xcv_e2e_p05_destroy(rx)
    data = bytearray(16)
    h = lib.xcv_e2e_p05_create(0x1234, 64, 1, 16)
    check(lib.xcv_e2e_p05_protect(h, buf(data), len(data)) == 0, 'p05 protect offset 64')
    check(bytes(data[8:10]) == bytes.fromhex('2891') and not any(data[:8]) and not any(data[10:]),
          f'P05 Table 6.28: {data.hex()}')
    lib.xcv_e2e_p05_destroy(h)

    # E2E Profile 11, Tables 6.48-6.52 (Data ID 0x123).
    cases = [(0, 0, 8, 12, 8, 0, 'cc00000000000000', '6.48'),
             (0, 0, 8, 12, 8, 1, '9101000000000000', '6.49'),
             (1, 0, 8, 12, 8, 0, '2a10000000000000', '6.50'),
             (1, 0, 8, 12, 8, 1, '7711000000000000', '6.51'),
             (1, 64, 72, 76, 16, 0, '00000000000000007d10000000000000', '6.52')]
    for mode, crc_off, ctr_off, nib_off, length, counter, expected, table in cases:
        h = lib.xcv_e2e_p11_create(0x123, mode, crc_off, ctr_off, nib_off, 1, length)
        check(h, f'p11 create {table}')
        for _ in range(counter + 1):
            data = bytearray(length)
            check(lib.xcv_e2e_p11_protect(h, buf(data), len(data)) == 0, f'p11 protect {table}')
        check(data.hex() == expected, f'P11 Table {table}: {data.hex()} != {expected}')
        lib.xcv_e2e_p11_destroy(h)
    tx = lib.xcv_e2e_p11_create(0x123, 1, 0, 8, 12, 1, 8)
    rx = lib.xcv_e2e_p11_create(0x123, 1, 0, 8, 12, 1, 8)
    statuses = []
    for i in range(4):
        data = bytearray(8)
        lib.xcv_e2e_p11_protect(tx, buf(data), 8)
        if i != 2:  # drop the third frame: gap 2 > max delta 1
            statuses.append(lib.xcv_e2e_p11_check(rx, buf(data), 8, 1))
    check(statuses == [0, 0, 5], f'p11 sequence statuses {statuses}')
    check(lib.xcv_e2e_p11_check(rx, None, 0, 0) == 1, 'p11 no new data')
    lib.xcv_e2e_p11_destroy(tx)
    lib.xcv_e2e_p11_destroy(rx)

    # SecOC Profile 1 round trip.
    key = bytearray.fromhex('2b7e151628aed2a6abf7158809cf4f3c')
    tx = lib.xcv_secoc_p1_create(0x0102, buf(key), 0)
    rx = lib.xcv_secoc_p1_create(0x0102, buf(key), 0)
    authentic = bytearray.fromhex('deadbeef')
    out = bytearray(8)
    out_len = ctypes.c_size_t(0)
    check(lib.xcv_secoc_p1_protect(tx, buf(authentic), 4, buf(out), 8, ctypes.byref(out_len)) == 0, 'secoc protect')
    check(out_len.value == 8 and out.hex() == 'deadbeef01bcc79e', f'SecOC KAT: {out.hex()}')
    auth_len = ctypes.c_size_t(0)
    check(lib.xcv_secoc_p1_verify(rx, buf(out), 8, ctypes.byref(auth_len)) == 0 and auth_len.value == 4,
          'secoc verify ok')
    check(lib.xcv_secoc_p1_verify(rx, buf(out), 8, ctypes.byref(auth_len)) == 1, 'secoc replay rejected')
    lib.xcv_secoc_p1_protect(tx, buf(authentic), 4, buf(out), 8, ctypes.byref(out_len))
    tampered = bytearray(out)
    tampered[0] ^= 1
    check(lib.xcv_secoc_p1_verify(rx, buf(tampered), 8, ctypes.byref(auth_len)) == 1, 'secoc tamper rejected')
    check(lib.xcv_secoc_p1_verify(rx, buf(out), 8, ctypes.byref(auth_len)) == 0, 'secoc next ok')
    fv = ctypes.c_uint64(0)
    check(lib.xcv_secoc_p1_rx_freshness(rx, ctypes.byref(fv)) == 0 and fv.value == 2, f'rx freshness {fv.value}')
    for _ in range(600):  # accepted through resynchronization (A-01)
        check(lib.xcv_secoc_p1_protect(tx, buf(authentic), 4, buf(out), 8, ctypes.byref(out_len)) == 0,
              'secoc protect')
    check(lib.xcv_secoc_p1_verify(rx, buf(out), 8, ctypes.byref(auth_len)) == 0, 'secoc resync ok')
    check(lib.xcv_secoc_p1_rx_freshness(rx, ctypes.byref(fv)) == 0 and fv.value == 602,
          f'rx freshness after resync {fv.value}')
    check(lib.xcv_secoc_p1_rx_freshness(None, ctypes.byref(fv)) == -1, 'rx freshness null handle')
    lib.xcv_secoc_p1_destroy(tx)
    lib.xcv_secoc_p1_destroy(rx)

    # Signals and helpers.
    frame = bytearray(8)
    raw = ctypes.c_int64(0)
    check(lib.xcv_signal_pack(buf(frame), 8, 7, 12, 1, 1, -5) == 0, 'motorola signed pack')
    check(lib.xcv_signal_unpack(buf(frame), 8, 7, 12, 1, 1, ctypes.byref(raw)) == 0 and raw.value == -5,
          f'motorola signed unpack {raw.value}')
    check(lib.xcv_canfd_length_to_dlc(48) == 14 and lib.xcv_canfd_dlc_to_length(14) == 48, 'dlc helpers')
    check(lib.xcv_e2e_p11_protect(None, buf(frame), 8) == -1, 'null handle')

    # SOME/IP datagram with two bundled messages, one of protocol version 2, and a trailing byte (RF-004).
    datagram = bytearray(16) + b'\xa1\xa2' + bytearray(16) + b'\xb1\xb2\xb3' + bytearray(16) + b'\xc1'
    for index, (method_id, size) in enumerate(((0x8001, 2), (0x8002, 3), (0x8003, 1))):
        start = (0, 18, 37)[index]
        header = (ctypes.c_uint8 * 16)()
        check(lib.xcv_someip_encode_header(header, 0x1234, method_id, size, 0, index + 1, 1, 2, 0) == 0, 'encode')
        datagram[start:start + 16] = bytes(header)
    datagram[18 + 12] = 2  # protocol version of the second message
    datagram += b'\x12'
    messages, status = someip_messages(lib, datagram)
    check(messages == [(0x8001, b'\xa1\xa2'), (0x8003, b'\xc1')] and status == 'size-error',
          f'decode_next walks the datagram {messages} {status}')

    print(f'[ {"      OK" if FAILURES == 0 else "  FAILED"} ] capi.python: {CHECKS} checks, {FAILURES} failures')
    return 0 if FAILURES == 0 else 1


if __name__ == '__main__':
    sys.exit(main(sys.argv[1]))
