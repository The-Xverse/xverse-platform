/**
 * @file crc.hpp
 * @ingroup xcom_vehicle_codec
 * @brief CRC-8 SAE J1850 and CRC-16 CCITT-FALSE with AUTOSAR CRC-library call semantics.
 * @details The functions mirror the start-value and first-call convention used by the AUTOSAR
 * E2E protocol figures (AUTOSAR FO R24-11 PRS E2E Protocol, Figures 6.79 and 6.97), so that
 * profile code can follow those figures step by step.
 *  - CRC-8 SAE J1850: polynomial 0x1D, register initial value 0xFF, final XOR 0xFF, no
 *    reflection. Catalogue check value over ASCII "123456789" is 0x4B.
 *  - CRC-16 CCITT-FALSE: polynomial 0x1021, initial value 0xFFFF, final XOR 0, no reflection.
 *    Catalogue check value over ASCII "123456789" is 0x29B1.
 * @ownership Functions only read caller-owned bytes.
 * @lifetime No state is retained.
 * @thread_safety Reentrant.
 * @failure These functions cannot fail.
 */

#ifndef XVERSE_XCOM_VEHICLE_CODEC_CRC_HPP
#define XVERSE_XCOM_VEHICLE_CODEC_CRC_HPP

#include <cstdint>
#include <span>

namespace xverse::xcom_vehicle::codec {

/**
 * @brief CRC-8 SAE J1850 with the AUTOSAR start-value convention.
 * @param data Bytes to process; may be empty.
 * @param start_value Result of a previous call; ignored when @p is_first_call is true.
 * @param is_first_call true starts from the catalogue initial value 0xFF; false continues from
 * @p start_value (internally re-applying the final XOR, as AUTOSAR chained calls do).
 * @return The CRC after the final XOR 0xFF.
 */
[[nodiscard]] std::uint8_t crc8_sae_j1850(std::span<const std::uint8_t> data,
                                          std::uint8_t start_value = 0xFFU,
                                          bool is_first_call = true) noexcept;

/**
 * @brief CRC-16 CCITT-FALSE with the AUTOSAR start-value convention.
 * @param data Bytes to process; may be empty.
 * @param start_value Result of a previous call; ignored when @p is_first_call is true.
 * @param is_first_call true starts from 0xFFFF; false continues from @p start_value.
 * @return The CRC (final XOR is 0).
 */
[[nodiscard]] std::uint16_t crc16_ccitt_false(std::span<const std::uint8_t> data,
                                              std::uint16_t start_value = 0xFFFFU,
                                              bool is_first_call = true) noexcept;

}  // namespace xverse::xcom_vehicle::codec

#endif  // XVERSE_XCOM_VEHICLE_CODEC_CRC_HPP
