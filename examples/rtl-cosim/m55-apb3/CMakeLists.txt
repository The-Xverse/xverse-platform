cmake_minimum_required(VERSION 3.24)
project(xverse_m55_apb3 LANGUAGES C CXX)

set(CMAKE_CXX_STANDARD 17)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(RENODE_ROOT "" CACHE PATH "Absolute path to Renode 1.17.0 (with IntegrationLibrary)")
set(RVI_ROOT "" CACHE PATH "Absolute path to pinned renode-verilator-integration checkout")
set(RVI_REVISION "c9692ca32c8c160e0c268bd0f5207359cee1626d")

if(NOT IS_ABSOLUTE "${RENODE_ROOT}" OR NOT IS_DIRECTORY "${RENODE_ROOT}")
    message(FATAL_ERROR "Set RENODE_ROOT to an absolute Renode 1.17.0 installation path")
endif()
if(NOT IS_ABSOLUTE "${RVI_ROOT}" OR NOT EXISTS "${RVI_ROOT}/cmake/configure-and-verilate.cmake")
    message(FATAL_ERROR "Set RVI_ROOT to the absolute pinned renode-verilator-integration checkout")
endif()
find_package(Git REQUIRED)
execute_process(COMMAND "${GIT_EXECUTABLE}" -C "${RVI_ROOT}" rev-parse HEAD
    OUTPUT_VARIABLE RVI_HEAD OUTPUT_STRIP_TRAILING_WHITESPACE RESULT_VARIABLE RVI_STATUS)
if(NOT RVI_STATUS EQUAL 0 OR NOT RVI_HEAD STREQUAL RVI_REVISION)
    message(FATAL_ERROR "RVI_ROOT must be checked out at ${RVI_REVISION}; found '${RVI_HEAD}'")
endif()

# No downloading or installation occurs here. The native bridge is compiled from
# the IntegrationLibrary delivered with the selected Renode installation.
set(USER_RENODE_DIR "${RENODE_ROOT}" CACHE PATH "IntegrationLibrary search root" FORCE)
# The helper caches its discovery and skips the version include on a second
# configure. Discover afresh so a changed RENODE_ROOT cannot reuse stale sources.
unset(COSIM_DIR CACHE)
unset(COSIM_DIR)
# Fixed trace capability recipe (feature 024, RV-T005). "none" is the original
# trace-off model; "vcd" verilates the same owned reference top with Verilator's
# VCD tracing so renode_adapter.cpp can offer the opt-in bounded trace. No other
# value, signal selection or user hierarchy is accepted.
set(XVERSE_TRACE_MODE "none" CACHE STRING "Fixed native trace capability recipe: none or vcd")
set_property(CACHE XVERSE_TRACE_MODE PROPERTY STRINGS none vcd)
if(XVERSE_TRACE_MODE STREQUAL "vcd")
    set(VERI_LIB_ARGS --trace)
elseif(XVERSE_TRACE_MODE STREQUAL "none")
    set(VERI_LIB_ARGS "")
else()
    message(FATAL_ERROR "XVERSE_TRACE_MODE must be none or vcd; got '${XVERSE_TRACE_MODE}'")
endif()
set(VTOP "${CMAKE_CURRENT_SOURCE_DIR}/rtl/top.sv")
set(TOP_MODULE top)
set(CSOURCES "${CMAKE_CURRENT_SOURCE_DIR}/sim/renode_adapter.cpp")
set(COMP_LIB_ARGS -fPIC)
include("${RVI_ROOT}/cmake/configure-and-verilate.cmake")
if(NOT COSIM_VERSION VERSION_EQUAL "3.0")
    message(FATAL_ERROR "This reference requires IntegrationLibrary 3.0")
endif()

# The 1.17.0 package contains an old socket call in renode_bus.cpp alongside the
# new SocketConnectionArgs API. Even a native build compiles that unused method.
# Adapt a SHA-guarded BUILD copy; leave the selected installation untouched.
set(RENODE_BUS_SOURCE "${COSIM_DIR}/src/renode_bus.cpp")
file(SHA256 "${RENODE_BUS_SOURCE}" RENODE_BUS_SHA256)
if(NOT RENODE_BUS_SHA256 STREQUAL "4ec89bb22cbcb85b000ea4635fa7bff2cc90f729d4a120dce9a7381a7e32f2e2")
    message(FATAL_ERROR "Unrecognized Renode native source: ${RENODE_BUS_SHA256}; review compatibility before building")
endif()
file(READ "${RENODE_BUS_SOURCE}" RENODE_BUS_TEXT)
set(OLD_SOCKET_CALL "channel->connect(receiverPort, senderPort, address);")
string(FIND "${RENODE_BUS_TEXT}" "${OLD_SOCKET_CALL}" OLD_SOCKET_CALL_POSITION)
if(OLD_SOCKET_CALL_POSITION LESS 0)
    message(FATAL_ERROR "Expected Renode 1.17.0 compatibility call was not found")
endif()
string(REPLACE "${OLD_SOCKET_CALL}"
    "SocketConnectionArgs args{receiverPort, senderPort, address, 3000};\n    channel->connect(&args);"
    RENODE_BUS_PATCHED "${RENODE_BUS_TEXT}")
file(MAKE_DIRECTORY "${CMAKE_CURRENT_BINARY_DIR}/compat")
set(RENODE_BUS_COMPAT "${CMAKE_CURRENT_BINARY_DIR}/compat/renode_bus.cpp")
file(WRITE "${RENODE_BUS_COMPAT}" "${RENODE_BUS_PATCHED}")
file(SHA256 "${RENODE_BUS_COMPAT}" RENODE_BUS_COMPAT_SHA256)
message(STATUS "Build-local Renode compatibility source SHA256: ${RENODE_BUS_COMPAT_SHA256}")
get_target_property(NATIVE_SOURCES libVtop SOURCES)
list(REMOVE_ITEM NATIVE_SOURCES "${RENODE_BUS_SOURCE}")
list(APPEND NATIVE_SOURCES "${RENODE_BUS_COMPAT}")
set_property(TARGET libVtop PROPERTY SOURCES "${NATIVE_SOURCES}")
target_include_directories(libVtop PRIVATE "${COSIM_DIR}/src")

# The upstream helper also declares a socket executable. This experiment exposes
# only native transport, so that unqualified target is excluded from builds.
set_target_properties(Vtop PROPERTIES EXCLUDE_FROM_ALL TRUE)

add_executable(rtl_test sim/rtl_test.cpp)
target_compile_options(rtl_test PRIVATE -Wall -Wextra)
verilate(rtl_test SOURCES "${VTOP}" TOP_MODULE top PREFIX Vtop)
enable_testing()
add_test(NAME rtl_contract COMMAND rtl_test)

find_program(ARM_GCC arm-none-eabi-gcc REQUIRED)
set(FIRMWARE_ELF "${CMAKE_CURRENT_BINARY_DIR}/firmware.elf")
add_custom_command(OUTPUT "${FIRMWARE_ELF}"
    COMMAND "${ARM_GCC}"
        -mcpu=cortex-m55 -mthumb -mfloat-abi=soft -std=c11 -Os -g3
        -ffreestanding -fno-builtin -fno-unwind-tables -fno-asynchronous-unwind-tables
        -ffunction-sections -fdata-sections -Wall -Wextra -Werror -nostdlib
        -T "${CMAKE_CURRENT_SOURCE_DIR}/firmware/link.ld"
        -Wl,--gc-sections -Wl,--build-id=none
        "${CMAKE_CURRENT_SOURCE_DIR}/firmware/startup.c"
        "${CMAKE_CURRENT_SOURCE_DIR}/firmware/main.c"
        -o "${FIRMWARE_ELF}"
    DEPENDS firmware/startup.c firmware/main.c firmware/link.ld
    COMMENT "Building the reference Cortex-M55 firmware"
    VERBATIM)
add_custom_target(firmware ALL DEPENDS "${FIRMWARE_ELF}")
