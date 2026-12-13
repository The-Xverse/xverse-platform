import ctypes, sys
lib=ctypes.CDLL(sys.argv[1]); u8p=ctypes.POINTER(ctypes.c_uint8)
lib.xcv_secoc_p1_create.restype=ctypes.c_void_p; lib.xcv_secoc_p1_create.argtypes=[ctypes.c_uint16,u8p,ctypes.c_uint64]
lib.xcv_secoc_p1_protect.argtypes=[ctypes.c_void_p,u8p,ctypes.c_size_t,u8p,ctypes.c_size_t,ctypes.POINTER(ctypes.c_size_t)]
lib.xcv_secoc_p1_verify.argtypes=[ctypes.c_void_p,u8p,ctypes.c_size_t,ctypes.POINTER(ctypes.c_size_t)]
lib.xcv_secoc_p1_destroy.argtypes=[ctypes.c_void_p]
key=(ctypes.c_uint8*16)(*range(16)); a=(ctypes.c_uint8*4)(1,2,3,4)
def pdu(fv):
    tx=lib.xcv_secoc_p1_create(1,key,fv-1); out=(ctypes.c_uint8*8)(); n=ctypes.c_size_t(); lib.xcv_secoc_p1_protect(tx,a,4,out,8,ctypes.byref(n)); lib.xcv_secoc_p1_destroy(tx); return out
print('verify status (0 = ok, 1 = MAC failed) of a fresh receiver at L for FV = L + d')
for L in (0,100,255,1000):
    res=[]
    for d in (1,256,257,4352,4353):
        rx=lib.xcv_secoc_p1_create(1,key,L); n=ctypes.c_size_t(); res.append((d, lib.xcv_secoc_p1_verify(rx,pdu(L+d),8,ctypes.byref(n)))); lib.xcv_secoc_p1_destroy(rx)
    print('L', L, res)
