# Zephyr build of the freestanding codec and stack sources (same sources as the host build).
if(CONFIG_XVERSE_XCOM_VEHICLE)
  set(XVERSE_XCOM_VEHICLE_ROOT ${CMAKE_CURRENT_LIST_DIR}/..)
  zephyr_library_named(xverse_xcom_vehicle)
  zephyr_include_directories(${XVERSE_XCOM_VEHICLE_ROOT}/include)
  zephyr_library_sources(
    ${XVERSE_XCOM_VEHICLE_ROOT}/src/codec/crc.cpp
    ${XVERSE_XCOM_VEHICLE_ROOT}/src/codec/e2e_p05.cpp
    ${XVERSE_XCOM_VEHICLE_ROOT}/src/codec/e2e_p11.cpp
    ${XVERSE_XCOM_VEHICLE_ROOT}/src/codec/aes128.cpp
    ${XVERSE_XCOM_VEHICLE_ROOT}/src/codec/cmac.cpp
    ${XVERSE_XCOM_VEHICLE_ROOT}/src/codec/secoc.cpp
    ${XVERSE_XCOM_VEHICLE_ROOT}/src/codec/someip.cpp
    ${XVERSE_XCOM_VEHICLE_ROOT}/src/codec/someip_sd.cpp
    ${XVERSE_XCOM_VEHICLE_ROOT}/src/codec/canfd.cpp
    ${XVERSE_XCOM_VEHICLE_ROOT}/src/stack/sd_common.cpp
    ${XVERSE_XCOM_VEHICLE_ROOT}/src/stack/protected_pdu.cpp
    ${XVERSE_XCOM_VEHICLE_ROOT}/src/stack/sd_instantiations.cpp
  )
  zephyr_library_compile_options(-Wall -Wextra -Wpedantic -Werror -fno-exceptions -fno-rtti)
endif()
