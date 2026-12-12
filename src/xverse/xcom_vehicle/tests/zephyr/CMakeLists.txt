# Zephyr test application: runs the host codec and stack test suites unchanged on
# native_sim/native/64 (ZEPHYR_TOOLCHAIN_VARIANT=host). Exit code 0 means all suites passed.
cmake_minimum_required(VERSION 3.20.0)

get_filename_component(XCV_ROOT ${CMAKE_CURRENT_LIST_DIR}/../.. ABSOLUTE)
list(APPEND ZEPHYR_EXTRA_MODULES ${XCV_ROOT})

find_package(Zephyr REQUIRED HINTS $ENV{ZEPHYR_BASE})
project(xcom_vehicle_zephyr_tests LANGUAGES C CXX)

target_sources(app PRIVATE
  src/main.cpp
  ${XCV_ROOT}/tests/codec_crc_test.cpp
  ${XCV_ROOT}/tests/codec_e2e_p05_test.cpp
  ${XCV_ROOT}/tests/codec_e2e_p11_test.cpp
  ${XCV_ROOT}/tests/codec_crypto_test.cpp
  ${XCV_ROOT}/tests/codec_secoc_test.cpp
  ${XCV_ROOT}/tests/codec_someip_test.cpp
  ${XCV_ROOT}/tests/codec_someip_sd_test.cpp
  ${XCV_ROOT}/tests/codec_canfd_test.cpp
  ${XCV_ROOT}/tests/stack_sd_test.cpp
  ${XCV_ROOT}/tests/stack_protected_pdu_test.cpp
)
target_include_directories(app PRIVATE ${XCV_ROOT}/tests)
target_compile_definitions(app PRIVATE XCV_NO_MAIN=1)
