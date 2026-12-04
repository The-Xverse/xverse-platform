cmake_minimum_required(VERSION 3.20)
project(xverse_dx_sample NONE)

# Sample developer workspace for the virtual HDK m55-apb3-reference-hdk.
# Cross-compiles five Cortex-M55 ELFs with the Arm GNU toolchain; no host compiler is needed.

find_program(ARM_GCC arm-none-eabi-gcc REQUIRED)

set(DX_SAMPLE_FLAGS
    -mcpu=cortex-m55 -mthumb -mfloat-abi=soft -std=c11 -O0 -g3
    -ffreestanding -fno-builtin -nostdlib -Wall -Wextra -Werror
    -ffunction-sections -fdata-sections -Wl,--gc-sections -Wl,--build-id=none
    -T ${CMAKE_CURRENT_SOURCE_DIR}/link.ld
    -I ${CMAKE_CURRENT_SOURCE_DIR}/../include)
set(DX_SAMPLE_SOURCES
    ${CMAKE_CURRENT_SOURCE_DIR}/src/startup.c
    ${CMAKE_CURRENT_SOURCE_DIR}/src/main.c
    ${CMAKE_CURRENT_SOURCE_DIR}/src/ip_driver.c)
set(DX_SAMPLE_DEPENDS
    ${DX_SAMPLE_SOURCES}
    ${CMAKE_CURRENT_SOURCE_DIR}/src/ip_driver.h
    ${CMAKE_CURRENT_SOURCE_DIR}/link.ld
    ${CMAKE_CURRENT_SOURCE_DIR}/../include/xverse_ref_ip.h)

add_custom_command(OUTPUT ${CMAKE_BINARY_DIR}/firmware-v1.elf
    COMMAND ${ARM_GCC} ${DX_SAMPLE_FLAGS} -DXVERSE_DX_VARIANT=1
        ${DX_SAMPLE_SOURCES} -o ${CMAKE_BINARY_DIR}/firmware-v1.elf
    DEPENDS ${DX_SAMPLE_DEPENDS}
    COMMENT "Building firmware-v1"
    VERBATIM)
add_custom_target(firmware-v1 ALL DEPENDS ${CMAKE_BINARY_DIR}/firmware-v1.elf)

add_custom_command(OUTPUT ${CMAKE_BINARY_DIR}/firmware-v2.elf
    COMMAND ${ARM_GCC} ${DX_SAMPLE_FLAGS} -DXVERSE_DX_VARIANT=2
        ${DX_SAMPLE_SOURCES} -o ${CMAKE_BINARY_DIR}/firmware-v2.elf
    DEPENDS ${DX_SAMPLE_DEPENDS}
    COMMENT "Building firmware-v2"
    VERBATIM)
add_custom_target(firmware-v2 ALL DEPENDS ${CMAKE_BINARY_DIR}/firmware-v2.elf)

add_custom_command(OUTPUT ${CMAKE_BINARY_DIR}/firmware-probe.elf
    COMMAND ${ARM_GCC} ${DX_SAMPLE_FLAGS} -DXVERSE_DX_VARIANT=1 -DXVERSE_DX_PROBE=1
        ${DX_SAMPLE_SOURCES} -o ${CMAKE_BINARY_DIR}/firmware-probe.elf
    DEPENDS ${DX_SAMPLE_DEPENDS}
    COMMENT "Building firmware-probe"
    VERBATIM)
add_custom_target(firmware-probe ALL DEPENDS ${CMAKE_BINARY_DIR}/firmware-probe.elf)

add_custom_command(OUTPUT ${CMAKE_BINARY_DIR}/firmware-probe-live-irq.elf
    COMMAND ${ARM_GCC} ${DX_SAMPLE_FLAGS} -DXVERSE_DX_VARIANT=1 -DXVERSE_DX_PROBE=1 -DXVERSE_DX_PROBE_LIVE_IRQ=1
        ${DX_SAMPLE_SOURCES} -o ${CMAKE_BINARY_DIR}/firmware-probe-live-irq.elf
    DEPENDS ${DX_SAMPLE_DEPENDS}
    COMMENT "Building firmware-probe-live-irq"
    VERBATIM)
add_custom_target(firmware-probe-live-irq ALL DEPENDS ${CMAKE_BINARY_DIR}/firmware-probe-live-irq.elf)

add_custom_command(OUTPUT ${CMAKE_BINARY_DIR}/firmware-probe-delay.elf
    COMMAND ${ARM_GCC} ${DX_SAMPLE_FLAGS} -DXVERSE_DX_VARIANT=1 -DXVERSE_DX_PROBE=1 -DXVERSE_DX_PROBE_DELAY=20000
        ${DX_SAMPLE_SOURCES} -o ${CMAKE_BINARY_DIR}/firmware-probe-delay.elf
    DEPENDS ${DX_SAMPLE_DEPENDS}
    COMMENT "Building firmware-probe-delay"
    VERBATIM)
add_custom_target(firmware-probe-delay ALL DEPENDS ${CMAKE_BINARY_DIR}/firmware-probe-delay.elf)
