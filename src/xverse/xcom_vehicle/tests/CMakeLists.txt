# Self-contained test executables (no gtest) for the freestanding codec and stack libraries.
# The same sources run on Zephyr native_sim through tests/zephyr (XCV_NO_MAIN).

function(xverse_xcom_vehicle_test name label library)
  set(target xverse_xcom_vehicle_${name})
  add_executable(${target} ${name}.cpp)
  target_link_libraries(${target} PRIVATE ${library})
  target_compile_options(${target} PRIVATE ${XVERSE_XCOM_VEHICLE_FREESTANDING_OPTIONS})
  add_test(NAME xcom_vehicle.${name} COMMAND ${target})
  set_tests_properties(xcom_vehicle.${name} PROPERTIES LABELS "${label}" TIMEOUT 60)
endfunction()

foreach(test IN ITEMS codec_crc_test codec_e2e_p05_test codec_e2e_p11_test codec_crypto_test
                      codec_secoc_test codec_someip_test codec_someip_sd_test codec_canfd_test)
  xverse_xcom_vehicle_test(${test} xcom-vehicle-codec xverse_xcom_vehicle_codec)
endforeach()

foreach(test IN ITEMS stack_sd_test stack_protected_pdu_test)
  xverse_xcom_vehicle_test(${test} xcom-vehicle-stack xverse_xcom_vehicle_stack)
endforeach()

if(CMAKE_NM)
  add_test(
    NAME xcom_vehicle.freestanding_symbols
    COMMAND ${CMAKE_COMMAND}
            -DNM=${CMAKE_NM}
            "-DARCHIVES=$<TARGET_FILE:xverse_xcom_vehicle_codec>;$<TARGET_FILE:xverse_xcom_vehicle_stack>"
            -P ${CMAKE_CURRENT_SOURCE_DIR}/../cmake/check_freestanding.cmake)
  set_tests_properties(xcom_vehicle.freestanding_symbols PROPERTIES
    LABELS "xcom-vehicle-codec;xcom-vehicle-stack")
endif()
