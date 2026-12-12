#!/usr/bin/env bash
# Independent AES-128 / AES-CMAC / SecOC Profile 1 confirmations with the OpenSSL CLI.
set -euo pipefail
K=2b7e151628aed2a6abf7158809cf4f3c                      # RFC 4493 / SP 800-38B key
cmac() { printf '%s' "$1" | xxd -r -p | openssl dgst -mac CMAC -macopt cipher:aes-128-cbc -macopt hexkey:"$2" | awk '{print $NF}'; }
ecb()  { printf '%s' "$1" | xxd -r -p | openssl enc -aes-128-ecb -nopad -K "$2" | xxd -p; }
echo "FIPS-197 C.1      $(ecb 00112233445566778899aabbccddeeff 000102030405060708090a0b0c0d0e0f)"
echo "FIPS-197 App. B   $(ecb 3243f6a8885a308d313198a2e0370734 $K)"
M=6bc1bee22e409f96e93d7e117393172aae2d8a571e03ac9c9eb76fac45af8e5130c81c46a35ce411e5fbc1191a0a52eff69f2445df4f9b17ad2b417be66c3710
echo "RFC4493 len 0     $(cmac '' $K)"
echo "RFC4493 len 16    $(cmac ${M:0:32} $K)"
echo "RFC4493 len 40    $(cmac ${M:0:80} $K)"
echo "RFC4493 len 64    $(cmac $M $K)"
echo "SecOC 0102|deadbeef|FV64=1     $(cmac 0102deadbeef0000000000000001 $K)"
echo "SecOC 0102|deadbeef|FV8=1      $(cmac 0102deadbeef01 $K)"
echo "SecOC 0102|deadbeef|FV64=0x102 $(cmac 0102deadbeef0000000000000102 $K)"
