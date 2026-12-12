# X-COM vehicle network protocol profile (capability 026, ADR-0022).
#
# Builds standalone (cmake -S src/xverse/xcom_vehicle) or as a subdirectory of the platform root.
# The codec and stack libraries are freestanding: no heap, exceptions, RTTI or OS calls. Host
# providers (owned by another slice) are added only when the X-COM core targets exist.
cmake_minimum_required(VERSION 3.22)

if(CMAKE_SOURCE_DIR STREQUAL CMAKE_CURRENT_SOURCE_DIR)
  project(XVerseXComVehicle VERSION 0.1.0 LANGUAGES CXX)
  set(CMAKE_CXX_STANDARD 20)
  set(CMAKE_CXX_STANDARD_REQUIRED ON)
  set(CMAKE_CXX_EXTENSIONS OFF)
  include(CTest)
endif()

set(XVERSE_XCOM_VEHICLE_FREESTANDING_OPTIONS
    -Wall -Wextra -Wpedantic -Werror -fno-exceptions -fno-rtti)

add_library(xverse_xcom_vehicle_codec STATIC
  src/codec/crc.cpp
  src/codec/e2e_p05.cpp
  src/codec/e2e_p11.cpp
  src/codec/aes128.cpp
  src/codec/cmac.cpp
  src/codec/secoc.cpp
  src/codec/someip.cpp
  src/codec/someip_sd.cpp
  src/codec/canfd.cpp
)
add_library(xverse::xcom_vehicle_codec ALIAS xverse_xcom_vehicle_codec)
target_include_directories(xverse_xcom_vehicle_codec PUBLIC
  "$<BUILD_INTERFACE:${CMAKE_CURRENT_SOURCE_DIR}/include>")
target_compile_features(xverse_xcom_vehicle_codec PUBLIC cxx_std_20)
target_compile_options(xverse_xcom_vehicle_codec PRIVATE ${XVERSE_XCOM_VEHICLE_FREESTANDING_OPTIONS})

add_library(xverse_xcom_vehicle_stack STATIC
  src/stack/sd_common.cpp
  src/stack/protected_pdu.cpp
  src/stack/sd_instantiations.cpp
)
add_library(xverse::xcom_vehicle_stack ALIAS xverse_xcom_vehicle_stack)
target_link_libraries(xverse_xcom_vehicle_stack PUBLIC xverse_xcom_vehicle_codec)
target_compile_options(xverse_xcom_vehicle_stack PRIVATE ${XVERSE_XCOM_VEHICLE_FREESTANDING_OPTIONS})

if(BUILD_TESTING)
  add_subdirectory(tests)
endif()

# Slice C (T032, T033): Linux-only host adapters and C ABI. Not freestanding; never linked into
# the codec/stack archives checked by tests/../cmake/check_freestanding.cmake.
if(CMAKE_SYSTEM_NAME STREQUAL "Linux")
  include(cmake/host_targets.cmake)
endif()

# Slice C: host providers bridging the stack to X-COM core. Gated so this subtree builds alone.
if(TARGET xverse_xcom_core_types AND EXISTS "${CMAKE_CURRENT_SOURCE_DIR}/src/providers/CMakeLists.txt")
  add_subdirectory(src/providers)
endif()
