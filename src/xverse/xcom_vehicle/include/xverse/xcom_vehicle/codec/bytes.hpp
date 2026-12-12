/**
 * @file bytes.hpp
 * @ingroup xcom_vehicle_codec
 * @brief Freestanding big- and little-endian load/store helpers used by the vehicle codecs.
 * @ownership Functions only read or write caller-owned byte ranges.
 * @lifetime No state is retained.
 * @thread_safety Reentrant.
 * @failure Callers guarantee that the accessed range is inside the span; the helpers do not
 * check bounds (they are internal building blocks used after explicit length validation).
 */

#ifndef XVERSE_XCOM_VEHICLE_CODEC_BYTES_HPP
#define XVERSE_XCOM_VEHICLE_CODEC_BYTES_HPP

#include <cstddef>
#include <cstdint>
#include <span>

namespace xverse::xcom_vehicle::codec {

/** @brief Read a big-endian 16-bit value at @p offset. */
[[nodiscard]] constexpr std::uint16_t load_be16(std::span<const std::uint8_t> data,
                                                std::size_t offset) noexcept {
  return static_cast<std::uint16_t>((static_cast<unsigned>(data[offset]) << 8U) |
                                    static_cast<unsigned>(data[offset + 1U]));
}

/** @brief Read a big-endian 24-bit value at @p offset. */
[[nodiscard]] constexpr std::uint32_t load_be24(std::span<const std::uint8_t> data,
                                                std::size_t offset) noexcept {
  return (static_cast<std::uint32_t>(data[offset]) << 16U) |
         (static_cast<std::uint32_t>(data[offset + 1U]) << 8U) |
         static_cast<std::uint32_t>(data[offset + 2U]);
}

/** @brief Read a big-endian 32-bit value at @p offset. */
[[nodiscard]] constexpr std::uint32_t load_be32(std::span<const std::uint8_t> data,
                                                std::size_t offset) noexcept {
  return (static_cast<std::uint32_t>(data[offset]) << 24U) |
         (static_cast<std::uint32_t>(data[offset + 1U]) << 16U) |
         (static_cast<std::uint32_t>(data[offset + 2U]) << 8U) |
         static_cast<std::uint32_t>(data[offset + 3U]);
}

/** @brief Read a little-endian 16-bit value at @p offset. */
[[nodiscard]] constexpr std::uint16_t load_le16(std::span<const std::uint8_t> data,
                                                std::size_t offset) noexcept {
  return static_cast<std::uint16_t>(static_cast<unsigned>(data[offset]) |
                                    (static_cast<unsigned>(data[offset + 1U]) << 8U));
}

/** @brief Write @p value big-endian at @p offset. */
constexpr void store_be16(std::span<std::uint8_t> data, std::size_t offset,
                          std::uint16_t value) noexcept {
  data[offset] = static_cast<std::uint8_t>(value >> 8U);
  data[offset + 1U] = static_cast<std::uint8_t>(value);
}

/** @brief Write the low 24 bits of @p value big-endian at @p offset. */
constexpr void store_be24(std::span<std::uint8_t> data, std::size_t offset,
                          std::uint32_t value) noexcept {
  data[offset] = static_cast<std::uint8_t>(value >> 16U);
  data[offset + 1U] = static_cast<std::uint8_t>(value >> 8U);
  data[offset + 2U] = static_cast<std::uint8_t>(value);
}

/** @brief Write @p value big-endian at @p offset. */
constexpr void store_be32(std::span<std::uint8_t> data, std::size_t offset,
                          std::uint32_t value) noexcept {
  data[offset] = static_cast<std::uint8_t>(value >> 24U);
  data[offset + 1U] = static_cast<std::uint8_t>(value >> 16U);
  data[offset + 2U] = static_cast<std::uint8_t>(value >> 8U);
  data[offset + 3U] = static_cast<std::uint8_t>(value);
}

/** @brief Write @p value little-endian at @p offset. */
constexpr void store_le16(std::span<std::uint8_t> data, std::size_t offset,
                          std::uint16_t value) noexcept {
  data[offset] = static_cast<std::uint8_t>(value);
  data[offset + 1U] = static_cast<std::uint8_t>(value >> 8U);
}

}  // namespace xverse::xcom_vehicle::codec

#endif  // XVERSE_XCOM_VEHICLE_CODEC_BYTES_HPP
