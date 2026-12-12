# Linux host targets of capability 026, slice C (included from ../CMakeLists.txt on Linux only).
#   xverse_xcom_vehicle_posix  (T032) static library: UDP, SocketCAN FD and monotonic clock ports.
#   xverse_xcom_vehicle_capi   (T033) shared library libxverse_xcom_vehicle_capi.so (contracts/capi.md).
# Same warning and language restrictions as the freestanding libraries (no exceptions, no RTTI);
# heap use is limited to the C ABI handles.

set(XVERSE_XCOM_VEHICLE_HOST_OPTIONS ${XVERSE_XCOM_VEHICLE_FREESTANDING_OPTIONS})

add_library(xverse_xcom_vehicle_posix STATIC
  ${CMAKE_CURRENT_LIST_DIR}/../src/posix/udp_datagram_port.cpp
  ${CMAKE_CURRENT_LIST_DIR}/../src/posix/socketcan_port.cpp
  ${CMAKE_CURRENT_LIST_DIR}/../src/posix/monotonic_clock.cpp
)
add_library(xverse::xcom_vehicle_posix ALIAS xverse_xcom_vehicle_posix)
target_link_libraries(xverse_xcom_vehicle_posix PUBLIC xverse_xcom_vehicle_stack)
target_compile_options(xverse_xcom_vehicle_posix PRIVATE ${XVERSE_XCOM_VEHICLE_HOST_OPTIONS})

# The C ABI links the codec archive into a shared object, so the codec must be position independent.
set_target_properties(xverse_xcom_vehicle_codec PROPERTIES POSITION_INDEPENDENT_CODE ON)

set(XCV_SOURCE_REVISION "unknown")
find_package(Git QUIET)
if(GIT_FOUND)
  execute_process(
    COMMAND "${GIT_EXECUTABLE}" rev-parse --short=12 HEAD
    WORKING_DIRECTORY "${CMAKE_CURRENT_LIST_DIR}/.."
    OUTPUT_VARIABLE xcv_git_head OUTPUT_STRIP_TRAILING_WHITESPACE
    RESULT_VARIABLE xcv_git_result ERROR_QUIET)
  if(xcv_git_result EQUAL 0)
    execute_process(
      COMMAND "${GIT_EXECUTABLE}" status --porcelain --untracked-files=normal -- .
      WORKING_DIRECTORY "${CMAKE_CURRENT_LIST_DIR}/.."
      OUTPUT_VARIABLE xcv_git_dirty OUTPUT_STRIP_TRAILING_WHITESPACE ERROR_QUIET)
    set(XCV_SOURCE_REVISION "${xcv_git_head}")
    if(NOT xcv_git_dirty STREQUAL "")
      string(APPEND XCV_SOURCE_REVISION "+uncommitted")
    endif()
  endif()
endif()

add_library(xverse_xcom_vehicle_capi SHARED ${CMAKE_CURRENT_LIST_DIR}/../src/capi/xcv_capi.cpp)
add_library(xverse::xcom_vehicle_capi ALIAS xverse_xcom_vehicle_capi)
target_link_libraries(xverse_xcom_vehicle_capi PRIVATE xverse_xcom_vehicle_codec)
target_include_directories(xverse_xcom_vehicle_capi PUBLIC
  "$<BUILD_INTERFACE:${CMAKE_CURRENT_LIST_DIR}/../include>")
target_compile_options(xverse_xcom_vehicle_capi PRIVATE ${XVERSE_XCOM_VEHICLE_HOST_OPTIONS})
target_compile_definitions(xverse_xcom_vehicle_capi PRIVATE
  XCV_SOURCE_REVISION="${XCV_SOURCE_REVISION}")
set_target_properties(xverse_xcom_vehicle_capi PROPERTIES
  OUTPUT_NAME xverse_xcom_vehicle_capi
  CXX_VISIBILITY_PRESET hidden
  VISIBILITY_INLINES_HIDDEN ON
  LINK_DEPENDS "${CMAKE_CURRENT_LIST_DIR}/xcv_capi.map")
target_link_options(xverse_xcom_vehicle_capi PRIVATE
  "LINKER:--version-script=${CMAKE_CURRENT_LIST_DIR}/xcv_capi.map"
  "LINKER:--no-undefined")

if(BUILD_TESTING)
  enable_language(C)
  set(xcv_tests "${CMAKE_CURRENT_LIST_DIR}/../tests")

  add_executable(xverse_xcom_vehicle_posix_udp_test ${xcv_tests}/posix/posix_udp_test.cpp)
  target_include_directories(xverse_xcom_vehicle_posix_udp_test PRIVATE ${xcv_tests})
  target_link_libraries(xverse_xcom_vehicle_posix_udp_test PRIVATE xverse_xcom_vehicle_posix)
  target_compile_options(xverse_xcom_vehicle_posix_udp_test PRIVATE ${XVERSE_XCOM_VEHICLE_HOST_OPTIONS})
  add_test(NAME xcom_vehicle.posix_udp_test COMMAND xverse_xcom_vehicle_posix_udp_test)
  set_tests_properties(xcom_vehicle.posix_udp_test PROPERTIES
    LABELS "xcom-vehicle-posix;live" TIMEOUT 60 SKIP_RETURN_CODE 77)

  # Requires a CAN FD capable interface (default vcan0, override with XCV_CAN_IF); skipped (77)
  # when the interface is absent. Run inside a container with CAP_NET_ADMIN (evidence/slice-c).
  add_executable(xverse_xcom_vehicle_posix_socketcan_test ${xcv_tests}/posix/posix_socketcan_test.cpp)
  target_include_directories(xverse_xcom_vehicle_posix_socketcan_test PRIVATE ${xcv_tests})
  target_link_libraries(xverse_xcom_vehicle_posix_socketcan_test PRIVATE xverse_xcom_vehicle_posix)
  target_compile_options(xverse_xcom_vehicle_posix_socketcan_test PRIVATE ${XVERSE_XCOM_VEHICLE_HOST_OPTIONS})
  add_test(NAME xcom_vehicle.posix_socketcan_test COMMAND xverse_xcom_vehicle_posix_socketcan_test)
  set_tests_properties(xcom_vehicle.posix_socketcan_test PROPERTIES
    LABELS "xcom-vehicle-posix;live;vcan" TIMEOUT 60 SKIP_RETURN_CODE 77)

  add_executable(xverse_xcom_vehicle_capi_c_test ${xcv_tests}/capi/capi_test.c)
  target_link_libraries(xverse_xcom_vehicle_capi_c_test PRIVATE xverse_xcom_vehicle_capi)
  target_compile_options(xverse_xcom_vehicle_capi_c_test PRIVATE -std=c99 -Wall -Wextra -Wpedantic -Werror)
  add_test(NAME xcom_vehicle.capi_c_test COMMAND xverse_xcom_vehicle_capi_c_test)
  set_tests_properties(xcom_vehicle.capi_c_test PROPERTIES LABELS "xcom-vehicle-capi" TIMEOUT 60)

  find_package(Python3 COMPONENTS Interpreter QUIET)
  if(Python3_Interpreter_FOUND)
    add_test(NAME xcom_vehicle.capi_python_smoke
             COMMAND ${Python3_EXECUTABLE} -I ${xcv_tests}/capi/capi_smoke.py
                     $<TARGET_FILE:xverse_xcom_vehicle_capi>)
    set_tests_properties(xcom_vehicle.capi_python_smoke PROPERTIES LABELS "xcom-vehicle-capi" TIMEOUT 60)
  endif()

  if(CMAKE_NM)
    add_test(NAME xcom_vehicle.capi_exports
             COMMAND ${CMAKE_COMMAND} -DNM=${CMAKE_NM} -DLIBRARY=$<TARGET_FILE:xverse_xcom_vehicle_capi>
                     -P ${CMAKE_CURRENT_LIST_DIR}/check_capi_exports.cmake)
    set_tests_properties(xcom_vehicle.capi_exports PROPERTIES LABELS "xcom-vehicle-capi")
  endif()
endif()
