# Slice C (T030, T031): X-COM protocol providers on the unmodified CommunicationProvider contract.
# Included from ../../CMakeLists.txt only when the X-COM core targets exist (platform root build).
# Linux only; fixed storage, no heap; same warning/language options as the freestanding libraries.

add_library(xverse_xcom_vehicle_providers STATIC
  socketcan_fd_provider.cpp
  someip_provider.cpp
)
add_library(xverse::xcom_vehicle_providers ALIAS xverse_xcom_vehicle_providers)
target_link_libraries(xverse_xcom_vehicle_providers PUBLIC
  xverse_xcom_vehicle_posix
  xverse::xcom_provider_loopback
  xverse::xcom_endpoint_route_lifecycle
  xverse::xcom_core_types)
target_compile_options(xverse_xcom_vehicle_providers PRIVATE ${XVERSE_XCOM_VEHICLE_FREESTANDING_OPTIONS})

set(xcv_provider_tests_dir "${CMAKE_CURRENT_SOURCE_DIR}/../../tests/providers")
# GTest comes from the same admitted T025 test prefix that the X-COM core tests use (its imported
# targets are directory-scoped there, so the package is located again here, offline, no fetch).
if(BUILD_TESTING AND NOT "$ENV{XVERSE_XCOM_T025_TEST_TOOLCHAIN}" STREQUAL "" AND EXISTS "${xcv_provider_tests_dir}")
  find_package(Threads REQUIRED)
  find_package(GTest CONFIG REQUIRED
    PATHS "$ENV{XVERSE_XCOM_T025_TEST_TOOLCHAIN}/usr/lib/x86_64-linux-gnu/cmake/GTest"
    NO_DEFAULT_PATH)
  include(GoogleTest)
  foreach(kind IN ITEMS contract_suite binding canfd_live someip_live)
    set(target xverse_xcom_vehicle_providers_${kind}_tests)
    add_executable(${target} "${xcv_provider_tests_dir}/providers_${kind}_tests.cpp")
    target_include_directories(${target} PRIVATE
      "${PROJECT_SOURCE_DIR}/tests/xcom"
      "${PROJECT_SOURCE_DIR}/tests/xcom/contract_suites"
      "${xcv_provider_tests_dir}")
    target_link_libraries(${target} PRIVATE
      xverse_xcom_vehicle_providers GTest::gtest_main GTest::gmock Threads::Threads)
    target_compile_options(${target} PRIVATE -Wall -Wextra -Wpedantic -Werror)
    string(REPLACE "_" "-" label "${kind}")
    gtest_discover_tests(${target}
      TEST_PREFIX "xcom_vehicle.providers."
      PROPERTIES LABELS "xcom-vehicle-providers;xcom-vehicle-providers-${label}" TIMEOUT 120
      DISCOVERY_TIMEOUT 30)
  endforeach()
endif()
