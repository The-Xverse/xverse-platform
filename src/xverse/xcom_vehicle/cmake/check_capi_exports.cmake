# Checks that libxverse_xcom_vehicle_capi.so exports exactly the contract symbols (contracts/capi.md),
# each as the default version (sym@@NODE) of its contract version node. Needs an nm that prints
# symbol versions (GNU binutils >= 2.35 or llvm-nm); an nm that does not fails the check.
# Usage: cmake -DNM=<nm> -DLIBRARY=<so> -P check_capi_exports.cmake
if(NOT NM OR NOT LIBRARY)
  message(FATAL_ERROR "NM and LIBRARY are required")
endif()
set(expected
  xcv_canfd_dlc_to_length xcv_canfd_length_to_dlc
  xcv_e2e_p05_check xcv_e2e_p05_create xcv_e2e_p05_destroy xcv_e2e_p05_protect
  xcv_e2e_p11_check xcv_e2e_p11_create xcv_e2e_p11_destroy xcv_e2e_p11_protect
  xcv_secoc_p1_create xcv_secoc_p1_destroy xcv_secoc_p1_protect xcv_secoc_p1_rx_freshness
  xcv_secoc_p1_verify
  xcv_signal_pack xcv_signal_unpack
  xcv_someip_decode_header xcv_someip_decode_next xcv_someip_encode_header
  xcv_version)
execute_process(COMMAND "${NM}" -D --defined-only "${LIBRARY}" OUTPUT_VARIABLE out RESULT_VARIABLE rc)
if(NOT rc EQUAL 0)
  message(FATAL_ERROR "nm failed on ${LIBRARY}")
endif()
string(REPLACE "\n" ";" lines "${out}")
# Symbols added after contract v0.1 and the version node each must carry (A-01).
set(versioned xcv_secoc_p1_rx_freshness=XCV_CAPI_0.2)
set(actual "")
set(version_errors "")
foreach(line IN LISTS lines)
  # Version-definition lines (type A) are not matched by the type class.
  if(line MATCHES "^[0-9a-fA-F]+ [TtDdBbRrWwVv] ([^ @]+)(@@?[^ ]+)?")
    set(symbol "${CMAKE_MATCH_1}")
    set(suffix "${CMAKE_MATCH_2}")
    list(APPEND actual "${symbol}")
    set(want "XCV_CAPI_0.1")
    foreach(entry IN LISTS versioned)
      if(entry MATCHES "^${symbol}=(.+)$")
        set(want "${CMAKE_MATCH_1}")
      endif()
    endforeach()
    if(NOT suffix STREQUAL "@@${want}")
      list(APPEND version_errors "${symbol}${suffix} (expected ${symbol}@@${want})")
    endif()
  endif()
endforeach()
if(version_errors)
  message(FATAL_ERROR "symbol version mismatch: ${version_errors}")
endif()
list(REMOVE_DUPLICATES actual)
list(SORT actual)
list(SORT expected)
if(NOT actual STREQUAL expected)
  message(FATAL_ERROR "export mismatch\n  expected: ${expected}\n  actual:   ${actual}")
endif()
list(LENGTH actual count)
message(STATUS "capi exports match the contract (${count} symbols)")
